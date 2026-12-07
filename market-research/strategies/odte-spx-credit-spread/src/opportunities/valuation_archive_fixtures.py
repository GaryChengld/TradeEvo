"""Only synthetic modeled marks enter this prototype generation module."""
import json

from archive_readiness_source import save
from realistic_exit.policy import adjust_debit, path_result, prepare
from run_mr013_market import digest
from valuation_archive_prototype import D, MODEL, VERSION, SyntheticArchive, checked, encode, policy_d_fixture, schedule

CODE = ("valuation_archive_prototype.py", "valuation_archive_fixtures.py")
CONFIG = {"indicator_capture_delay_seconds":10, "contract_multiplier":100, "quality":{
    "maximum_observation_gap_minutes":15, "minimum_credit_points":.30, "minimum_net_return_on_risk":.03,
    "maximum_mae_multiple_of_credit":.5, "minimum_hold_minutes":5, "maximum_oracle_hold_minutes":120}}
SETTINGS = {"baseline":{"entry_factor":1.,"exit_factor":1.,"slippage_points":.025,"round_trip_cost":2.},
            "conservative":{"entry_factor":.8,"exit_factor":1.2,"slippage_points":.05,"round_trip_cost":4.}}
SESSION_CLOSE = 46800
START = SESSION_CLOSE - 1200 + 10
WIDTH = 10.
PROVENANCE = {"sourceId":"fixture-observations", "sha256":digest(b"MR035 synthetic observation fixture v1"), "key":"fixture:range"}
REGISTRY = {PROVENANCE["sourceId"]: PROVENANCE["sha256"]}
CONFIG_HASH = digest(encode({"settings":SETTINGS,"policy_reference":"original-D", "scope":CONFIG}))


def fixture(mode="complete"):
    clocks = schedule(START, SESSION_CLOSE, 10)
    profiles = {k: prepare([(START, START-10, 1.125, None, None)], v, WIDTH, 900, 100)[0] for k,v in SETTINGS.items()}
    p = {"schemaVersion":VERSION,"positionId":"fixture/PCV2/SPX/CALL/001","sourceDataVersion":"synthetic-fixture-v1",
         "pricingModelVersion":MODEL,"pricingModelConfigurationHash":CONFIG_HASH,
         "sessionDate":"2000-01-03","expirationDate":"2000-01-03","instrument":"SPX","side":"CALL",
         "entryObservationTime":START-10,"entryAvailableAt":START,"entrySpot":"6000.00","shortStrike":"6030",
         "longStrike":"6040","spreadWidth":"10","quantity":1,"contractMultiplier":100,"initialShortStrikeDistance":"30.00",
         "constructionPolicyId":"fixture-PCV2","constructionConfigurationHash":digest(b"fixture-PCV2"),
         "rawEntryCredit":"1.125","definitionSourceReferences":[PROVENANCE],
         "entryScenarioRecords":[{"scenarioId":s,"adjustedEntryCredit":str(profiles[s]),
         "entryPriceFactor":str(q["entry_factor"]),"entryExecutionSlippage":str(q["slippage_points"]),
         "transactionCostConfiguration":{"id":"fixture-cost/"+s,"roundTripCost":str(q["round_trip_cost"]),
                                         "currency":"USD","costBasis":"per_spread_round_trip"},
         "numericPrecision":"legacy_binary64_roundtrip"} for s,q in SETTINGS.items()]}
    values = {"complete":[1.125,1.6,.25,1.],
              "ambiguous":[1.125,1.6,.25,1.],
              "missing":[1.125,1.6,.25,1.],
              "deadline":[1.125,1.1,1.1,3.0],
              "missing_interval":[1.125,2.5,.25,1.]}
    observations, original = [], []
    for n,(t,v) in enumerate(zip(clocks, values[mode], strict=True)):
        if n == 1 and mode == "missing":
            continue
        required = 0 < n < len(clocks)-1
        supported = required and not (n == 1 and mode == "missing_interval")
        lo,hi = ((.2,2.5) if mode == "ambiguous" and n == 1 else (v,v)) if supported else (None,None)
        i = {"status":"SUPPORTED" if supported else "MISSING" if required else "NOT_REQUIRED",
             "rawDebitAtHigh":str(hi) if supported else None,"rawDebitAtLow":str(lo) if supported else None,
             "pricingVixValue":"20.00" if supported else None,
             "pricingVixObservationTime":t-310 if supported else None,"pricingVixAvailableAt":t-300 if supported else None,
             "scenarioBounds":[{"scenarioId":s,"adjustedDebitAtHigh":str(adjust_debit(hi,q,WIDTH)),
                 "adjustedDebitAtLow":str(adjust_debit(lo,q,WIDTH))} for s,q in SETTINGS.items()] if supported else [],
             "sourceObservationReferences":[PROVENANCE] if supported else []}
        row = {k:p[k] for k in ("schemaVersion","positionId","sourceDataVersion","pricingModelVersion","pricingModelConfigurationHash")}
        row |= {"observationTime":t-10,"availableAt":t,"elapsedSeconds":t-START,
                "underlyingClose":"6000.00","underlyingHigh":"6001.00","underlyingLow":"5999.00",
                "underlyingIntervalStart":t-310,"underlyingIntervalEnd":t-10,
                "vixValue":"20.00","vixObservationTime":t-10,"vixAvailableAt":t,
                "remainingTimeToExpiration":SESSION_CLOSE-(t-10),"remainingShortStrikeDistance":"30.00",
                "rawShortOptionValue":None,"rawLongOptionValue":None,"rawSpreadDebit":str(v),
                "scenarioValuations":[{"scenarioId":s,"adjustedLiquidationDebit":str(adjust_debit(v,q,WIDTH)),
                   "appliedExitPriceFactor":str(q["exit_factor"]), "appliedExecutionSlippage":str(q["slippage_points"]),
                   "clippingSemantics":"clip_adjusted_to_0_width","valuationSupportStatus":"SUPPORTED"}
                                      for s,q in SETTINGS.items()],
                "intervalValuationSupport":i,"valuationStatus":"PARTIAL" if required and not supported else "SUPPORTED",
                "missingReasonCodes":["RAW_INTERVAL_MISSING"] if required and not supported else [],
                "sourceObservationReferences":[PROVENANCE]}
        observations.append(row)
        original.append((t,t-10,v,lo,hi))
    return p, observations, original


