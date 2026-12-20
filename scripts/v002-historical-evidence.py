"""Derive factual, variant-separated research tables from an existing V002 run."""
import argparse
import collections
import csv
import datetime as dt
import decimal
import hashlib
import json
import math
import mmap
import pathlib
import statistics
import sys
import zipfile

D = decimal.Decimal
VARIANTS = ("EP_H1", "EP_H2", "EP_H3", "E0_H")


def records(path):
    with path.open(encoding="utf-8") as source:
        for line in source:
            yield json.loads(line, parse_float=D)


def json_write(path, value):
    path.write_text(json.dumps(value, indent=2, default=str) + "\n", encoding="utf-8")


def csv_write(path, rows):
    rows = list(rows)
    fields = list(dict.fromkeys(field for row in rows for field in row))
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def instant(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def money(value):
    return D(str(value)) if value is not None else None


def summarize_trade(row, entry, exit_decision):
    result = row["result"]
    closure = result.get("closure") or {}
    position = row.get("position") or {}
    accounting = row.get("finalAccounting") or {}
    fills = list((accounting.get("fills") or {}).values())
    fees = [money(o.get("costs")) for o in accounting.get("orders", [])]
    fees_total = sum(fees, D(0)) if fees and all(f is not None for f in fees) else None
    signed_proceeds = -sum((D(f["quantity"]) * money(f["price"]) for f in fills), D(0))
    exposure = collections.defaultdict(int)
    for fill in fills:
        leg = fill["contract"]
        exposure[(leg["series"]["id"], leg["type"], money(leg["strike"]))] += fill["quantity"]
    residual = {key: qty for key, qty in exposure.items() if qty}
    settlements = {s["series"]["id"]: s for s in closure.get("settlementsApplied", [])}
    settlement_proceeds = D(0)
    for (series, option_type, strike), qty in residual.items():
        if series not in settlements:
            settlement_proceeds = None
            break
        spot = money(settlements[series]["spot"])
        intrinsic = max(D(0), spot - strike if option_type == "CALL" else strike - spot)
        settlement_proceeds += qty * intrinsic
    gross = money(closure.get("gross"))
    net = money(closure.get("net"))
    independent_gross = (signed_proceeds + settlement_proceeds) * 100 if settlement_proceeds is not None else None
    independent_net = independent_gross - fees_total if independent_gross is not None and fees_total is not None else None
    fee_expected = sum((abs(f["quantity"]) * D("1.50") for f in fills), D(0))
    filled = instant(position.get("filled"))
    last_fill = max((instant(f["occurred"]) for f in fills), default=None)
    last_settlement = max((instant(s["occurred"]) for s in settlements.values()), default=None)
    end = max((v for v in (last_fill, last_settlement) if v is not None), default=None)
    pair = position.get("pair") or {}
    ref = (entry or {}).get("storedEntry") or ((entry or {}).get("entry") or {}).get("selected") or {}
    return dict(date=row["date"], variant=row["variant"], runId=row["runId"], side=pair.get("side"),
                entryDecision=position.get("entryDecision"), filledAt=position.get("filled"),
                exitDecision=(exit_decision or {}).get("nominal"), terminalAt=closure.get("terminalAt"),
                lastFillOrSettlementAt=end.isoformat() if end else None,
                holdingMinutes=(end-filled).total_seconds()/60 if filled and end else None,
                shortStrike=pair.get("shortStrike"), longStrike=pair.get("longStrike"),
                spreadWidth=abs(money(pair["shortStrike"])-money(pair["longStrike"])) if pair else None,
                entryCredit=position.get("credit"), closingDebit=closure.get("debit"),
                entryState=ref.get("state"), entrySpot=ref.get("spot"), entryVix=ref.get("vix"),
                entryCushion=ref.get("cushion"), entryActivity=(entry or {}).get("activity"),
                lineType=(ref.get("line") or {}).get("type"), linePrice=(ref.get("line") or {}).get("price"),
                outcome=closure.get("reason"), originalTrigger=closure.get("originalTrigger"),
                dataConservative=((exit_decision or {}).get("exit") or {}).get("dataConservative"),
                grossPnl=gross, fillFees=fees_total, fillFeeAdjustedPnl=net,
                fullNetPnl=net if not residual else None, settled=bool(residual),
                settlementSpot=closure.get("settlementSpot"), fillCount=len(fills),
                grossReconciled=independent_gross==gross if gross is not None and independent_gross is not None else None,
                feesReconciled=fees_total==fee_expected if fees_total is not None else None,
                netReconciled=net==independent_net if net is not None and independent_net is not None else None,
                settlementComplete=settlement_proceeds is not None)


def distribution(values):
    xs = sorted(v for v in values if v is not None)
    return dict(n=len(xs), min=xs[0] if xs else None, median=statistics.median(xs) if xs else None,
                max=xs[-1] if xs else None, mean=statistics.mean(xs) if xs else None)


def last_payload(run, run_id, record_type):
    """Locate one actual payload in the immutable persisted journal."""
    path=run/"runs"/run_id/"artifacts"/"v002-journal.json"
    marker=f'"inputType" : "com.tradeevo.strategies.spxv002.V002Session${record_type}"'.encode()
    with path.open("rb") as source, mmap.mmap(source.fileno(),0,access=mmap.ACCESS_READ) as data:
        found=data.rfind(marker)
        if found<0:return None
        start=data.find(b'"input" : ',found)+len(b'"input" : ')
        end=data.find(b'\n  "structuredMaps"',start)
        if end<start:raise ValueError(f"Missing final market record boundary: {run_id}")
        return json.JSONDecoder(parse_float=D).raw_decode(data[start:end].decode("utf-8"))[0]


def final_market(run, run_id):
    return last_payload(run,run_id,"FinalMarket")


def path_evidence(run, trade, settlement_value, final=None):
    final=final if final is not None else final_market(run,trade["runId"])
    if not final or not trade.get("entrySpot") or not trade.get("filledAt"):
        return dict(runId=trade["runId"],date=trade["date"],variant=trade["variant"],status="UNAVAILABLE")
    fill=instant(trade["filledAt"]); finish=instant(trade["lastFillOrSettlementAt"])
    bars=final["bars"]; close=instant(bars[-1]["end"])
    spot=money(trade["entrySpot"]); strike=money(trade["shortStrike"]); width=money(trade["spreadWidth"])
    pcs=trade["side"]=="BULL_PUT"; ruler=float(spot)*float(trade["entryVix"])/100/math.sqrt(19656)
    entry_clock=dt.time.fromisoformat(trade["entryDecision"])
    remaining=(16*60-entry_clock.hour*60-entry_clock.minute)/5
    entry_sigma=ruler*math.sqrt(remaining)

    def window(until):
        eligible=[b for b in bars if instant(b["end"])-dt.timedelta(minutes=5)>=fill and instant(b["end"])<=until]
        valid=[b for b in eligible if b["status"]=="VALID" and b.get("firstDelivery")]
        adverse=[spot-money(b["firstDelivery"]["low"]) if pcs else money(b["firstDelivery"]["high"])-spot for b in valid]
        maximum=max([D(0),*adverse]) if adverse else None
        touch=any(money(b["firstDelivery"]["low"])<=strike if pcs else money(b["firstDelivery"]["high"])>=strike for b in valid)
        breach=any(money(b["firstDelivery"]["close"])<strike if pcs else money(b["firstDelivery"]["close"])>strike for b in valid)
        cushions=[]
        for b in valid:
            n=(close-instant(b["end"])).total_seconds()/300
            if n>0:
                c=float(money(b["firstDelivery"]["close"])-strike)*(1 if pcs else -1)/(ruler*math.sqrt(n))
                cushions.append(c)
        return dict(expected=len(eligible),valid=len(valid),adverse=maximum,adverseInEntrySigma=float(maximum)/entry_sigma if maximum is not None else None,
                    touch=touch if valid else None,closeBreach=breach if valid else None,minCushion=min(cushions) if cushions else None)
    exposed=window(min(close,finish)) if finish else None
    full=window(close)
    terminal_debit=min(width,max(D(0),strike-settlement_value if pcs else settlement_value-strike)) if settlement_value is not None else None
    return dict(runId=trade["runId"],date=trade["date"],variant=trade["variant"],status="MODELED_CAUSAL_ARCHIVE_PATH",
                **({f"holding_{k}":v for k,v in exposed.items()} if exposed else {}),**{f"toClose_{k}":v for k,v in full.items()},
                officialSettlement=settlement_value,terminalIntrinsicDebit=terminal_debit,
                terminalPayoffBeforeFees=(money(trade["entryCredit"])-terminal_debit)*100 if terminal_debit is not None else None,
                slot76DecisionStatus=final.get("lateDecisionStatus"),slot76FinalStatus=final.get("lateFinalStatus"),
                lateCounterfactualCushion=final.get("lateCounterfactualCushion"))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("run",type=pathlib.Path)
    args=parser.parse_args(); run=args.run
    output=run/"research-handoff"
    output.mkdir()  # create-only, never overwrite a previous handoff
    manifest=json.loads((run/"run-manifest.json").read_text(encoding="utf-8"))
    if not (run/"completion.json").is_file():raise ValueError("Population execution has not reached its completion manifest")
    json_write(output/"manifest.json",manifest)
    json_write(output/"evidence-generator.json",{"script":"scripts/v002-historical-evidence.py","sourceSha256":hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),"python":sys.version})
    for name in ("preflight.json","completion.json"):
        json_write(output/name,json.loads((run/name).read_text(encoding="utf-8")))
    session_rows=list(records(run/"sessions.jsonl"))
    by_id={r["runId"]:r for r in session_rows if "runId" in r}
    entered={}; exits={}; last={}; decisions=[]; states=collections.Counter(); gates=collections.Counter(); candidates=collections.Counter(); diagnostics=[]
    for d in records(run/"decisions.jsonl"):
        key=d["runId"]; last[key]=d
        entry=d.get("entry") or {}; exit_check=d.get("exit") or {}; pos_diag=d.get("positionDiagnostics") or {}
        if entry.get("selected"): entered[(key,d.get("nominal"))]=d
        if exit_check.get("reason") and key not in exits: exits[key]=d
        gates[(d["variant"],d.get("reason") or "NONE")]+=1
        for side,v in (d.get("sides") or {}).items():
            volatility=v.get("volatility") or {}; add=v.get("add") or {}; classification=v.get("classification") or {}
            states[(d["variant"],side,str(v.get("state")),str(d.get("nominal")),str(d.get("origin")))]+=1
            s=next((x for x in entry.get("sides",[]) if x.get("side")==side),{})
            sample=add.get("alignedCurrent") or {}
            for c in s.get("candidateAssessments",[]):candidates[(d["variant"],side,c.get("disposition"))]+=1
            decisions.append(dict(date=d["date"],variant=d["variant"],runId=key,ordinal=d["journalOrdinal"],nominal=d.get("nominal"),side=side,
                evaluable=v.get("evaluable"),priceState=v.get("price"),state=v.get("state"),row=classification.get("row"),
                stateReasons="|".join(classification.get("reasons",[])),vixState=volatility.get("state"),add=add.get("outcome"),
                currentVix=(volatility.get("current") or {}).get("value"),referenceVix=(volatility.get("reference") or {}).get("value"),
                vixReferenceTime=volatility.get("referenceTime"),deltaV=volatility.get("deltaV"),deltaS=volatility.get("deltaS"),
                addSampleLabel=sample.get("observed"),addSampleAvailability=sample.get("firstAvailable"),addSourceSlot=sample.get("sourceSlot"),
                attemptEvents="|".join(v.get("events",[])),burst=v.get("burst"),persistent=v.get("persistent"),
                origin=d.get("origin"),activity=d.get("activity"),barStatus=d.get("barStatus"),vwapStatus=d.get("vwapStatus"),
                reason=d.get("reason"),entryGate=s.get("reason"),entryStep=s.get("step"),sideSelectionRule=entry.get("sideSelectionRule"),
                exitReason=exit_check.get("reason"),cushion=exit_check.get("cushion"),dataConservative=exit_check.get("dataConservative"),
                z3=(v.get("z3") or {}).get("z"),z6=(v.get("z6") or {}).get("z"),z12=(v.get("z12") or {}).get("z"),
                z3Elapsed=(v.get("z3") or {}).get("elapsedSlots"),z6Elapsed=(v.get("z6") or {}).get("elapsedSlots"),z12Elapsed=(v.get("z12") or {}).get("elapsedSlots")))
        if pos_diag:
            z=pos_diag.get("retracement") or {}
            diagnostics.append(dict(date=d["date"],variant=d["variant"],runId=key,ordinal=d["journalOrdinal"],nominal=d.get("nominal"),
                F=z.get("favorableClose"),q=z.get("occurrenceSlot"),Z_F=z.get("retracement"),status=z.get("status"),reason=z.get("reason"),
                elapsedSlots=z.get("elapsedSlots"),exitReason=exit_check.get("reason"),cushion=exit_check.get("cushion"),
                debit=exit_check.get("debit"),hold=exit_check.get("hold"),lateCushion=exit_check.get("lateCushion")))
    trades=[]; daily=[]; fill_rows=[]; order_rows=[]; fee_rows=[]; settlement_rows=[]
    for variant in VARIANTS:
        for s in session_rows:
            if "variant" not in s:
                daily.append(dict(date=s["date"],variant=variant,disposition=s["disposition"]))
            elif s["variant"]==variant:
                result=s["result"]; closure=result.get("closure"); key=s["runId"]
                no_trade=result.get("accountingStatus")=="NO_TRADE" and not closure
                daily.append(dict(date=s["date"],variant=variant,runId=key,disposition=s["disposition"],accountingStatus=result.get("accountingStatus"),
                    origin=(last.get(key) or {}).get("origin"),terminalReason=(closure or {}).get("reason"),lastDecisionReason=(last.get(key) or {}).get("reason"),
                    failure=result.get("failureMessage"),grossPnl=0 if no_trade else (closure or {}).get("gross"),fillFeeAdjustedPnl=0 if no_trade else (closure or {}).get("net")))
                if closure:
                    trades.append(summarize_trade(s,entered.get((key,(s.get("position") or {}).get("entryDecision"))),exits.get(key)))
                accounting=s.get("finalAccounting") or {}
                for f in (accounting.get("fills") or {}).values():
                    leg=f["contract"]
                    fill_rows.append(dict(date=s["date"],variant=variant,runId=key,fillId=f["id"],orderId=f["orderId"],series=leg["series"]["id"],
                        optionType=leg["type"],strike=leg["strike"],quantity=f["quantity"],price=f["price"],occurred=f["occurred"]))
                for order in accounting.get("orders",[]):
                    o=order["order"]
                    order_rows.append(dict(date=s["date"],variant=variant,runId=key,orderId=o.get("id"),action=o.get("action"),
                        submitted=o.get("submitted"),nominal=o.get("nominal"),expiry=o.get("validUntil"),minimumCredit=o.get("minimumCredit"),
                        finalAt=order.get("finalAt"),cancellationAt=order.get("cancellationAt"),proceeds=order.get("proceeds"),costs=order.get("costs")))
                for receipt in accounting.get("feeReceipts",[]):
                    fee=receipt.get("fee") or {}
                    fee_rows.append(dict(date=s["date"],variant=variant,runId=key,runtimeSequence=receipt.get("runtimeSequence"),
                        fillId=fee.get("fillId"),dollars=fee.get("dollars"),available=fee.get("available"),evidence=fee.get("evidence")))
                for settlement in (closure or {}).get("settlementsApplied",[]):
                    settlement_rows.append(dict(date=s["date"],variant=variant,runId=key,series=settlement["series"]["id"],
                        spot=settlement.get("spot"),occurred=settlement.get("occurred"),available=settlement.get("available"),source=settlement.get("source")))
    assert len(by_id)==148*len(VARIANTS) and len(daily)==238*len(VARIANTS), "Population coverage differs"
    csv_write(output/"daily.csv",daily);csv_write(output/"trades.csv",trades);csv_write(output/"decision-sides.csv",decisions);csv_write(output/"position-diagnostics.csv",diagnostics)
    csv_write(output/"fills.csv",fill_rows);csv_write(output/"orders.csv",order_rows);csv_write(output/"fee-receipts.csv",fee_rows);csv_write(output/"settlements.csv",settlement_rows)
    settlement_bytes=(pathlib.Path(manifest["bundle"])/"official-pm-settlement-mapping-r5.json").read_bytes()
    assert hashlib.sha256(settlement_bytes).hexdigest()=="535a00e94a38e39a65c553315e820517bfa89898d738a443e74ce9d20d60765b"
    official=json.loads(settlement_bytes,parse_float=D)["dates"]
    quality=[]; market_by_id={}
    for key,s in by_id.items():
        final=final_market(run,key); market_by_id[key]=final
        summary=last_payload(run,key,"SessionDiagnostics") or {}
        prior=summary.get("prior") or {}
        bar_counts=collections.Counter(b["status"] for b in (final or {}).get("bars",[]))
        quality.append(dict(runId=key,date=s["date"],variant=s["variant"],finalMarketRecorded=final is not None,
            validBars=bar_counts.get("VALID",0) if final else None,missingBars=bar_counts.get("MISSING",0) if final else None,
            invalidBars=bar_counts.get("INVALID",0) if final else None,pendingBars=bar_counts.get("PENDING",0) if final else None,
            openingOrigin=summary.get("origin"),priorOrigin=prior.get("origin"),priorRangeReason=prior.get("rangeReason"),
            priorCloseReason=prior.get("closeReason"),priorFinality=prior.get("finality"),
            lastCheckVwapStatuses=json.dumps(summary.get("lastCheckVwapStatuses"),default=str)))
    csv_write(output/"session-quality.csv",quality)
    path_rows=[path_evidence(run,t,money(official[t["date"]]["value"]),market_by_id[t["runId"]]) for t in trades if t.get("side") and t.get("entryVix")]
    csv_write(output/"trade-paths.csv",path_rows)
    csv_write(output/"state-counts.csv",[dict(variant=k[0],side=k[1],state=k[2],nominal=k[3],origin=k[4],count=v) for k,v in states.items()])
    csv_write(output/"gate-counts.csv",[dict(variant=k[0],reason=k[1],count=v) for k,v in gates.items()])
    csv_write(output/"candidate-counts.csv",[dict(variant=k[0],side=k[1],disposition=k[2],count=v) for k,v in candidates.items()])
    stats={}; monthly=[]; equity=[]; distribution_rows=[]; examples=[]
    for variant in VARIANTS:
        t=[x for x in trades if x["variant"]==variant]; days=[x for x in daily if x["variant"]==variant]
        nets=[x["fillFeeAdjustedPnl"] for x in t if x["fillFeeAdjustedPnl"] is not None]
        wins=[x for x in nets if x>0]; losses=[x for x in nets if x<0]; peak=D(0);cum=D(0);dd=D(0)
        month=collections.defaultdict(lambda:D(0))
        for day in sorted(days,key=lambda x:x["date"]):
            n=money(day.get("fillFeeAdjustedPnl"));
            if n is not None: cum+=n;month[day["date"][:7]]+=n
            peak=max(peak,cum);dd=max(dd,peak-cum);equity.append(dict(variant=variant,date=day["date"],disposition=day["disposition"],cumulativeFillFeeAdjustedPnl=cum,drawdown=peak-cum))
        monthly.extend(dict(variant=variant,month=k,fillFeeAdjustedPnl=v) for k,v in sorted(month.items()))
        integrity=sum(any(x[k] is False for k in ("grossReconciled","feesReconciled","netReconciled","settlementComplete")) for x in t)
        integrity_unassessable=sum(any(x[k] is None for k in ("grossReconciled","feesReconciled","netReconciled","settlementComplete")) for x in t)
        diag=[x for x in diagnostics if x["variant"]==variant]
        q=[x for x in quality if x["variant"]==variant]
        session_pnl=[money(x.get("fillFeeAdjustedPnl")) for x in days if x.get("fillFeeAdjustedPnl") is not None]
        stats[variant]=dict(sessions=dict(collections.Counter(d["disposition"] for d in days)),accounting=dict(collections.Counter(str(d.get("accountingStatus")) for d in days if d.get("runId"))),
            trades=len(t),sides=dict(collections.Counter(str(x["side"]) for x in t)),PCS=sum(x["side"]=="BULL_PUT" for x in t),CCS=sum(x["side"]=="BEAR_CALL" for x in t),gross=sum((x["grossPnl"] for x in t if x["grossPnl"] is not None),D(0)),
            filledLegFees=sum((x["fillFees"] for x in t if x["fillFees"] is not None),D(0)),fillFeeAdjustedPnl=sum(nets,D(0)),knownNetCount=len(nets),
            fullNetPnl=sum(nets,D(0)) if len(nets)==len(t) and all(x["fullNetPnl"] is not None for x in t) else None,
            wins=len(wins),losses=len(losses),breakeven=len(nets)-len(wins)-len(losses),winRate=D(len(wins))/len(nets) if nets else None,
            averageWin=statistics.mean(wins) if wins else None,averageLoss=statistics.mean(losses) if losses else None,
            expectancy=statistics.mean(nets) if nets else None,profitFactor=sum(wins,D(0))/-sum(losses,D(0)) if losses else None,
            maximumRealizedDrawdown=dd,bestTrade=max(nets) if nets else None,worstTrade=min(nets) if nets else None,
            bestSession=max(session_pnl) if session_pnl else None,worstSession=min(session_pnl) if session_pnl else None,
            entryCredit=distribution([money(x["entryCredit"]) for x in t]),closingDebit=distribution([money(x["closingDebit"]) for x in t]),
            spreadWidth=distribution([money(x["spreadWidth"]) for x in t]),holdingMinutes=distribution([x["holdingMinutes"] for x in t]),
            settled=sum(x["settled"] for x in t),integrityDiscrepancies=integrity,integrityUnassessable=integrity_unassessable,
            finalBarCounts={k:sum(x[k] for x in q if x[k] is not None) for k in ("validBars","missingBars","invalidBars","pendingBars")},
            diagnosticCounts=dict(collections.Counter(str(x["status"]) for x in diag)),diagnosticReasons=dict(collections.Counter(str(x["reason"]) for x in diag)),
            zf=distribution([money(x["Z_F"]) for x in diag]))
        for dim in ("side","entryDecision","exitDecision","entryState","lineType","outcome","dataConservative"):
            for value,count in collections.Counter(str(x[dim]) for x in t).items():distribution_rows.append(dict(variant=variant,dimension=dim,value=value,count=count,denominator=len(t)))
        if t:
            first=min(t,key=lambda x:x["date"])
            examples.extend(x for x in (entered.get((first["runId"],first.get("entryDecision"))),exits.get(first["runId"])) if x)
    strata=[]
    for t in trades:
        vix=money(t.get("entryVix")); cushion=money(t.get("entryCushion")); spot=money(t.get("entrySpot")); clock=t.get("entryDecision")
        vix_band=None if vix is None else "<50/3" if float(vix)<50/3 else "[50/3,20)" if vix<20 else "[20,30)" if vix<30 else ">=30"
        entry_band=None if clock is None else "10:30-11:25" if clock<"11:30" else "11:30-12:25" if clock<"12:30" else "12:30-13:30"
        strata.append(dict(runId=t["runId"],variant=t["variant"],date=t["date"],vixBand=vix_band,entryTimeBand=entry_band,
            spotBand=None if spot is None else f"[{int(spot)//1000*1000},{(int(spot)//1000+1)*1000})",
            side=t["side"],cushionBand=None if cushion is None else "(0.40,0.70]" if cushion<=D("0.70") else ">0.70",
            structuralStatus="STRUCTURED" if t["lineType"] is not None else "UNSTRUCTURED",entryState=t["entryState"],fillFeeAdjustedPnl=t["fillFeeAdjustedPnl"]))
    csv_write(output/"prespecified-strata.csv",strata)
    json_write(output/"statistics.json",stats);csv_write(output/"monthly.csv",monthly);csv_write(output/"equity.csv",equity);csv_write(output/"trade-distributions.csv",distribution_rows);json_write(output/"representative-decision-traces.json",examples)
    (output/"data-dictionary.md").write_text("""# Data dictionary and limitations

- Variant identifies separate Layer H evidence; never pool variants. Daily rows include closed dates and missing-source exclusions separately. MODEL marks and simulated fills are not executable market evidence. Archive VIX label and ADD timing are modeled; ADD is unattested. No eligible SPY interval volume is designated.
- Trades use completed recorded closure; gross is USD, fillFees sums actual modeled order costs, adjusted P&L is gross minus filled-leg fees. `fullNetPnl` is unavailable with residual settlement because non-fill charges are unqualified. HoldingMinutes measures first recorded position fill to last actual fill or settlement occurrence, not decision or report time. Gross reconciliation independently sums signed fill proceeds plus intrinsic payoff from residual contracts; fee reconciliation counts absolute contract-leg fills at USD 1.50; net reconciliation subtracts recorded fees. No missing result is treated as a trade or zero outcome.
- Equity is cumulative realized fill-fee-adjusted P&L on the known completed outcomes in chronological order; maximum drawdown is the largest peak-to-trough decline from starting equity zero. Daily zero is supplied only for a completed NO_TRADE session without a closure. Closed, missing and incomplete sessions retain blank economics. Win rate divides positive known trade outcomes by all known trade outcomes, including zero. Profit factor divides positive P&L by the absolute sum of negative P&L and is undefined without losses. Expectancy is mean known trade P&L. PCS is BULL_PUT; CCS is BEAR_CALL. Monthly and daily results are not independent statistical samples.
- Decision-sides records each side at each recorded decision with its primary reason, state, VIX/ADD, activity, bar and VWAP. Counts are decision-side observations, not session counts or marginal causal filter effects. Position diagnostics contain exact stored S1 values (F, q, Z_F) with undefined status and reason. Trade-paths uses the final recorded VALID bars strictly after entry fill (whole five-minute intervals), separately through actual exposure end and session close. Missing/invalid intervals remain in the denominator. Adverse excursion is measured from entry spot in points and entry sigma, touches use inclusive high/low strike contact, breaches use strict closes, and positive-remaining-time cushion uses the fixed entry ruler. Official settlement intrinsic for the selected contract is descriptive arithmetic, not an executed alternative holding policy. Decision and trade row runId/ordinal reference the retained external journal. Representative traces are from the first traded session of each variant in chronological order. No alternate strategy execution, optimization or scientific hypothesis test was executed.
""",encoding="utf-8")
    (output/"research-question-evidence-mapping.md").write_text("""# V002 r5 report-questions evidence mapping

| Section/question IDs | Factual input/evidence | Denominator and limitations |
|---|---|---|
| 0, 0.1 | manifest, daily, trade and decision-side tables; raw journal references | Separate Layer H variants. No real executable marks, actual clock or Layer F evidence. |
| A | decision-sides, state-counts, gate-counts, representative traces | Recorded decisions and two side observations per applicable decision; complete detailed attempt evidence is in raw journals. |
| B | daily, trades, trade-distributions, candidate-counts | Sessions and completed trading outcomes by variant; primary reason only. Candidate count is not opportunity cost. |
| C/C.1 | separate E-P/H1, H2, H3 and E-0/H daily and trade rows | Same dates and cost/model conventions. Other ladders, matched nulls and ablations not authorized or executed. |
| D (E-H2/K2, E-H3/K1, E-H4/K3, E-H11, E-H5/K4, E-H7–E-H9, E-H12/K7–E-H16/K8) | states, entry references and position diagnostics, trade-paths, stored cues, exit/cushion and time | Descriptive Layer H evidence; path-only observed-classification claims and matched hypothesis tests remain unavailable. Detailed post-exit paths are retained in raw journals. |
| D (E-H6/K5, E-H10/K6) | none for N1/N2 comparators | Not authorized; insufficient evidence. |
| E (E-M3–E-M7) | trade outcome and exit reason, conservative flag, diagnostic and representative decision traces, session dispositions, trade-paths including payoff at official settlement | Controlled MODEL and simulated lifecycle; settlement charges unqualified. No counterfactual strategy or ablation executed. SPY provenance unavailable. |
| F | statistics, trades, daily, equity, monthly | Known completed MODEL outcomes by variant; full net unavailable where settlement charges unqualified. |
| G | trades, position diagnostics, equity | Realized MODEL risk and holding duration. Actual announcement exposure and matched path tests not evaluated. |
| H | prespecified-strata, trade-level entry VIX, time, cushion, state, side, origin via daily join, equity/monthly | Row-level strata support counts and empty cells. No selection by observed profitability. |
| I | session-quality, decision-sides, daily, manifest, raw journal references | Final status counts, prior context, missing-data dispositions and modeled VIX/ADD/SPY evidence. Actual native clocks and archive vintage unknown. |
| J | all above | Research conclusions, scientific dispositions and adoption decisions remain for Claude and Coordinator. |
""",encoding="utf-8")
    hypothesis_rows=[
        ("E-H1","Activity-only versus baseline entry ladder","decision-sides.csv; gate-counts.csv","Recorded candidate decisions","C0 and CA not executed; no isolated comparison"),
        ("E-H2,K2","Adverse movement after building/non-building matched on time and cushion","decision-sides.csv; trade-paths.csv","Decision sides; complete path for filled trades only","No matched path study, only Layer H inputs"),
        ("E-H3,K1","E-P versus E-0 classifications on same dates","daily.csv; decision-sides.csv; trade-paths.csv","Each variant separately, 148 present sessions","ADD and VWAP differences not separately isolated"),
        ("E-H4,K3,E-H11","Movement relative to ruler by activity and time","decision-sides.csv; trade-paths.csv; trades.csv","Decision side/time and exposed trade paths","Ruler is MODEL scale; no matched comparison"),
        ("E-H5,K4","Structure crossing with build/hot state and onward path","position-diagnostics.csv; trades.csv; representative-decision-traces.json","Position checks and completed trades","Actual full crossing trace in journal, no exit ablation"),
        ("E-H6,K5","Matched null N1","none","No authorized N1 cohort","Not executed"),
        ("E-H7","QUIET versus DEFICIT entry outcomes at matched cushion/activity","trades.csv; prespecified-strata.csv","Completed trade entries","No matching or causal analysis applied"),
        ("E-H8","Volatility warning and adverse excursion","decision-sides.csv; trade-paths.csv","Decision sides and filled-trade paths","Stored-label VIX only; no matched path study"),
        ("E-H9","One-decision versus two-decision favorable states","decision-sides.csv; gate-counts.csv","Ordered decision sides and entry-gate outcomes","No alternate entry policy executed"),
        ("E-H10,K6","Relative side opportunity and matched null N2","decision-sides.csv; representative-decision-traces.json","Actual side selection and waits","N2 not executed; no matched null evidence"),
        ("E-H12,K7","Persistence while holding and Z_F","position-diagnostics.csv; decision-sides.csv; trade-paths.csv","Position checks and recorded trade paths","Layer H and exact S1 definitions, no matched hypothesis study"),
        ("E-H13","Late hold and previous volatility warnings","position-diagnostics.csv; trade-paths.csv; decision-sides.csv","Late checks and filled trades","No alternative late decision executed"),
        ("E-H14,K8","Strike breaches by current and entry cushion","trade-paths.csv; trades.csv; position-diagnostics.csv","Fully exposed archived VALID bars and trade entries","No matched risk comparison"),
        ("E-H15","VIX rise without VL and subsequent adverse movement","decision-sides.csv; position-diagnostics.csv; trade-paths.csv","Position checks and observed price path","Stored-label VIX, no matched path study"),
        ("E-H16","Fallback versus normal opening cohorts","daily.csv; session-quality.csv; trades.csv","Present sessions and completed entries","No matching or causal claim"),
        ("E-M1,E-M2","MODEL trade and lifecycle outcomes","trades.csv; daily.csv; position-diagnostics.csv","Completed closures by variant","Real quotes/fills unverified"),
        ("E-M3","Payoff at settlement of entered contract","trade-paths.csv; trades.csv","Entered trades with official settlement value","Descriptive arithmetic only; C3 execution not performed"),
        ("E-M4","Harvest and residual debit relative to credit","trades.csv; position-diagnostics.csv; trade-distributions.csv","Actual harvest/exit decisions","No harvest ablation"),
        ("E-M5","Late decision and exit checks","position-diagnostics.csv; trade-paths.csv; trades.csv","Actual late conditions and closures","No Option A execution"),
        ("E-M6","Data gap and conservative risk exits","trades.csv; decision-sides.csv; session-quality.csv","Recorded data and exit outcomes","No gap ablation"),
        ("E-M7","Late-data exit, final bar status and settle debit","trade-paths.csv; position-diagnostics.csv; trades.csv","Actual late hold/slot-76 outcomes","No alternative holding strategy; descriptive modeled evidence"),
    ]
    csv_write(output/"hypothesis-evidence-mapping.csv",[dict(identifier=ids,factualObservation=question,availableEvidence=files,populationDenominator=denominator,limitation=limitation) for ids,question,files,denominator,limitation in hypothesis_rows])
    (output/"reproduction.md").write_text("""# Reproduction

The raw run remains at the external sharedData path in the engineering execution report. Rebuild this package from a separate copy of the completed run with `python scripts/v002-historical-evidence.py <run-directory>`, using the exact published TradeEVO script and original pinned settlement bundle. The script creates a new package; existing output is never overwritten. Full journal records are traceable by runId and journalOrdinal. This package contains objective engineering statistics and factual evidence; the Strategy Research Agent and Coordinator own research analysis.
""",encoding="utf-8")
    json_write(output/"SHA256.json",{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(output.iterdir()) if f.is_file()})
    with zipfile.ZipFile(run/"research-handoff.zip","x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for f in sorted(output.iterdir()):archive.write(f,f.name)
    print(json.dumps(stats,default=str,indent=2))


if __name__=="__main__":
    main()
