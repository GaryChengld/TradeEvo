"""Read-only descriptive extension of the completed, pinned V002 historical run."""
import argparse
import collections
import csv
import datetime as dt
import hashlib
import importlib.util
import json
import math
import pathlib
import zipfile

spec = importlib.util.spec_from_file_location('original', pathlib.Path(__file__).with_name('v002-historical-evidence.py'))
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)
D = original.D
SOURCE = 'ecbdd58f55d1d30b62913edba080d41fbf03f9a2'
POPULATION = '090b7d57c6587fe969e43d3a6ffbffb1605ec00d7144f1124976c9aed497047e'
RESEARCH = '0f64c549e0f0181007675b73d85e866492f06fbb'
SPECIAL = {'2026-04-02','2026-04-20','2026-11-06','2026-04-17','2026-04-27','2026-06-18','2026-06-22','2026-09-23','2026-10-09','2026-10-22'}
HORIZONS = (5,10,15,30,60,None)
VALID_ALPHA = {'NEUTRAL','CONFIRMATION','DIVERGENCE'}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def compact(obj):
    return json.dumps(obj, default=str, separators=(',',':'))


def number(x):
    return float(x) if x is not None and x != '' else None


def slot(nominal):
    t = dt.time.fromisoformat(nominal)
    return (t.hour*60+t.minute-570)//5


def minute(label):
    label = label.strip().replace('\uff1a', ':')  # Same label normalization as RadarsHistory.time.
    t = dt.time.fromisoformat('0'+label if label.index(':')==1 else label)
    return t.hour*60+t.minute+t.second/60


def verify_original(run):
    hashes = json.loads((run/'research-handoff'/'SHA256.json').read_text(encoding='utf-8'))
    with zipfile.ZipFile(run/'research-handoff.zip') as z:
        assert z.testzip() is None
        assert set(z.namelist()) == set(hashes)|{'SHA256.json'}
        for name, h in hashes.items():
            assert digest(run/'research-handoff'/name)==h
            assert hashlib.sha256(z.read(name)).hexdigest()==h
    summary = {pathlib.Path(row['Path']).name:row['Hash'].lower() for row in read_csv(run/'summary-sha256.csv')}
    for name, h in summary.items():
        assert digest(run/name)==h, name
    return summary


def archive_alignment(raw, origin, variant):
    """Classify archive rows and fixed sample slots, no strategy/alpha evaluation."""
    rows=[]
    for ordinal, row in enumerate(raw):
        value=row.get('add'); label=row.get('time'); mm=minute(label) if label else None
        numeric=isinstance(value,(int,float,D)) and not isinstance(value,bool) and math.isfinite(value)
        eligible=numeric and mm is not None and 570+5*(origin-1)<mm<=960
        source=math.ceil((mm-570)/5) if mm is not None and 570<mm<=960 else None
        rows.append(dict(archiveOrdinal=ordinal,label=label,minute=mm,value=value,numeric=numeric,
                         missingKey='add' not in row,null=value is None,usable=eligible,sourceSlot=source,
                         modeledAvailableMinute=mm+1.5 if mm is not None and numeric else None))
    usable=sorted((r for r in rows if r['usable']),key=lambda r:r['minute'])
    previous=None
    for r in usable:
        r['repeat']=previous is not None and r['value']==previous['value']; previous=r
        r['cutoffAvailable']=r['minute']+1.5<=570+5*r['sourceSlot']+1
        r['disposition']='AFTER_SOURCE_CUTOFF' if not r['cutoffAvailable'] else ('REPEAT_EXCLUDED' if variant=='EP_H2' and r['repeat'] else 'ELIGIBLE')
    assignments=[]
    for target in range(1,79):
        source=target-(variant=='EP_H3')
        contained=[r for r in usable if r['sourceSlot']==source] if source>=origin else []
        candidates=[r for r in contained if r['disposition']=='ELIGIBLE']
        selected=candidates[-1] if candidates else None
        assignments.append(dict(targetSlot=target,sourceSlot=source,sourceCutoffMinute=570+5*source+1 if source>=origin else None,
                                contained=len(contained),cutoffAvailable=sum(r['cutoffAvailable'] for r in contained),
                                repeatExcluded=sum(r['disposition']=='REPEAT_EXCLUDED' for r in contained),
                                selected=selected,disposition='SOURCE_BEFORE_ORIGIN' if source<origin else ('SELECTED' if selected else 'NO_SAMPLE'),
                                candidates=[dict(r,disposition='SELECTED' if r is selected else ('SUPERSEDED_BY_LATER_ELIGIBLE' if r['disposition']=='ELIGIBLE' else r['disposition'])) for r in contained]))
    return rows,assignments


def market_rows(final):
    result=[]
    for i,b in enumerate(final['bars'],1):
        delivery=b.get('firstDelivery') or {}
        result.append(dict(slot=i,end=original.instant(b['end']),status=b['status'],available=original.instant(delivery.get('available')),
                           **{k:number(delivery.get(k)) if b['status']=='VALID' else None for k in ('open','high','low','close')}))
    return result