def outcome(archive, s, consumer):
    p = json.loads(archive.position)
    r = archive.reader(p["positionId"],s)
    event, reason = policy_d_fixture(r, archive.clocks, WIDTH, 1, CONFIG, SESSION_CLOSE)
    r.close_reader()
    out = {"schemaVersion":VERSION,"positionId":p["positionId"],"scenarioId":s,"consumerId":consumer,
           "exitAvailableAt":event["exit_second"] if event else None,"reason":reason,
           "adjustedExitDebit":str(event["debit_points"]) if event else None,
           "netPayoff":str(event["net_pnl_dollars"]) if event else None,
           "status":"RESOLVED" if event else "UNRESOLVED","archiveSha256":archive.sequence_hash()}
    checked("LifecycleResult",out)
    return out,event


def demonstration():
    material, manifests, outcomes, parity = {}, [], [], []
    for mode in ("complete","ambiguous","missing","missing_interval","deadline"):
        p, observations, raw = fixture(mode)
        a = SyntheticArchive.create(p,observations,SESSION_CLOSE,10,REGISTRY,CONFIG_HASH)
        original_hash = a.sequence_hash()
        first = None
        for s in ("conservative","baseline"):
            out, event = outcome(a,s,"independent-"+s)
            outcomes.append(out | {"fixture":mode})
            manifests.append({"fixture":mode,"manifest":a.manifest(s)})
            credit, marks = prepare(raw,SETTINGS[s],WIDTH,900,100)
            old = path_result(raw,credit,marks,D,WIDTH,SETTINGS[s],CONFIG,SESSION_CLOSE)["event"]
            if mode not in ("missing","missing_interval"):
                expected = old if old and old["assessable"] and not old["ambiguous"] else None
                if event != expected:
                    raise ValueError("fixture parity differs from the inherited pure Policy D calculator")
                if old is not None and out["reason"] != old["reason"]:
                    raise ValueError("fixture exit priority differs")
                parity.append({"fixture":mode,"scenario":s,"verified":True,"reason":out["reason"]})
            elif mode == "missing_interval" and (event is not None or out["reason"] != "unresolved_interval"):
                raise ValueError("unsupported interval was treated as an executable exit")
            if s == "conservative":
                first = encode(out)
            elif first != encode(outcome(a,"conservative","independent-conservative")[0]):
                raise ValueError("later reader changed the first result")
            if a.sequence_hash()!=original_hash:
                raise ValueError("lifecycle reader mutated archive sequence")
        material[mode] = {"definition":p,"observations":observations}
    complete = [o for o in outcomes if o["fixture"]=="complete"]
    if not complete[0]["exitAvailableAt"] < complete[1]["exitAvailableAt"]:
        raise ValueError("independent scenario readers did not exercise subsequent observations")
    return material, manifests, outcomes, parity


def run():
    fixture_, manifest, results, parity = demonstration()
    from archive_readiness_source import REL, REPO, verify_receipt
    _, m, commit = verify_receipt("historical","historical-capability-freeze.json")
    schemas = {p.relative_to(REPO).as_posix(): digest(p.read_bytes().replace(b"\r\n", b"\n"))
               for p in sorted((REPO / REL / "schemas").glob("*.schema.json"))}
    save("synthetic", m["dates"], CODE, {"historical_commit":commit,"synthetic_only":True,"pricer_used":False,
                                        "schema_hashes":schemas},
         {"synthetic-fixtures.json":fixture_,"fixture-completeness.json":manifest,
          "fixture-lifecycle-results.json":results,"fixture-parity.json":parity},{})


if __name__ == "__main__":
    run()
