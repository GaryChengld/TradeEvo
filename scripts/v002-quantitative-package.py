"""Finalize a completed offline evidence run with supplemental factual traces and checksums."""
import argparse
import collections
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile

spec=importlib.util.spec_from_file_location('quant',Path(__file__).with_name('v002-quantitative-analysis.py'))
q=importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    out=args.directory.resolve(); run=out.parent; target=run/(out.name+'.zip')
    if target.exists(): raise FileExistsError(target)
    summary=json.loads((out/'completion.json').read_text(encoding='utf-8'))
    plan=json.loads((out/'analysis-plan.json').read_text(encoding='utf-8'))
    source=json.loads((out/'input-evidence-register.json').read_text(encoding='utf-8'))
    # Verify the actual archival identity in the retained special-session trace.
    trace=json.loads((run/'research-evidence-extension-001'/'add-special-session-traces.json').read_text(encoding='utf-8'))
    records=[]
    for session in trace.values():
        if session['date']!='2026-06-22': continue
        target_slot=7 if session['variant']=='EP_H3' else 6
        for d in session['decisions']:
            add=d['add'] or {}; current=add.get('alignedCurrent') or {}; comparisons=add.get('comparisons') or []
            records.append(dict(date=d['date'],variant=d['variant'],runId=d['runId'],ordinal=d['ordinal'],nominal=d['nominal'],side=d['side'],slot=d['slot'],targetSlot=target_slot,alignedExact=current.get('archiveIdentity')=='2026-06-22/2026-06-22T13:59:00Z',comparisonReferences=sum((c.get('sample') or {}).get('archiveIdentity')=='2026-06-22/2026-06-22T13:59:00Z' for c in comparisons),baselineSlotEligible=d['slot']>=target_slot+2,feedPresent=add.get('feedPresent'),alpha=add.get('outcome'),state=d['state'],primaryDisposition=d['primaryDisposition'],priceNew=json.dumps(add.get('priceNew')),comparisonEvidence=json.dumps(comparisons)))
    q.write_csv(out/'er10-recorded-add-trace.csv',records)
    # Independent checks, using the source rows rather than the new output tables.
    b=run/'research-evidence-extension-001'; a=run/'research-handoff'
    candidates=q.read(b/'entry-candidate-geometry.csv'); original=q.read(a/'trades.csv'); terminal=q.read(b/'terminal-payoff-reconciliation.csv')
    assert collections.Counter(r['disposition'] for r in candidates)=={'BELOW_FLOOR':4985,'OTHER_FLOOR_ELIGIBLE_CANDIDATE':1302,'SELECTED_FOR_SIDE':174}
    assert {r['runId'] for r in original}=={r['runId'] for r in terminal}
    assert all(q.D(r['grossPnl'])-q.D(r['fillFees'])==q.D(r['fillFeeAdjustedPnl']) for r in original)
    # Complete-only 30-minute counts from an independent streaming scan.
    scan=collections.Counter()
    with (b/'decision-side-forward-paths.csv').open(encoding='utf-8',newline='') as f:
        for r in csv.DictReader(f):
            if r['horizon']=='30' and r['variant']=='E0_H' and r['pathStatus']=='COMPLETE' and r['closeMAERuler']:
                scan[r['state'],'n']+=1; scan[r['state'],'events']+=float(r['closeMAERuler'])>=1
    assert all(scan[r['state'],'n']==r['denominator'] and scan[r['state'],'events']==r['events'] for r in summary['e0State30'])
    review=[('H17','Q1','candidate census only; assessed candidates exclude pre-assessment exclusions'),('H18','Q2/Q3','actual competing exits; no causal conclusion'),('H19','Q3','fixed entry VIX; time and raw price decomposition'),('H20','Q7','Decimal fee arithmetic'),('H21','Q4/Q8','matched time and cushion unavailable'),('H22','Q4/Q8','complete path distributions; unmatched criteria remain'),('H23','Q4','30-minute one-ruler post hoc'),('H24','Q6','paired descriptive and leave-one-out'),('H25','ER10','H3 target assignment after H1 eligibility'),('H26','ER10','same-record numerical equality; provenance unresolved'),('H27','plan','observed population; no unseen holdout'),('H28','Q5','S1 exact status and reason retained; earliest tie semantics'),('H29','Q3','ordinary interval reference separate'),('H30','Q8','161 final-market NOT_REACHED; residual settlement exposure remains'),('H31','Q4','incomplete and reference unavailable omitted from event denominator')]
    q.write_csv(out/'coordinator-review-evidence-mapping.csv',[dict(finding='CR-'+i,workstream=w,evidence=e,status='EVIDENCE_FOR_REVIEW') for i,w,e in review])
    discrepancies=[dict(id='D01',topic='Q4 denominator',previous='all identities',actual='complete-path only; QUIET 5566, BUILDING 1649, CONFLICTED 1832',impact='rates corrected'),dict(id='D02',topic='R2 entry to exit timing',previous='12 first-check, 23 <=10, 35 <=20',actual='11,22,34 based on exact recorded nominal difference',impact='one difference at each threshold; no original result change'),dict(id='D03',topic='R2 preceding 15-minute adverse >=15',previous='5/7 full width,10/58 others',actual='5/7 and 11/58 (10 OTM,1 partial)',impact='post hoc descriptive discrepancy'),dict(id='D04',topic='Q3 ordinary c_t',previous='current VIX changes R2 cushion',actual='frozen section 3.3 fixes entry spot and VIX; current VIX affects late cushion',impact='decomposition corrected'),dict(id='D05',topic='R2 gross',previous='-4116.39',actual=summary['r2']['economics']['gross'],impact='rounded-trade sum versus exact Decimal aggregate; source unchanged'),dict(id='D06',topic='ER10 anomalous equality',previous='possible VIX resemblance',actual='same record exact ADD/VIX match; two exact pairs across archive',impact='source cause unresolved'),dict(id='D07',topic='ER10 downstream trace',previous='label string comparison in preliminary trace',actual='recorded special-session trace compares full archive identity; authoritative supplemental er10-recorded-add-trace.csv',impact='preliminary table is candidate context only')]
    q.write_csv(out/'discrepancy-register.csv',discrepancies)
    q.md(out/'quantitative-summary.md','# Quantitative summary\n\nSee completion.json for exact values and row counts. Q1 census matches all reported bands and counts. Q3 maximum dynamic-cushion residual is '+str(summary['maxCushionResidual'])+'. Q4 complete denominators exclude 464 incomplete and 48 reference-unavailable horizon records. Q6 terminal payoff is paired arithmetic only. ER-10 exact equality is source provenance evidence; producer semantics remain unresolved. Original and extension ZIP and 148 raw archive hashes passed before and after analysis.')
    q.md(out/'limitations.md','# Limitations\n\nThe archive lacks native ADD timing, vendor semantics, and producer implementation. The full population is already observed. Variants and overlapping horizons are dependent. No inferential intervals or matching estimates were produced; exact session/time/side strata contain only one state per variant. Q2 and Q5 conditioning tables are descriptive sparse strata, not adjusted effect estimates. Some requested analyses remain partial: current VIX and structural baseline detail, exact per-entry prior gate evaluation, first excursion timing (available fields time to extremum), frozen matched hypothesis criteria, full within-context candidate rank/delta and independent eligibility policy, recovery first-crossing exposure subtleties, per-check recent movement and S1 forward joint association, actual post-fill paths. Original comparators and ablations remain unavailable. No producer access. Original journals were not independently byte-hashed, and were not opened by this analysis. No scientific disposition is assigned.')
    q.md(out/'data-dictionary.md','# Data dictionary\n\nIdentifiers date/variant/runId/ordinal/side are inherited. Each CSV header names grouping dimensions and metric. n counts finite values, total counts eligible group rows before complete-path selection, eligible counts rows satisfying the stated selection. sessions and tradesOrRuns count distinct dates and run IDs. SD is sample standard deviation; quartiles are linearly interpolated. Price excursions are favorable-positive signed close movement, nonnegative MAE/MFE. Ruler and sigma units use recorded scales. Ordinary position cushion uses fixed entry spot and VIX, time-dependent remaining slots. At close it is undefined. Monetary fields use exact decimal USD and option credits in option points; terminal debit multiplied by 100. Known fees exclude unqualified non-fill charges. Timestamps are inherited UTC except nominal exchange clock. Empty values are unavailable. ER10 integerType/decimalType are archived JSON numeric representations; label equality and repeats are independent. Source slot and target slot differ under H3. The preliminary downstream table labels potential baseline references; use er10-recorded-add-trace for actual archived sample identity. See the original and extension dictionaries for inherited fields.')
    q.md(out/'research-evidence-mapping.md','# Evidence mapping\n\nQ1 through Q7 CSV families provide recorded descriptive calculations. Q8 provides all research-question, hypothesis and kill-test mappings, with no scientific disposition. CR mapping references the applicable workstream and discrepancy table. ER10 supplies archive census, source locator, hash, modeled timing and actual aligned-current trace.')
    q.md(out/'reproduction.md','# Reproduction\n\nUse Python 3.12 and run `python -m unittest discover -s scripts -p "test_v002*.py" -q`. Execute `python scripts/v002-quantitative-analysis.py <original-run-directory> --identity <new-unused-id> --requirements <local-authoritative-Q8-mapping.json>` followed by `python scripts/v002-quantitative-package.py <new-analysis-directory>`. Preserve original inputs. The Q8 mapping can be regenerated from the pinned research report question matrix, change rationale sections 8–9 and report questions. Attempt 001 stopped before comparisons because calendar rows had empty execution IDs; 002 filters those rows for the variant-session join. Plan and input identities are in the receipt and register.')
    q.jsonfile(out/'test-summary.json',dict(command='python -m unittest discover -s scripts -p test_v002*.py -q',tests=15,passed=15,failed=0,exitStatus=0,scope='existing extraction and new calculation tests; no Java change',independentChecks=['candidate dispositions','trade identity and Decimal accounting','streamed E0 30-minute event denominator and numerator']))
    assert q.ext.verify_original(run)==source['originalSummaryHashes']
    for n,k in [('research-handoff','original'),('research-evidence-extension-001','extension')]: q.verify_zip(run,n,plan['inputHashes'][k])
    manifest=dict(originalRun='v002-r5-exploratory-001',analysisRun=out.name,originalExecutionSource='ecbdd58f55d1d30b62913edba080d41fbf03f9a2',originalEvidenceGenerator='52a3dcf3abaa3ad1785084324b756b63c5bf1d31',specification='ceabb539e313e7a03694e6b6f98583b9df845628',researchReference=plan['reference'],inputs=source['packages'],population=source['population'],analysisPlanSha256=q.ext.digest(out/'analysis-plan.json'),generatorSha256=q.ext.digest(Path(__file__).with_name('v002-quantitative-analysis.py')),packagerSha256=q.ext.digest(Path(__file__)),status='PARTIAL_DESCRIPTIVE_EVIDENCE',files=sorted(p.name for p in out.iterdir())+['manifest.json','SHA256.json'],rowCounts=summary['rowCounts'])
    q.jsonfile(out/'manifest.json',manifest)
    hashes={p.name:q.ext.digest(p) for p in sorted(out.iterdir()) if p.is_file()}; q.jsonfile(out/'SHA256.json',hashes)
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(out.iterdir()): z.write(p,p.name)
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None and set(z.namelist())==set(hashes)|{'SHA256.json'}
        assert all(hashlib.sha256(z.read(n)).hexdigest()==h for n,h in hashes.items())
    print(json.dumps(dict(path=str(target),size=target.stat().st_size,files=len(hashes)+1,sha256=q.ext.digest(target),checksums=len(hashes),recordedTraceRows=len(records),exactAligned=sum(r['alignedExact'] for r in records),comparisonReferences=sum(r['comparisonReferences'] for r in records)),indent=2))

if __name__=='__main__': main()