def direction(side):
    assert side in ('BULL_PUT','BEAR_CALL')
    return 1 if side=='BULL_PUT' else -1


def sigma(spot,vix,n):
    return spot*vix/100*math.sqrt((78-n)/19656) if spot and vix and n<78 else None


def cushion(spot,strike,side,scale):
    return direction(side)*(spot-strike)/scale if spot is not None and strike is not None and scale else None


def path_metrics(bars, anchor, cutoff, reference, side, horizon, ruler=None, scale=None, strike=None):
    """Close grid anchored at nominal observation; extremes require entire interval after cutoff."""
    close=bars[-1]['end']; requested=close if horizon is None else anchor+dt.timedelta(minutes=horizon)
    until=min(requested,close)
    grid=[b for b in bars if anchor<b['end']<=until]
    valid=[b for b in grid if b['close'] is not None and b['end']>cutoff]
    extreme_grid=[b for b in grid if b['end']-dt.timedelta(minutes=5)>=cutoff]
    extreme_valid=[b for b in extreme_grid if b['close'] is not None]
    out=dict(horizon='CLOSE' if horizon is None else horizon,requestedEnd=requested,observedThrough=until,
             truncated=requested>close,expected=len(grid),available=len(valid),missing=len(grid)-len(valid),
             extremeExpected=len(extreme_grid),extremeAvailable=len(extreme_valid),
             pathStatus='EMPTY' if not grid else ('INCOMPLETE' if len(valid)!=len(grid) else 'COMPLETE'))
    if reference is None:return out|{'pathStatus':'REFERENCE_UNAVAILABLE'}
    sign=direction(side)
    for prefix, series, adverse, favorable in [('close',valid,'close','close'),('extreme',extreme_valid,'low' if sign==1 else 'high','high' if sign==1 else 'low')]:
        for label,key,mult in [('MAE',adverse,-sign),('MFE',favorable,sign)]:
            if not series:continue
            chosen=max(series,key=lambda b:mult*(b[key]-reference))
            value=max(0,mult*(chosen[key]-reference))
            out[prefix+label]=value
            out[prefix+label+'Minutes']=(chosen['end']-anchor).total_seconds()/60 if value else 0
            out[prefix+label+'Ruler']=value/ruler if ruler else None
            out[prefix+label+'Sigma']=value/scale if scale else None
    if grid and grid[-1] in valid:
        out['terminalSigned']=sign*(grid[-1]['close']-reference)
        out['terminalSignedRuler']=out['terminalSigned']/ruler if ruler else None
        out['terminalSignedSigma']=out['terminalSigned']/scale if scale else None
        out['terminalCushionAtFixedScale']=cushion(grid[-1]['close'],strike,side,scale)
    return out


def value_at(bars,n,cutoff):
    b=bars[n-1]
    return b['close'] if b['available'] is not None and b['available']<=cutoff else None


def terminal(trade, official):
    strike=D(trade['shortStrike']); width=D(trade['spreadWidth']); spot=D(str(official))
    debit=min(width,max(D(0),D(direction(trade['side']))*(strike-spot)))
    return debit,(D(trade['entryCredit'])-debit)*100,'OTM' if debit==0 else ('FULL_WIDTH_ITM' if debit==width else 'PARTIAL_WIDTH_ITM')


def first_recovery(rows, predicate):
    observed=next((b for b in rows if b['close'] is not None and predicate(b)),None)
    return observed['end'] if observed else None


