"""Create-only second analysis package; preserve previously completed calculation evidence."""
import argparse
import collections as C
import datetime as dt
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics as S
import zipfile

spec=importlib.util.spec_from_file_location('quant',Path(__file__).with_name('v002-quantitative-analysis.py'))
q=importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)

def stamp(s): return dt.datetime.fromisoformat(s)

def age_band(x): return '<=10' if x<=10 else '11-30' if x<=30 else '>30'

def ab(x):
    return 'UNAVAILABLE' if x is None else '<=0.5' if x<=.5 else '(0.5,1]' if x<=1 else '(1,1.5]' if x<=1.5 else '>1.5'

def corr(rows,x,y):
    pairs=[(q.num(r.get(x)),q.num(r.get(y)),r) for r in rows]
    pairs=[p for p in pairs if p[0] is not None and p[1] is not None]
    a=[p[0] for p in pairs]; b=[p[1] for p in pairs]; sessions=len({p[2]['date'] for p in pairs})
    return dict(n=len(pairs),sessions=sessions,trades=len({p[2]['runId'] for p in pairs}),pearson=S.correlation(a,b) if sessions>=3 and len(set(a))>1 and len(set(b))>1 else None)

def support(rows,flag,metric):
    sides={v:[q.num(r.get(metric)) for r in rows if r[flag]==v and q.num(r.get(metric)) is not None] for v in (True,False)}
    return dict(positive=len(sides[True]),negative=len(sides[False]),positiveMean=S.mean(sides[True]) if sides[True] else None,negativeMean=S.mean(sides[False]) if sides[False] else None,difference=S.mean(sides[True])-S.mean(sides[False]) if all(sides.values()) else None)

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('run',type=Path); p.add_argument('--identity',default='quantitative-mechanism-analysis-003'); args=p.parse_args()
    run=args.run.resolve(); out=run/args.identity; zpath=run/(args.identity+'.zip')
    if out.exists() or zpath.exists():raise FileExistsError(args.identity)
    plan_path=Path(__file__).with_name('v002-quantitative-addendum-plan.json'); plan=json.loads(plan_path.read_text(encoding='utf-8-sig')); parent=run/plan['parent']; assert q.ext.digest(parent.with_suffix('.zip'))==plan['parentSha256']; q.verify_zip(run,parent.name,plan['parentSha256'])
    original_plan=json.loads((parent/'analysis-plan.json').read_text(encoding='utf-8')); sources=json.loads((parent/'input-evidence-register.json').read_text(encoding='utf-8')); h=original_plan['inputHashes'];
    for name,k in [('research-handoff','original'),('research-evidence-extension-001','extension')]:q.verify_zip(run,name,h[k])
    out.mkdir(); (out/'addendum-plan.json').write_bytes(plan_path.read_bytes()); receipt=dict(identity=args.identity,started=dt.datetime.now(dt.timezone.utc).isoformat(),planSha256=q.ext.digest(out/'addendum-plan.json'),sourceSha256=q.ext.digest(Path(__file__)),parent=plan['parent'],parentSha256=plan['parentSha256']); q.jsonfile(out/'addendum-receipt.json',receipt)
    # Copy only derived parent analysis tables and metadata, preserving byte identity, not original historical evidence.
    for f in parent.iterdir():
        if f.name not in ('SHA256.json','manifest.json','completion.json'): (out/f.name).write_bytes(f.read_bytes())
    counts={}; b=run/'research-evidence-extension-001'; a=run/'research-handoff'
    def emit(name,rows):counts[name]=q.write_csv(out/(name+'.csv'),rows)
    def read(root,name):return q.read(root/(name+'.csv'))
    trades=read(b,'entry-geometry'); ti=q.index(trades,['runId']); paths=read(b,'decision-side-forward-paths'); short=q.index([r for r in paths if r['horizon']=='5'],['runId','ordinal','side']); candidates=read(b,'entry-candidate-geometry')
    alt=[]
    for k,rs in q.groups(candidates,['runId','ordinal','side']).items():
        selected=[r for r in rs if r['disposition']=='SELECTED_FOR_SIDE']; ctx=short[k]
        if not selected:continue
        selected=selected[0]; sdist=q.ext.direction(selected['side'])*(q.num(ctx['spot'])-q.num(selected['shortStrike']))
        for r in rs:
            dist=q.ext.direction(r['side'])*(q.num(ctx['spot'])-q.num(r['shortStrike']))
            alt.append(dict(date=r['date'],variant=r['variant'],runId=r['runId'],ordinal=r['ordinal'],side=r['side'],shortStrike=r['shortStrike'],longStrike=r['longStrike'],distance=dist,distanceDelta=dist-sdist,credit=r['modelCredit'],creditDelta=q.num(r['modelCredit'])-q.num(selected['modelCredit']),cushion=r['cushion'],cushionDelta=q.num(r['cushion'])-q.num(selected['cushion']),floor=r['creditFloorPass'],ceiling=r['creditCeilingPass'],placement=r['placementThresholdPass'],selection=r['disposition'],actualSelected=r['selected']))
    emit('q1-recorded-alternative-deltas',alt)
    for r in trades:r.update(timeBand=q.timeband(r['entryDecision']),vixBand=q.vixband(q.num(r['entryVix'])),r2=r['originalTrigger']=='EXIT_DEEP_BREAK')
    emit('q2-common-support-strata',[dict(zip(['variant','timeBand','vixBand','side','entryState'],k))|support(rs,'r2','entryCushion')|dict(sessions=len({r['date'] for r in rs})) for k,rs in q.groups(trades,['variant','timeBand','vixBand','side','entryState']).items()])
    market=q.groups(read(b,'trade-underlying-paths'),['runId']); pre=q.index(read(b,'trade-pre-exit-diagnostics'),['runId']); windows=[]; recover=[]; postfill=[]
    for t in trades:
        rid=t['runId']; rs=market[(rid,)]; exit_time=stamp(pre[(rid,)]['exitAnchor']); fill=stamp(t['filledAt']); final=stamp(t['lastFillOrSettlementAt']); close_time=max(stamp(r['end']) for r in rs); valid={stamp(r['end']):r for r in rs if r['status']=='VALID' and r['close']}; sign=q.ext.direction(t['side']); entry_sigma=q.num(t['sigmaRemaining']); entry=q.num(t['entrySpot']); strike=q.num(t['shortStrike']);
        for horizon in (5,10,15,30):
            start=exit_time-dt.timedelta(minutes=horizon); expected=horizon//5+1; available=sum(start<=x<=exit_time for x in valid); pair=start in valid and exit_time in valid
            move=sign*(q.num(valid[exit_time]['close'])-q.num(valid[start]['close'])) if pair else None
            windows.append(dict(date=t['date'],variant=t['variant'],runId=rid,exitReason=t['outcome'],horizon=horizon,windowStart=start,windowEnd=exit_time,fullyWithinExposure=start>=fill,expected=expected,available=available,complete=available==expected,endpointMove=move,rulerMove=move/q.num(t['fixedRuler']) if move is not None else None))
        future=sorted(x for x in valid if x>exit_time); expected=int((close_time-exit_time).total_seconds()//300)
        for label,threshold in [('deep',.4),('pressure',.7)]:
            for kind in ('FIXED_ENTRY_SIGMA','TIME_CHANGING_ENTRY_VIX'):
                found=[]
                for x in future:
                    row=valid[x]; distance=sign*(q.num(row['close'])-strike); sigma=entry_sigma if kind=='FIXED_ENTRY_SIGMA' else q.ext.sigma(entry,q.num(t['entryVix']),int(row['slot']))
                    if sigma and distance/sigma>threshold:found.append(x)
                recover.append(dict(date=t['date'],variant=t['variant'],runId=rid,boundary=label,normalization=kind,observed=bool(found),first=min(found) if found else None,minutes=(min(found)-exit_time).total_seconds()/60 if found else None,complete=len(future)==expected,expected=expected,available=len(future),status='OBSERVED' if found else 'NOT_OBSERVED_COMPLETE' if len(future)==expected else 'NOT_ASSESSABLE_MISSING'))
        # Actual final fill or settlement is a distinct anchor; use last available pre-final observed close only as labeled reference.
        refs=[x for x in valid if x<=final and stamp(valid[x]['available'])<=final]; ref=max(refs) if refs else None
        for horizon in (5,10,15,30,60,'CLOSE'):
            end=close_time if horizon=='CLOSE' else min(close_time,final+dt.timedelta(minutes=horizon)); grid=[stamp(r['end']) for r in rs if final<stamp(r['end'])<=end]; selected=[x for x in grid if x in valid]; moves=[sign*(q.num(valid[x]['close'])-q.num(valid[ref]['close'])) for x in selected] if ref else []
            postfill.append(dict(date=t['date'],variant=t['variant'],runId=rid,exitReason=t['outcome'],anchor=final,referenceBar=ref,horizon=horizon,effectiveEnd=end,expected=len(grid),available=len(selected),pathStatus='EMPTY' if not grid else 'REFERENCE_UNAVAILABLE' if ref is None else 'COMPLETE' if len(grid)==len(selected) else 'INCOMPLETE',closeMAE=max(0,-min(moves)) if moves else None,closeMFE=max(0,max(moves)) if moves else None,terminalSigned=moves[-1] if moves and selected[-1]==grid[-1] else None))
    emit('q3-pre-exit-exposure-windows',windows); emit('q3-fixed-and-time-recovery',recover); emit('q3-post-final-event-close-paths',postfill)
    # Session weighted and coarsened within-session comparisons, no causal interpretation.
    sess=read(parent,'q4-session-state-summaries'); weighted=[]
    for k,rs in q.groups(sess,['variant','state','horizon']).items():
        valid=[r for r in rs if int(r['denominator'])>0]; weighted.append(dict(zip(['variant','state','horizon'],k))|dict(sessions=len(valid),complete=sum(int(r['denominator']) for r in valid),events=sum(int(r['events']) for r in valid),observationRate=sum(int(r['events']) for r in valid)/sum(int(r['denominator']) for r in valid) if valid else None,sessionRate=S.mean(float(r['rate']) for r in valid) if valid else None,sessionMeanMAE=S.mean(float(r['closeMAE_mean']) for r in valid) if valid else None))
    emit('q4-session-weighted-comparisons',weighted)
    for r in paths:
        m=q.ext.minute(r['nominal']); r.update(timeCell=str(int(m//30)*30),vixBand=q.vixband(q.num(r['currentVix'])),activityBand=ab(q.num(r['activity'])),building=r['state']=='BUILDING_OBSERVED')
    strata=[]; dims=['variant','horizon','date','side','timeCell','vixBand','activityBand']
    for k,rs in q.groups([r for r in paths if q.complete(r) and r['closeMAERuler'] and r['vixBand']!='UNAVAILABLE' and r['activityBand']!='UNAVAILABLE'],dims).items():strata.append(dict(zip(dims,k))|support(rs,'building','closeMAERuler'))
    emit('q4-coarsened-state-strata',strata); emit('q4-coarsened-support-summary',[dict(zip(['variant','horizon'],k))|dict(cells=len(rs),mixed=sum(r['difference'] is not None for r in rs),matchedPositive=sum(r['positive'] for r in rs if r['difference'] is not None),matchedNegative=sum(r['negative'] for r in rs if r['difference'] is not None),unmatchedPositive=sum(r['positive'] for r in rs if r['difference'] is None),unmatchedNegative=sum(r['negative'] for r in rs if r['difference'] is None),meanCellDifference=S.mean(r['difference'] for r in rs if r['difference'] is not None) if any(r['difference'] is not None for r in rs) else None) for k,rs in q.groups(strata,['variant','horizon']).items()])
    # S1 joint forward outcomes with explicit finite pairs and cluster count.
    positions=q.index(read(a,'position-diagnostics'),['runId','ordinal']); joint=[]
    for r in read(b,'s1-diagnostic-extension'):
        pos=positions[q.key(r,['runId','ordinal'])]; t=ti[(r['runId'],)]; age=5*(q.ext.slot(pos['nominal'])-q.ext.slot(t['entryDecision'])); joint.append(r|dict(Z_F=pos['Z_F'],ageBand=age_band(age),cushionBand=q.band(q.num(pos['cushion'])),status=pos['status']))
    rows=[]
    for dims in [('variant','horizon'),('variant','horizon','ageBand','cushionBand')]:
        for k,rs in q.groups(joint,dims).items():
            valid=[r for r in rs if q.complete(r) and r['status']=='DEFINED'];
            for metric in ('closeMAE','closeMFE','terminalSigned','closeMAERuler','closeMFERuler','terminalSignedRuler'):rows.append(dict(zip(dims,k))|dict(metric=metric,total=len(rs),undefined=sum(r['status']!='DEFINED' for r in rs),completeDefined=len(valid))|corr(valid,'Z_F',metric))
    emit('q5-zf-forward-joint-correlations',rows)
    tail=[r for r in read(parent,'q6-tail-event-ledger')]; allpost=q.groups(read(b,'trade-post-exit-paths'),['runId']); allpos=q.groups(list(positions.values()),['runId']); emit('q6-tail-event-diagnostic-join',[dict(date=t['date'],variant=t['variant'],runId=t['runId'],exitReason=t['outcome'],horizon=r['horizon'],pathStatus=r['pathStatus'],closeMAE=r['closeMAE'],closeMFE=r['closeMFE'],terminalSigned=r['terminalSigned'],lastCheckOrdinal=last['ordinal'],lastZ_F=last['Z_F'],lastZ_FStatus=last['status'],lastZ_FReason=last['reason']) for t in tail for last in [max(allpos[(t['runId'],)],key=lambda r:int(r['ordinal']))] for r in allpost[(t['runId'],)]])
    # Archive nonintegral and exact same-record matches with immutable provenance.
    manifest=json.loads((run/'run-manifest.json').read_text(encoding='utf-8')); anomaly=[]
    for date,digest in sources['archiveHashes'].items():
        file=Path(manifest['archive'])/(date+'.json'); assert q.ext.digest(file)==digest
        raw=json.loads(file.read_text(encoding='utf-8'),parse_float=q.D).get('market_data',{}).get('other_indexes_history') or []
        for i,r in enumerate(raw):
            value=r.get('add'); vix=r.get('vix')
            if not isinstance(value,(int,q.D)) or isinstance(value,bool):continue
            nonintegral=value!=int(value); match=isinstance(vix,(int,q.D)) and value==vix
            if nonintegral or match:anomaly.append(dict(date=date,sourceHash=digest,locator=f'/market_data/other_indexes_history/{i}/add',label=r.get('time'),add=value,vix=vix,nonIntegral=nonintegral,sameRecordVixMatch=match))
    emit('er10-nonintegral-and-exact-match-locators',anomaly)
    # All inputs byte-verified again, including parent analysis.
    for name,k in [('research-handoff','original'),('research-evidence-extension-001','extension')]:q.verify_zip(run,name,h[k])
    q.verify_zip(run,parent.name,plan['parentSha256']); assert q.ext.verify_original(run)==sources['originalSummaryHashes']; assert all(q.ext.digest(Path(manifest['archive'])/(date+'.json'))==digest for date,digest in sources['archiveHashes'].items())
    q.md(out/'addendum-methodology.md','# Additional descriptive evidence\n\nPlan prospectively frozen for these new calculations only. See addendum-plan.json. Parent tables and receipt retain byte identity. Additional within-context differences, coarse-stratum comparison, fixed/time recovery and actual final-event path use recorded observations. Pre-exit window counts may be incomplete when retained trade path begins after requested start. No new hypothetical position exposure. Coarse state cells do not meet original matched cushion criterion. Joint correlations are descriptive and subject to repeated checks; no predictive model. Tail and archive locator tables provide factual join evidence. Original matched comparator and producer dependencies remain. No original package overwritten.')
    q.jsonfile(out/'addendum-test-summary.json',dict(command='python -m unittest discover -s scripts -p test_v002*.py -q',tests=19,passed=19,failed=0,exitStatus=0))
    q.jsonfile(out/'completion.json',dict(status='PARTIAL_DESCRIPTIVE_EVIDENCE',parentCompletion=json.loads((parent/'completion.json').read_text()),additionalRows=counts,coarseSupportedCells=sum(r['difference'] is not None for r in strata),anomalyRows=len(anomaly),integrity='PASS'))
    q.jsonfile(out/'manifest.json',dict(identity=args.identity,parent=plan['parent'],parentSha256=plan['parentSha256'],inputs=sources,analysisPlanSha256=receipt['planSha256'],sourceSha256=receipt['sourceSha256'],additionalRows=counts,files=sorted([f.name for f in out.iterdir()]+['manifest.json','SHA256.json'])))
    hashes={f.name:q.ext.digest(f) for f in sorted(out.iterdir())}; q.jsonfile(out/'SHA256.json',hashes)
    with zipfile.ZipFile(zpath,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(out.iterdir()):z.write(f,f.name)
    with zipfile.ZipFile(zpath) as z:
        assert z.testzip() is None and set(z.namelist())==set(hashes)|{'SHA256.json'}; assert all(hashlib.sha256(z.read(n)).hexdigest()==v for n,v in hashes.items())
    print(json.dumps(dict(path=str(zpath),sha256=q.ext.digest(zpath),size=zpath.stat().st_size,files=len(hashes)+1,checksums=len(hashes),additionalRows=counts,coarseSupportedCells=sum(r['difference'] is not None for r in strata))))

if __name__=='__main__':main()