def key(row):
    return {k:row[k] for k in ('date','variant','runId')}


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('run',type=pathlib.Path)
    args=parser.parse_args(); run=args.run.resolve(); output=run/'research-evidence-extension-001'; archive_zip=run/'research-evidence-extension-001.zip'
    if output.exists() or archive_zip.exists():raise FileExistsError('Evidence extension already exists')
    before=verify_original(run)
    manifest=json.loads((run/'run-manifest.json').read_text(encoding='utf-8'))
    assert manifest['sourceCommit']==SOURCE and manifest['populationSha256']==POPULATION
    bundle=pathlib.Path(manifest['bundle']); population=bundle/'population-and-pm-series.json'
    assert digest(population)==POPULATION
    census=json.loads(population.read_text(encoding='utf-8'))['dates']; official_file=bundle/'official-pm-settlement-mapping-r5.json'
    assert digest(official_file)=='535a00e94a38e39a65c553315e820517bfa89898d738a443e74ce9d20d60765b'
    official=json.loads(official_file.read_text(encoding='utf-8'),parse_float=D)['dates']
    handoff=run/'research-handoff'; trades={r['runId']:r for r in read_csv(handoff/'trades.csv')}; old_paths={r['runId']:r for r in read_csv(handoff/'trade-paths.csv')}
    sessions={r['runId']:r for r in original.records(run/'sessions.jsonl') if 'runId' in r}; assert len(sessions)==592 and len(trades)==161
    assert set(trades)<=set(sessions) and set(old_paths)==set(trades)
    dates={r['date'] for r in sessions.values()}; assert len(dates)==148
    raw={}; archive_hashes={}; archive_status={}
    for date in sorted(dates):
        p=pathlib.Path(manifest['archive'])/(date+'.json'); h=digest(p); assert h==census[date]['archiveSha256']
        archive_hashes[date]=h
        payload=json.loads(p.read_text(encoding='utf-8'),parse_float=D)
        source_rows=payload.get('market_data',{}).get('other_indexes_history')
        raw[date]=source_rows if isinstance(source_rows,list) else []
        archive_status[date]='PRESENT' if isinstance(source_rows,list) else ('ABSENT_OR_NULL' if source_rows is None else 'INVALID_CONTAINER')
    rows=collections.defaultdict(list); special={}; markets={}; final_info={}; add_models={}; discrepancies=[]; session_counts={}; entry_rows={}; exits={}; position_checks={}; decision_keys=set(); side_count=0
    for idx,(rid,s) in enumerate(sessions.items(),1):
        final=original.final_market(run,rid); assert final and len(final['bars'])==78
        markets[rid]=market_rows(final); final_info[rid]={k:v for k,v in final.items() if k not in ('bars','exceptions','closure')}
        if s['variant']=='E0_H':continue
        diag=original.last_payload(run,rid,'SessionDiagnostics'); assert diag
        origin=diag['origin']; assert origin in (1,2)
        archive,slots=archive_alignment(raw[s['date']],origin,s['variant']); add_models[rid]=slots
        last_add=(diag.get('lastDecision') or {}).get('add') or {}; actual=last_add.get('samples') or []
        actual_assignments={a['targetSlot']:a for a in last_add.get('historicalAssignments',[])}
        for i,sample in enumerate(actual):
            derived=slots[i]['selected']; expected=derived['value'] if derived else None
            observed=sample.get('value') if sample else None
            opening = markets[rid][0]['end']-dt.timedelta(minutes=5)
            expected_label = opening+dt.timedelta(minutes=derived['minute']-570) if derived else None
            source_matches = not sample or (derived and sample.get('sourceSlot')==slots[i]['sourceSlot']
                and original.instant(sample['observed'])==expected_label
                and original.instant(sample['firstAvailable'])==expected_label+dt.timedelta(seconds=90))
            if expected!=observed or not source_matches:discrepancies.append(dict(runId=rid,slot=i+1,type='ADD_SAMPLE_VALUE_OR_SOURCE',expected=expected,observed=observed))
        counts=collections.Counter(); session_counts[rid]=counts
        distinct_labels=sorted(set(r['label'] for r in archive if r['label']),key=minute); usable=[r for r in archive if r['usable']]; numeric=[r for r in archive if r['numeric']]
        sample_slots=[a['targetSlot'] for a in slots if a['selected']]
        spacings=collections.Counter(minute(b)-minute(a) for a,b in zip(distinct_labels,distinct_labels[1:]))
        rows['add-session-availability'].append(key(s)|dict(origin=origin,archiveArrayStatus=archive_status[s['date']],archivedRows=len(archive),nonNull=sum(not r['null'] for r in archive),nullOrAbsent=sum(r['null'] for r in archive),
            absentKey=sum(r['missingKey'] for r in archive),invalid=sum(not r['null'] and not r['numeric'] for r in archive),numeric=len(numeric),
            distinctLabels=len(distinct_labels),distinctNumericValues=len(set(r['value'] for r in numeric)),firstLabel=distinct_labels[0] if distinct_labels else None,lastLabel=distinct_labels[-1] if distinct_labels else None,
            spacingMinutes=compact(spacings),duplicateLabels=sum(bool(r['label']) for r in archive)-len(distinct_labels),duplicateNormalizedLabels=sum(bool(r['label']) for r in archive)-len({r['minute'] for r in archive if r['label']}),repeatedNumericValues=len(numeric)-len(set(r['value'] for r in numeric)),
            missingFiveMinuteLabels=sum(5*k+570 not in {r['minute'] for r in archive} for k in range(79)),outsideRegular=sum(r['minute'] is None or not 570<=r['minute']<=960 for r in archive),
            usableRecords=len(usable),containedRecords=sum(a['contained'] for a in slots),cutoffAvailableRecords=sum(a['cutoffAvailable'] for a in slots),
            afterSourceCutoff=sum(r.get('disposition')=='AFTER_SOURCE_CUTOFF' for r in usable),repeatExcluded=sum(r.get('disposition')=='REPEAT_EXCLUDED' for r in usable),
            sourceBeforeOrigin=sum(a['disposition']=='SOURCE_BEFORE_ORIGIN' for a in slots),missingPredecessor=sum(a['disposition']=='NO_SAMPLE' for a in slots) if s['variant']=='EP_H3' else None,
            acceptedSamples=len(sample_slots),firstAcceptedSlot=min(sample_slots,default=None),lastAcceptedSlot=max(sample_slots,default=None),actualLastSnapshotSlots=len(actual)))
        for a in slots:
            selected=a['selected'] or {}; recorded=actual[a['targetSlot']-1] if a['targetSlot']<=len(actual) else None
            rows['add-slot-alignment'].append(key(s)|{k:v for k,v in a.items() if k not in ('selected','candidates')}|dict(selectedLabel=selected.get('label'),selectedValue=selected.get('value'),selectedArchiveOrdinal=selected.get('archiveOrdinal'),
                baselineEligible=any(j<=a['targetSlot']-2 for j in sample_slots),recordedSample=compact(recorded) if recorded else None,recordedSnapshotCovered=a['targetSlot']<=len(actual),candidateEvidence=compact(a['candidates']),recordedAssignment=compact(actual_assignments.get(a['targetSlot'])) if a['targetSlot'] in actual_assignments else None))
        for r in archive:
            category=r.get('disposition') or ('NULL_OR_ABSENT' if r['null'] else 'INVALID' if not r['numeric'] else 'OUTSIDE_OBSERVED_PREFIX')
            counts['archive_'+category]+=1
        if s['date'] in SPECIAL:special[rid]=key(s)|dict(archive=archive,assignments=slots,decisions=[])
        if idx%99==0:print('market and ADD evidence',idx,flush=True)

    for d in original.records(run/'decisions.jsonl'):
        rid=d['runId']; assert rid in sessions; ordinal=d['journalOrdinal']; ident=(rid,ordinal); assert ident not in decision_keys; decision_keys.add(ident)
        n=slot(d['nominal']); bars=markets[rid]; anchor=bars[n-1]['end']; cutoff=original.instant(d['cutoff']); spot=value_at(bars,n,cutoff); trade=trades.get(rid)
        base=key(d)|dict(ordinal=ordinal,nominal=d['nominal'],cutoff=d['cutoff'],slot=n,spot=spot,ruler=d.get('ruler'),activity=d.get('activity'),origin=d.get('origin'),barStatus=d.get('barStatus'),primaryDisposition=d.get('reason'),lifecycleState=d.get('lifecycleState'),vwapStatus=d.get('vwapStatus'))
        entry=d.get('entry') or {}; exit_check=d.get('exit') or {}; pos=d.get('positionDiagnostics') or {}
        if trade and d['nominal']==trade['entryDecision'] and entry.get('selected'):entry_rows[rid]=d
        if trade and d['nominal']==trade['exitDecision'] and exit_check.get('reason'):exits[rid]=d
        if pos:position_checks[ident]=d
        for side,v in (d.get('sides') or {}).items():
            side_count+=1; add=v.get('add') or {}; vol=v.get('volatility') or {}; classification=v.get('classification') or {}; sample=add.get('alignedCurrent'); outcome=add.get('outcome')
            if rid in session_counts:
                c=session_counts[rid]; c['decision_sides']+=1; c['alpha_'+str(outcome)]+=1; c['aligned_side_rows']+=bool(sample)
                if side=='BULL_PUT':
                    c['decision_snapshots']+=1; c['aligned_snapshots']+=bool(sample); c['baseline_eligible_snapshots']+=any(a['selected'] for a in add_models[rid][:max(0,n-2)])
                    c['feed_present_snapshots']+=bool(add.get('feedPresent'))
                    c['feed_absent_snapshots']+=add.get('feedPresent') is False
                if rid in special:special[rid]['decisions'].append(base|dict(side=side,add=add,state=v.get('state'),evaluable=v.get('evaluable')))
            if not 12<=n<=48:continue
            gate=next((x for x in entry.get('sides',[]) if x['side']==side),{})
            selected=entry.get('selected') or {}; pair=selected.get('pair') or {}; actual=bool(trade and trade['side']==side and trade['entryDecision']==d['nominal'])
            strike=number(pair.get('shortStrike')) if pair.get('side')==side else None
            current=vol.get('current') or {}; scale=sigma(spot,number(current.get('value')),n) if spot is not None else None
            details=base|dict(side=side,evaluable=v.get('evaluable'),priceState=v.get('price'),state=v.get('state'),classificationRow=classification.get('row'),stateReasons=compact(classification.get('reasons',[])),
                activityAbove150=number(d.get('activity'))>1.5 if d.get('activity') is not None else None,vixState=vol.get('state'),currentVix=current.get('value'),referenceVix=(vol.get('reference') or {}).get('value'),
                deltaV=vol.get('deltaV'),deltaS=vol.get('deltaS'),persistent=v.get('persistent'),burst=v.get('burst'),attemptFlags=compact((v.get('attempt') or {}).get('flags',[])),addOutcome=outcome,
                entryGate=gate.get('reason'),entryStep=gate.get('step'),entryEligibility='SIDE_PASS' if gate.get('entry') else ('SIDE_REJECTED' if gate else 'NO_SIDE_EVALUATION'),actualEntry=actual,
                recordedSelectedStrike=strike,sigmaRemaining=scale,entryCandidateCushion=selected.get('cushion') if pair.get('side')==side else None)
            for h in HORIZONS:
                rows['decision-side-forward-paths'].append(details|path_metrics(bars,anchor,cutoff,spot if v.get('evaluable') else None,side,h,number(d.get('ruler')),scale,strike))
        if trade and exit_check:
            for rule in exit_check.get('evaluated',[]):
                selected_reason={'R1':'EXIT_SURVIVAL_CAP','D':'EXIT_DATA_GAP','R2':'EXIT_DEEP_BREAK','R3':'EXIT_DETERIORATION','H':'EXIT_HARVEST','L':'EXIT_TIME','EXIT_LATE_DATA':'EXIT_LATE_DATA'}[rule['rule']]
                rows['mechanism-evaluation-ledger'].append(base|dict(rule=rule['rule'],status=rule['status'],detail=rule.get('detail'),primaryExit=exit_check.get('reason'),fired=compact(exit_check.get('fired',[])),
                    actualOutcome=trade['outcome'],selected=exit_check.get('reason')==selected_reason or (rule['rule']=='L' and exit_check.get('hold')),lateConditions=compact(exit_check.get('lateConditions')),inputs=compact({k:v for k,v in (exit_check.get('inputs') or {}).items() if k not in ('side','valuation')}),
                    harvestNumerator=exit_check.get('harvestNumerator'),harvestDenominator=exit_check.get('harvestDenominator'),baseHarvestNumerator=exit_check.get('baseHarvestNumerator'),debit=exit_check.get('debit'),deterioration=exit_check.get('deterioration')))
    assert side_count==80640 and len(entry_rows)==161
    for row in rows['add-session-availability']:
        c=session_counts[row['runId']]; row.update(c); row['validAlphaSides']=sum(c['alpha_'+x] for x in VALID_ALPHA); row['validAlphaSession']=row['validAlphaSides']>0
        for category,count in c.items():rows['add-rejection-summary'].append(key(row)|dict(category=category,count=count))
    assert len(position_checks)==1774
    for rid,t in trades.items():
        d=entry_rows[rid]; x=exits.get(rid); bars=markets[rid]; n=slot(t['entryDecision']); anchor=bars[n-1]['end']; entry_cutoff=original.instant(d['cutoff']); fill=original.instant(t['filledAt']); end=original.instant(t['lastFillOrSettlementAt']); side=t['side']; strike=number(t['shortStrike']); spot=number(t['entrySpot']); vix=number(t['entryVix']); scale=sigma(spot,vix,n); ruler=number(d.get('ruler')); sel=d['entry']['selected'];
        geometry=t|dict(ordinal=d['journalOrdinal'],cutoff=d['cutoff'],fixedRuler=ruler,sigmaRemaining=scale,remainingSlots=78-n,creditFloor=1,creditCeiling=1.5,deepMargin=number(t['entryCushion'])-.4,pressureMargin=number(t['entryCushion'])-.7,placement='STRUCTURED' if t['lineType'] else 'UNSTRUCTURED',selectedModelCredit=None)
        for g in d['entry']['sides']:
            for c in g.get('candidateAssessments',[]):
                pair=c['pair']; mark=c.get('mark') or {}; credit=number(mark.get('points')); cs=number(pair['shortStrike']); cc=cushion(spot,cs,g['side'],scale); selected=pair==sel['pair'];
                if selected:geometry['selectedModelCredit']=credit
                rows['entry-candidate-geometry'].append(key(t)|dict(ordinal=d['journalOrdinal'],side=g['side'],shortStrike=cs,longStrike=pair['longStrike'],spreadWidth=abs(cs-number(pair['longStrike'])),modelCredit=credit,markObserved=mark.get('observed'),markAvailable=mark.get('available'),cushion=cc,placementThresholdPass=cc>.4 if cc is not None else None,creditFloorPass=credit>=1 if credit is not None else None,creditCeilingPass=credit<=1.5 if credit is not None else None,disposition=c['disposition'],selected=selected,structuralReferences=compact(g.get('lines',[]))))
        rows['entry-geometry'].append(geometry|dict(structuralReferences=compact([g.get('lines',[]) for g in d['entry']['sides']])))
        exit_anchor=bars[slot(x['nominal'])-1]['end'] if x else end; exit_cutoff=original.instant(x['cutoff']) if x else end; exit_spot=value_at(bars,slot(x['nominal']),exit_cutoff) if x else None
        term, payoff, cls=terminal(t,official[t['date']]['value']); old=old_paths[rid]; assert term==D(old['terminalIntrinsicDebit']) and payoff==D(old['terminalPayoffBeforeFees'])
        rows['terminal-payoff-reconciliation'].append(t|dict(officialSettlement=official[t['date']]['value'],settlementProvenance=compact(official[t['date']]),terminalIntrinsicDebit=term,terminalPayoffBeforeFees=payoff,terminalClass=cls,reconciled=True))
        post=[b for b in bars if b['end']>exit_anchor and b['end']>exit_cutoff]; exposed=[b for b in bars if b['end']>anchor and b['end']<=exit_anchor];
        def at_boundary(b, boundary, above):
            c = cushion(b['close'],strike,side,sigma(spot,vix,b['slot']))
            return c is not None and (c>boundary if above else c<=boundary)
        recover=dict(entryPrice=first_recovery(post,lambda b:direction(side)*(b['close']-spot)>=0),strikeFavorable=first_recovery(post,lambda b:direction(side)*(b['close']-strike)>0),deepBoundary=first_recovery(post,lambda b:at_boundary(b,.4,True)),pressureBoundary=first_recovery(post,lambda b:at_boundary(b,.7,True)))
        rows['trade-recovery-summary'].append(key(t)|dict(exitAnchor=exit_anchor,exitCutoff=exit_cutoff,exitSpot=exit_spot,expected=len(post),available=sum(b['close'] is not None for b in post),**recover))
        for h in HORIZONS:
            rows['trade-post-exit-paths'].append(key(t)|dict(exitReason=t['outcome'],exitSpot=exit_spot,exitAnchor=exit_anchor,exitCutoff=exit_cutoff,actualClosingFillOrSettlement=end)|path_metrics(bars,exit_anchor,exit_cutoff,exit_spot,side,h,ruler,scale,strike))
        for b in bars:
            if b['end']<anchor:continue
            c=cushion(b['close'],strike,side,sigma(spot,vix,b['slot'])); row=key(t)|dict(side=side,exitReason=t['outcome'],phase='POST_EXIT_DECISION' if b['end']>exit_anchor else 'ENTRY_TO_EXIT_DECISION',cushion=c,**b)
            rows['trade-underlying-paths'].append(row)
            if cls=='FULL_WIDTH_ITM':rows['tail-event-evidence'].append(row|dict(terminalPayoff=payoff,terminalIntrinsicDebit=term,shortStrike=strike,longStrike=t['longStrike']))
        exit_diagnostics=(x or {}).get('exit') or {}
        rows['trade-pre-exit-diagnostics'].append(key(t)|dict(exitReason=t['outcome'],exitOrdinal=(x or {}).get('journalOrdinal'),exitAnchor=exit_anchor,exitCutoff=exit_cutoff,exitSpot=exit_spot,
            entryToExitMinutes=(exit_anchor-anchor).total_seconds()/60,fillToFinalMinutes=(end-fill).total_seconds()/60,firstPressure=first_recovery(exposed,lambda b:at_boundary(b,.7,False)),
            firstDeep=first_recovery(exposed,lambda b:at_boundary(b,.4,False)),exitPredicates=compact(exit_diagnostics),
            **{f'preceding{h}Valid':sum(b['close'] is not None and exit_anchor-dt.timedelta(minutes=h)<b['end']<=exit_anchor for b in bars) for h in (5,10,15)},
            **{f'preceding{h}SignedMove':direction(side)*(exit_spot-bars[slot(x['nominal'])-1-h//5]['close']) if x and exit_spot is not None and slot(x['nominal'])>h//5 and bars[slot(x['nominal'])-1-h//5]['close'] is not None else None for h in (5,10,15)},
            **path_metrics(bars,anchor,entry_cutoff,spot,side,int((exit_anchor-anchor).total_seconds()/60),ruler,scale,strike)))
        late=final_info[rid]; rows['mechanism-evaluation-ledger'].append(key(t)|dict(rule='SLOT76_FINAL_MARKET',status='RECORDED' if late.get('lateDecision') else 'NOT_REACHED',detail=compact(late),actualOutcome=t['outcome']))

    old_diags=read_csv(handoff/'position-diagnostics.csv'); assert len(old_diags)==len(position_checks)
    for old in old_diags:
        ident=(old['runId'],int(old['ordinal'])); d=position_checks[ident]; assert d['nominal']==old['nominal'] and d['runId'] in trades
        t=trades[d['runId']]; n=slot(d['nominal']); bars=markets[d['runId']]; anchor=bars[n-1]['end']; cutoff=original.instant(d['cutoff']); spot=value_at(bars,n,cutoff); z=d['positionDiagnostics']['retracement']; assert str(z['status'])==old['status']
        for field,src in [('F','favorableClose'),('q','occurrenceSlot'),('Z_F','retracement')]:
            assert (number(old[field])==number(z.get(src))), (ident,field)
        for h in HORIZONS:rows['s1-diagnostic-extension'].append(key(d)|dict(ordinal=ident[1],nominal=d['nominal'],actualExit=t['outcome'],exitPredicates=compact((d.get('exit') or {}).get('evaluated',[])))|path_metrics(bars,anchor,cutoff,spot,t['side'],h,number(d.get('ruler')),sigma(number(t['entrySpot']),number(t['entryVix']),n),number(t['shortStrike'])))
    for name, group, columns in [('forward-path-coverage','decision-side-forward-paths',('variant','horizon','pathStatus')),('entry-geometry-coverage','entry-candidate-geometry',('variant','disposition','selected'))]:
        counts=collections.Counter(tuple(r.get(k) for k in columns) for r in rows[group]); rows[name]=[dict(zip(columns,k))|{'count':v} for k,v in counts.items()]
    # Reconcile every original execution identity independently against the retained session summary.
    identity_counts={}
    for filename, fields, extractor in [
        ('orders.csv',('runId','orderId'),lambda s:[(s['runId'],str(o['order']['id'])) for o in (s.get('finalAccounting') or {}).get('orders',[])]),
        ('fills.csv',('runId','fillId'),lambda s:[(s['runId'],str(f['id'])) for f in ((s.get('finalAccounting') or {}).get('fills') or {}).values()]),
        ('fee-receipts.csv',('runId','runtimeSequence','fillId'),lambda s:[(s['runId'],str(f['runtimeSequence']),str(f['fee']['fillId'])) for f in (s.get('finalAccounting') or {}).get('feeReceipts',[])])]:
        old_keys=[tuple(r[k] for k in fields) for r in read_csv(handoff/filename)]
        new_keys=[k for s in sessions.values() for k in extractor(s)]
        assert collections.Counter(old_keys)==collections.Counter(new_keys),filename
        identity_counts[filename]=dict(rows=len(old_keys),duplicates=len(old_keys)-len(set(old_keys)),unmatched=0)
    for rid,t in trades.items():
        rebuilt=original.summarize_trade(sessions[rid],entry_rows[rid],exits.get(rid))
        for name in ('grossPnl','fillFees','fillFeeAdjustedPnl'):
            assert D(t[name])==rebuilt[name],(rid,name)
        assert t['outcome']==rebuilt['outcome'] and all(rebuilt[k] for k in ('grossReconciled','feesReconciled','netReconciled','settlementComplete'))
    assert verify_original(run)==before
    assert all(digest(pathlib.Path(manifest['archive'])/(date+'.json'))==h for date,h in archive_hashes.items())
    output.mkdir()
    for name,data in rows.items():original.csv_write(output/(name+'.csv'),data)
    original.json_write(output/'add-special-session-traces.json',special)
    reconciliation=dict(population=POPULATION,sessions=len(dates),variantSessions=len(sessions),trades=len(trades),recordedDecisionSides=side_count,positionChecks=len(position_checks),
        terminalReconciled=len(trades),accountingReconciled=len(trades),executionIdentityChecks=identity_counts,rawArchiveHashesVerified=len(archive_hashes),originalSummaryHashes=before,discrepancies=discrepancies,rowCounts={name:len(data) for name,data in rows.items()},
        validAlphaSessions={v:sum(r['validAlphaSession'] for r in rows['add-session-availability'] if r['variant']==v) for v in original.VARIANTS[:3]})
    original.json_write(output/'reconciliation-report.json',reconciliation)
    write_docs(output,reconciliation)
    package_manifest=dict(originalRun=manifest['runId'],originalExecutionSource=SOURCE,originalEvidenceGenerator='52a3dcf3abaa3ad1785084324b756b63c5bf1d31',originalEvidencePackageHash=before['research-handoff.zip'],generatorSha256=digest(pathlib.Path(__file__)),researchPublication=RESEARCH,specification=manifest['specification'],population=POPULATION,extractionDate=dt.datetime.now(dt.timezone.utc).isoformat(),scope='READ_ONLY_DESCRIPTIVE_EXTENSION',rowCounts=reconciliation['rowCounts'],files=sorted(p.name for p in output.iterdir())+['manifest.json','SHA256.json'],limitations='See data dictionary and reconciliation report; no native observation clock or matched experiment.')
    original.json_write(output/'manifest.json',package_manifest)
    hashes={p.name:digest(p) for p in output.iterdir()}; original.json_write(output/'SHA256.json',hashes)
    with zipfile.ZipFile(archive_zip,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(output.iterdir()):z.write(p,p.name)
    with zipfile.ZipFile(archive_zip) as z:
        assert z.testzip() is None
        for name,h in hashes.items():assert hashlib.sha256(z.read(name)).hexdigest()==h
    print(compact(reconciliation)); print('ZIP',archive_zip,archive_zip.stat().st_size,digest(archive_zip),len(hashes)+1)


def write_docs(output,rec):
    # Self-contained definitions and evidence mapping shipped with the structured data.
    docs={
        'add-field-semantics.md': 'PressureEvidence.addSummary sets alignedCurrent to sample at target n even when outcome is MISSING or INSUFFICIENT. addSampleLabel/Availability/SourceSlot are that sample’s original label, modeled label+90 seconds, and source slot (target−1 for H3). No baseline or new extreme is implied. No sample is carried forward. Baseline requires some sample in [f,n−2]. UNMATCHED is a missing-required-sample outcome, not valid alpha.',
        'add-availability-engineering-report.md': 'See add-session-availability and add-slot-alignment for archive row, interval, cutoff, repeat, selection and baseline counts. Archive classifications are descriptive derivations; recorded alpha comes from actual decision projections. The slot trace compares the derived sample value to the final recorded sample prefix. Late labels at slot end are after its cutoff. Counts across stages are separate, particularly H3 source and target.',
        'forward-path-definitions.md': 'Entry window nominal 10:30 through 13:30 (slots 12–48). Reference is the actual VALID close visible by cutoff. Signed favorable movement is close−reference for PCS and reference−close for CCS. MAE is max(0, negative signed movement); MFE max(0, signed movement). Ties use earliest observed bar end. Horizons use nominal time, regular close cap. Close observations must end after cutoff; intrabar high/low requires whole interval starting at or after cutoff. No high/low order assumed. Missing intervals remain in denominator; terminal movement requires last expected close. Ruler units divide by recorded fixed ruler; sigma units divide by reference spot × current VIX /100 × sqrt(remaining slots/19656). Strike cushion only for recorded selected contract. Non-evaluable sides retain identity with unavailable reference. Outcomes are descriptive future observations.',
        'entry-geometry-definitions.md': 'Entry references from actual selected decision and reconciled fill. Candidate records from actual candidateAssessments, with retained mark timestamps, disposition and structural line assessments. Derived candidate cushion = favorable signed strike distance / entry-decision sigma; floor 1.00, ceiling 1.50, placement cushion >0.40, pressure boundary 0.70. These are independent geometry attributes, not reconstructed ordered selection decisions. No missing mark repriced.',
        'exit-path-definitions.md': 'Trade path anchors are recorded nominal entry and exit decision; cutoff and fill/settlement are separate. Entry-to-exit diagnostic path includes future closed bars, with horizons bounded to regular close. Descriptive cushion uses fixed entry spot/VIX × sqrt(remaining slots/19656); undefined at close. Recovery is first observed valid close satisfying the condition; no inference through missing observations. Terminal debit = min(width,max(0,signed adverse settlement distance from strike)); terminal gross payoff = (actual opening credit−intrinsic debit)×100. Decimal exact reconciliation with existing trade-paths. No alternative orders or fills. Post-exit path begins at exit decision, not closing fill; cutoff prevents using earlier observations. Full-width terminal rows include all original trade path observations from entry.',
        'diagnostic-field-definitions.md': 'S1 extension joins original position-diagnostics by runId and journal ordinal; F/q/Z_F/status are compared to retained values. Forward outcomes use current observed close with frozen position reference sigma. Rule ledger contains actual recorded evaluated status/detail, fired list, primary action and eventual recorded outcome. SLOT76_FINAL_MARKET retains actual late fields and marks missing late decision NOT_REACHED. Harvest numerator/denominator are recorded; base numerator denominator is 120. Rule evaluations with unavailable inputs are distinct from NO_TRIGGER. STRUCTURE is absent when original entry line is absent.',
        'extraction-reproduction.md': 'From the published extension generator revision, run `python scripts/v002-evidence-extension.py <completed-run-directory>` only on a separate copy or when the designated extension paths do not exist. The script reads original records and pinned input files and creates a new directory and ZIP. No strategy classes are invoked.',
        'evidence-extension-summary.md': f"Population {rec['sessions']} sessions; {rec['variantSessions']} variant runs; {rec['trades']} trades; {rec['positionChecks']} S1 checks. ADD valid alpha session counts {rec['validAlphaSessions']}. See reconciliation-report.json for row counts and discrepancies. Original data and evidence are read-only; no new trading decisions. Scientific analysis remains pending.",
    }
    mapping=[('ER-01R / RQ-E4 / RQ-I3','add-session-availability.csv; add-slot-alignment.csv; add-special-session-traces.json','444 variant-sessions','Archive timestamps are modeled; native data history unavailable'),('ER-08 / E-H2 / E-H4 / E-H8 / E-H9 / E-H15','decision-side-forward-paths.csv; forward-path-coverage.csv','Entry window sides and six horizons','Unmatched descriptive paths; matched experiment separate'),('Entry geometry / E-H7 / E-H14','entry-geometry.csv; entry-candidate-geometry.csv','161 trades and retained candidates','No repricing, no alternative candidate selection'),('Deep-break and recovery / E-M3','trade-underlying-paths.csv; trade-pre-exit-diagnostics.csv; trade-post-exit-paths.csv; trade-recovery-summary.csv; terminal-payoff-reconciliation.csv; tail-event-evidence.csv','161 trades','Terminal arithmetic only; hold-to-settlement execution not performed'),('E-H12 / mechanisms','s1-diagnostic-extension.csv; mechanism-evaluation-ledger.csv','1774 checks; observed exit evaluations','Matched design and unexercised mechanisms need separate evidence')]
    original.csv_write(output/'hypothesis-evidence-mapping.csv',[dict(item=a,files=b,population=c,limitation=d,descriptiveAnalysis='AVAILABLE_WITH_LIMITATIONS',separateExperiment='REQUIRED_FOR_MATCHED_OR_COUNTERFACTUAL_INFERENCE') for a,b,c,d in mapping])
    docs['research-question-evidence-mapping.md']='\n'.join(f'- {a}: {b}. Population {c}. {d}.' for a,b,c,d in mapping)
    docs['data-dictionary.md']='Original identity keys date, variant, runId and journal ordinal are copied unchanged. Prices are SPX points, credits and debits option points, realized P&L USD. ISO timestamp fields are UTC; nominal and ADD label are regular exchange clock time. Blank means unavailable. JSON fields contain structured recorded or explicitly derived evidence. Refer to the per-workstream definitions.\n\n'+'\n\n'.join(f'## {name}\n{content}' for name,content in docs.items() if name.endswith('definitions.md') or name=='add-field-semantics.md')
    for name,content in docs.items():(output/name).write_text('# '+name[:-3].replace('-',' ').title()+'\n\n'+content+'\n',encoding='utf-8')


if __name__=='__main__':main()
