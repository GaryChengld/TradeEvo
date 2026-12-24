"""Offline quantitative summaries of existing V002 evidence. No strategy invocation."""
import argparse
import collections as C
import csv
import datetime as dt
from decimal import Decimal as D
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import statistics as S
import zipfile

EXT = Path(__file__).with_name('v002-evidence-extension.py')
spec = importlib.util.spec_from_file_location('extension', EXT)
ext = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ext)

def read(path):
    return ext.read_csv(path)

def key(row, fields):
    return tuple(row[f] for f in fields)

def index(rows, fields):
    out = {}
    for row in rows:
        k = key(row, fields)
        if k in out:
            raise ValueError(f'Duplicate key {fields}: {k}')
        out[k] = row
    return out

def groups(rows, fields):
    out = C.defaultdict(list)
    for row in rows:
        out[key(row, fields)].append(row)
    return out

def num(value):
    return float(value) if value not in ('', None) else None

def truth(value):
    return value is True or value == 'True'

def band(c):
    return 'UNAVAILABLE' if c is None else '<=0.40' if c <= .4 else '(0.40,0.70]' if c <= .7 else '>0.70'

def vixband(v):
    return 'UNAVAILABLE' if v is None else '<50/3' if v < 50/3 else '[50/3,20)' if v < 20 else '[20,30)' if v < 30 else '>=30'

def timeband(t):
    return 'UNAVAILABLE' if not t else '10:30-11:25' if t < '11:30' else '11:30-12:25' if t < '12:30' else '12:30-13:30'

def quantile(xs, p):
    position = (len(xs)-1)*p
    lo = int(position)
    return xs[lo]+(xs[min(lo+1,len(xs)-1)]-xs[lo])*(position-lo)

def stats(values):
    xs = sorted(v for v in values if v is not None and math.isfinite(v))
    return dict(n=len(xs),mean=S.mean(xs),sd=S.stdev(xs) if len(xs)>1 else None,median=S.median(xs),q25=quantile(xs,.25),q75=quantile(xs,.75),minimum=xs[0],maximum=xs[-1]) if xs else dict(n=0)

def summary(rows, dimensions, metrics, predicate=lambda r: True):
    result=[]
    for k, rs in sorted(groups(rows, dimensions).items()):
        eligible=[r for r in rs if predicate(r)]
        for metric in metrics:
            result.append(dict(zip(dimensions,k)) | dict(metric=metric,total=len(rs),eligible=len(eligible),sessions=len({r['date'] for r in eligible}),tradesOrRuns=len({r['runId'] for r in eligible})) | stats(num(r.get(metric)) for r in eligible))
    return result

def write_csv(path, rows):
    rows=list(rows)
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    return len(rows)

def jsonfile(path, value):
    with path.open('x',encoding='utf-8') as f:
        json.dump(value,f,indent=2,default=str); f.write('\n')

def md(path, value):
    with path.open('x',encoding='utf-8') as f: f.write(value+'\n')

def minutes(start,end):
    return (dt.datetime.fromisoformat(end)-dt.datetime.fromisoformat(start)).total_seconds()/60 if start and end else None

def complete(r): return r['pathStatus']=='COMPLETE'

def event_summary(rs):
    valid=[r for r in rs if complete(r) and num(r.get('closeMAERuler')) is not None]
    return dict(total=len(rs),complete=sum(complete(r) for r in rs),incomplete=sum(r['pathStatus']=='INCOMPLETE' for r in rs),referenceUnavailable=sum(r['pathStatus']=='REFERENCE_UNAVAILABLE' for r in rs),denominator=len(valid),events=sum(num(r['closeMAERuler'])>=1 for r in valid),rate=sum(num(r['closeMAERuler'])>=1 for r in valid)/len(valid) if valid else None,sessions=len({r['date'] for r in valid}))

def verify_zip(run,name,digest):
    zpath=run/(name+'.zip'); assert ext.digest(zpath)==digest
    root=run/name; h=json.loads((root/'SHA256.json').read_text(encoding='utf-8'))
    with zipfile.ZipFile(zpath) as z:
        assert z.testzip() is None and set(z.namelist())==set(h)|{'SHA256.json'}
        assert z.read('SHA256.json')==(root/'SHA256.json').read_bytes()
        for f, expected in h.items():
            assert ext.digest(root/f)==expected==hashlib.sha256(z.read(f)).hexdigest(),f
    return {'zip':digest,'members':len(h)+1,'checksums':len(h)}

def payoff(r):
    debit=min(D(r['spreadWidth']),max(D(0),D(ext.direction(r['side']))*(D(r['shortStrike'])-D(r['officialSettlement']))))
    gross=(D(r['entryCredit'])-debit)*100
    assert debit==D(r['terminalIntrinsicDebit']) and gross==D(r['terminalPayoffBeforeFees'])
    return gross

def economics(rs):
    return dict(trades=len(rs),sessions=len({r['date'] for r in rs}),gross=sum(D(r['grossPnl']) for r in rs),fees=sum(D(r['fillFees']) for r in rs),feeAdjusted=sum(D(r['fillFeeAdjustedPnl']) for r in rs),terminal=sum(payoff(r) for r in rs),paired=sum(payoff(r)-D(r['grossPnl']) for r in rs))

def loo(rs, field, unit):
    vals={k:sum(D(r[field]) for r in group) for k,group in groups(rs,[unit]).items()}
    total=sum(vals.values()); remaining={k:total-v for k,v in vals.items()}
    return dict(unit=unit,metric=field,groups=len(vals),original=total,minimum=min(remaining.values()),maximum=max(remaining.values()),largestChange=max(abs(v) for v in vals.values()),influential='|'.join(k[0] for k,v in vals.items() if abs(v)==max(abs(x) for x in vals.values())),signChanges=sum((x>0)-(x<0)!=(total>0)-(total<0) for x in remaining.values()))

def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('run',type=Path); parser.add_argument('--identity',default='quantitative-mechanism-analysis-001'); parser.add_argument('--requirements',type=Path); args=parser.parse_args()
    run=args.run.resolve(); out=run/args.identity; archive=run/(args.identity+'.zip')
    if out.exists() or archive.exists(): raise FileExistsError(args.identity)
    plan_path=Path(__file__).with_name('v002-quantitative-plan.json'); plan=json.loads(plan_path.read_text(encoding='utf-8'))
    h=plan['inputHashes']; inputs={n:verify_zip(run,n,h[k]) for n,k in [('research-handoff','original'),('research-evidence-extension-001','extension')]}; original_hashes=ext.verify_original(run)
    manifest=json.loads((run/'run-manifest.json').read_text(encoding='utf-8')); assert manifest['populationSha256']==h['population']
    population=Path(manifest['bundle'])/'population-and-pm-series.json'; assert ext.digest(population)==h['population']
    census=json.loads(population.read_text(encoding='utf-8'))['dates']
    out.mkdir(); (out/'analysis-plan.json').write_bytes(plan_path.read_bytes()); md(out/'analysis-plan.md','# Frozen prospective calculation plan\n\n'+ '\n\n'.join(f'## {k}\n'+ '\n'.join(f'- {a}: {b}' for a,b in v.items()) for k,v in plan['questions'].items())+'\n\nCommon: '+json.dumps(plan['common']))
    receipt=dict(identity=args.identity,planSha256=ext.digest(out/'analysis-plan.json'),sourceSha256=ext.digest(Path(__file__)),started=dt.datetime.now(dt.timezone.utc).isoformat(),python=platform.python_version(),inputDirectory=str(run)); jsonfile(out/'execution-receipt.json',receipt)
    a=run/'research-handoff'; b=run/'research-evidence-extension-001'; read_a=lambda f:read(a/(f+'.csv')); read_b=lambda f:read(b/(f+'.csv')); counts={}
    def emit(name, rows): counts[name]=write_csv(out/(name+'.csv'),rows)
    trades=read_b('terminal-payoff-reconciliation'); geo=index(read_b('entry-geometry'),['runId']); pre=index(read_b('trade-pre-exit-diagnostics'),['runId']); recovery=index(read_b('trade-recovery-summary'),['runId']); daily=index([r for r in read_a('daily') if r['runId']],['runId']); positions=read_a('position-diagnostics'); pos=index(positions,['runId','ordinal']); decisions=read_a('decision-sides'); dindex=index(decisions,['runId','ordinal','side']); paths=read_b('decision-side-forward-paths'); pindex=index(paths,['runId','ordinal','side','horizon']); checkpaths=read_b('s1-diagnostic-extension'); index(checkpaths,['runId','ordinal','horizon']); post=read_b('trade-post-exit-paths'); index(post,['runId','horizon']); bars=read_b('trade-underlying-paths'); index(bars,['runId','slot']); candidates=read_b('entry-candidate-geometry'); index(candidates,['runId','ordinal','side','shortStrike','longStrike']);
    assert len(daily)==592 and len({r['date'] for r in daily.values()})==148 and len(trades)==161 and len(decisions)==80640 and len(pos)==1774 and len(pindex)==255744 and len(candidates)==6461 and len(checkpaths)==10644
    assert len({key(r,['runId','ordinal','side']) for r in paths})==42624
    assert all(key(r,['runId','ordinal','side']) in dindex for r in paths)
    assert all(key(r,['runId','ordinal']) in pos for r in checkpaths)
    ti=index(trades,['runId']); assert set(ti)==set(geo)==set(pre)==set(recovery) and set(ti)<=set(daily)
    for t in trades:
        g=geo[(t['runId'],)]; p=pre[(t['runId'],)]; t.update({k:g[k] for k in ('fixedRuler','sigmaRemaining','remainingSlots','deepMargin','pressureMargin','placement','creditFloor','creditCeiling')}); t.update({k:p[k] for k in ('entryToExitMinutes','fillToFinalMinutes','firstDeep','firstPressure','exitAnchor','exitSpot','preceding5SignedMove','preceding10SignedMove','preceding15SignedMove','closeMAE','closeMFE','terminalSigned')}); t.update(cushionBand=band(num(t['entryCushion'])),vixBand=vixband(num(t['entryVix'])),timeBand=timeband(t['entryDecision']),shortDistance=ext.direction(t['side'])*(num(t['entrySpot'])-num(t['shortStrike'])),pairedDifference=str(payoff(t)-D(t['grossPnl'])),fillToDecision=minutes(t['filledAt'],p['exitAnchor']),feeCreditRatio=float(D(t['fillFees'])/(100*D(t['entryCredit'])))); assert D(t['grossPnl'])-D(t['fillFees'])==D(t['fillFeeAdjustedPnl'])
    # Q1: only actual recorded assessments, joined to actual decision context.
    structs=[]
    for r in candidates:
        ctx=pindex[key(r,['runId','ordinal','side'])+('5',)]; r.update(state=ctx['state'],origin=ctx['origin'],nominal=ctx['nominal'],vixBand=vixband(num(ctx['currentVix'])),timeBand=timeband(ctx['nominal']),cushionBand=band(num(r['cushion'])),shortDistance=ext.direction(r['side'])*(num(ctx['spot'])-num(r['shortStrike'])),remainingSigma=ctx['sigmaRemaining'])
        for s in json.loads(r['structuralReferences']): structs.append(dict(date=r['date'],variant=r['variant'],runId=r['runId'],ordinal=r['ordinal'],side=r['side'],type=s['type'],availability=s['availability'],qualifies=str(s['qualifies']),selected=str(s['selected'])))
    contexts=[]; cgroups=groups(candidates,['runId','ordinal','side'])
    for k, rs in cgroups.items():
        selected=[r for r in rs if r['disposition']=='SELECTED_FOR_SIDE']; actual=[r for r in rs if truth(r['selected'])]; assert len(selected)<=1 and len(actual)<=1
        s=selected[0] if selected else None
        far=[r for r in rs if s and r['shortDistance']>s['shortDistance']]; near=[r for r in rs if s and r['shortDistance']<s['shortDistance']]; fully=lambda r:all(truth(r[f]) for f in ('creditFloorPass','creditCeilingPass','placementThresholdPass'))
        contexts.append(dict(zip(['runId','ordinal','side'],k))|dict(date=rs[0]['date'],variant=rs[0]['variant'],candidates=len(rs),sideSelected=len(selected),actualSelected=len(actual),above70=sum(num(r['cushion'])>.7 for r in rs),above70Floor=sum(num(r['cushion'])>.7 and truth(r['creditFloorPass']) for r in rs),above70FullyEligible=sum(num(r['cushion'])>.7 and fully(r) for r in rs),farther=len(far),closer=len(near),fartherFullyEligible=sum(fully(r) for r in far),selectedDistance=s['shortDistance'] if s else None,selectedCredit=s['modelCredit'] if s else None,maxFartherCredit=max((num(r['modelCredit']) for r in far),default=None)))
    geometry=[]
    for dims in [('variant','cushionBand','disposition'),('variant','side','vixBand','timeBand','state','origin'),('cushionBand','creditFloorPass')]:
        geometry+=summary(candidates,dims,['modelCredit','shortDistance','spreadWidth','cushion','remainingSigma'])
    emit('q1-candidate-geometry-summary',geometry); emit('q1-context-comparisons',contexts); emit('q1-structural-reference-summary',[dict(zip(['variant','type','availability','qualifies','selected'],k))|dict(assessments=len(rs),contexts=len({key(r,['runId','ordinal','side']) for r in rs})) for k,rs in groups(structs,['variant','type','availability','qualifies','selected']).items()]);
    # Q2: actual events, competing exits retained.
    metrics=['entryCushion','shortDistance','deepMargin','pressureMargin','entryCredit','entryVix','remainingSlots','fixedRuler','holdingMinutes','grossPnl','fillFees','fillFeeAdjustedPnl']
    emit('q2-entry-geometry-by-exit',summary(trades,['variant','outcome','terminalClass'],metrics)); emit('q2-r2-occurrence-summary',[dict(zip(['variant','cushionBand'],k))|dict(total=len(rs),r2=sum(r['originalTrigger']=='EXIT_DEEP_BREAK' for r in rs),competing=sum(r['originalTrigger']!='EXIT_DEEP_BREAK' for r in rs)) for k,rs in groups(trades,['variant','cushionBand']).items()]); emit('q2-conditional-comparisons',summary(trades,['variant','timeBand','vixBand','side','entryState','outcome'],['entryCushion','deepMargin','entryToExitMinutes'])); emit('q2-event-timing-summary',[{k:r[k] for k in ('date','variant','runId','outcome','firstDeep','firstPressure','exitAnchor','entryToExitMinutes','filledAt','lastFillOrSettlementAt','fillToDecision')} for r in trades])
    # Q3: exact fixed-entry reference scale; use recorded checks for comparisons.
    check_by_slot={ (r['runId'],ext.slot(r['nominal'])):r for r in positions}; decomposition=[]
    for r in bars:
        t=ti[(r['runId'],)]; spot=num(r['close']); n=int(r['slot']); entrySigma=num(t['sigmaRemaining']); dist=ext.direction(t['side'])*(spot-num(t['shortStrike'])) if spot is not None else None
        fixed=dist/entrySigma if dist is not None else None; dynamic=ext.cushion(spot,num(t['shortStrike']),t['side'],ext.sigma(num(t['entrySpot']),num(t['entryVix']),n)); check=check_by_slot.get((r['runId'],n)); actual=num(check['cushion']) if check else None
        decomposition.append(dict(date=r['date'],variant=r['variant'],runId=r['runId'],slot=n,phase=r['phase'],rawSigned=ext.direction(t['side'])*(spot-num(t['entrySpot'])) if spot is not None else None,strikeDistance=dist,entryDenominatorCushion=fixed,timeChangingCushion=dynamic,recordedPathCushion=num(r['cushion']),actualCheckCushion=actual,priceContribution=fixed-num(t['entryCushion']) if fixed is not None else None,timeContribution=dynamic-fixed if dynamic is not None else None,vixContribution=0 if dynamic is not None else None,checkResidual=actual-dynamic if actual is not None and dynamic is not None else None))
    emit('q3-cushion-decomposition',decomposition); emit('q3-pre-exit-path-summary',summary(trades,['variant','outcome'],['closeMAE','closeMFE','terminalSigned','preceding5SignedMove','preceding10SignedMove','preceding15SignedMove','entryToExitMinutes'])); emit('q3-terminal-group-comparisons',summary(trades,['variant','outcome','terminalClass'],['entryCushion','preceding5SignedMove','preceding15SignedMove','closeMAE','closeMFE','pairedDifference'])); emit('q3-recovery-summary',[dict(zip(['variant','outcome','terminalClass'],k))|dict(n=len(rs),complete=sum(int(recovery[(r['runId'],)]['expected'])==int(recovery[(r['runId'],)]['available']) for r in rs),**{f:sum(bool(recovery[(r['runId'],)][f]) for r in rs) for f in ('entryPrice','strikeFavorable','deepBoundary','pressureBoundary')}) for k,rs in groups(trades,['variant','outcome','terminalClass']).items()]); emit('q3-post-exit-horizons',summary([r|dict(outcome=ti[(r['runId'],)]['outcome'],terminalClass=ti[(r['runId'],)]['terminalClass']) for r in post],['variant','outcome','terminalClass','horizon'],['closeMAE','closeMFE','terminalSigned','closeMAERuler','closeMFERuler'],complete)); emit('q3-movement-reference-summary',summary([r for r in paths if r['horizon']=='5' and r['side']=='BULL_PUT'],['variant','nominal'],['terminalSigned','terminalSignedRuler'],complete))
    # Q4: complete-path denominators, exact state and session-weighted views.
    pathmetrics=['closeMAE','closeMFE','terminalSigned','closeMAERuler','closeMFERuler','terminalSignedRuler','closeMAESigma','closeMFESigma','terminalSignedSigma','closeMAEMinutes','closeMFEMinutes']
    state_groups=groups(paths,['variant','state','horizon']); state_rows=[]
    for k, rs in state_groups.items(): state_rows.append(dict(zip(['variant','state','horizon'],k))|event_summary(rs))
    emit('q4-state-forward-distributions',summary(paths,['variant','state','horizon','truncated'],pathmetrics,complete)+summary(paths,['variant','state','horizon','truncated'],['extremeMAE','extremeMFE','extremeMAERuler','extremeMFERuler','extremeMAESigma','extremeMFESigma'],lambda r:complete(r) and int(r['extremeExpected'])>0 and r['extremeExpected']==r['extremeAvailable'])); emit('q4-state-event-counts',state_rows)
    sessrows=[]
    for k,rs in groups(paths,['variant','state','horizon','date']).items(): sessrows.append(dict(zip(['variant','state','horizon','date'],k))|event_summary(rs)|{f'{m}_{n}':v for m in ('closeMAE','closeMFE') for n,v in stats(num(r[m]) for r in rs if complete(r)).items() if n in ('mean','median')})
    emit('q4-session-state-summaries',sessrows)
    # Matching diagnostic: exact time and side inside each session. Each identity has only one state per variant; no forced matches.
    emit('q4-conditional-state-comparisons',[dict(variant=k[0],horizon=k[1],strata=len(rs),mixedStrata=sum(len({x['state'] for x in g})>1 for g in rs.values()),status='NO_COMMON_SUPPORT_EXACT_SESSION_TIME_SIDE') for k, rs in ((k,groups(v,['date','nominal','side'])) for k,v in groups(paths,['variant','horizon']).items())]); emit('q4-persistence-contradiction-summary',[dict(zip(['variant','state','stateReasons','persistent','vixState','entryGate','horizon'],k))|event_summary(rs) for k,rs in groups(paths,['variant','state','stateReasons','persistent','vixState','entryGate','horizon']).items()]); emit('q4-participation-summary',[dict(zip(['variant','addOutcome','vwapStatus','horizon'],k))|event_summary(rs) for k,rs in groups(paths,['variant','addOutcome','vwapStatus','horizon']).items()]);
    # Q5: recorded check values and actual trade identity; no reassigned undefined values.
    for r in positions:
        t=ti[(r['runId'],)]; d=dindex.get((r['runId'],r['ordinal'],t['side']),{}); r.update(side=t['side'],entryState=t['entryState'],terminalClass=t['terminalClass'],actualExit=t['outcome'],age=str(5*(ext.slot(r['nominal'])-ext.slot(t['entryDecision']))),exitRelative=str(5*(ext.slot(r['nominal'])-ext.slot(t['exitDecision']))),currentVix=d.get('currentVix'),currentActivity=d.get('activity'),cushionBand=band(num(r['cushion'])))
    emit('q5-zf-distributions',summary(positions,['variant','side','entryState','actualExit','terminalClass'],['Z_F','cushion','debit','age','elapsedSlots'])); emit('q5-zf-undefined-summary',[dict(zip(['variant','status','reason'],k))|dict(checks=len(rs),trades=len({r['runId'] for r in rs}),sessions=len({r['date'] for r in rs})) for k,rs in groups(positions,['variant','status','reason']).items()]); joint=[]
    for k,rs in groups(positions,['variant']).items():
        for other in ('cushion','debit','age','elapsedSlots','currentVix','currentActivity'):
            pairs=[(num(r['Z_F']),num(r[other]),r) for r in rs if num(r['Z_F']) is not None and num(r[other]) is not None]; x=[p[0] for p in pairs]; y=[p[1] for p in pairs]; joint.append(dict(variant=k[0],variable=other,n=len(pairs),sessions=len({p[2]['date'] for p in pairs}),pearson=S.correlation(x,y) if len(x)>2 and len(set(x))>1 and len(set(y))>1 else None))
    emit('q5-zf-joint-descriptive-summary',joint); joined=[r|{k:v for k,v in pos[key(r,['runId','ordinal'])].items() if k in ('Z_F','status','reason','age','cushionBand','actualExit','terminalClass')} for r in checkpaths]; emit('q5-zf-forward-path-summary',summary(joined,['variant','status','horizon'],['Z_F','closeMAE','closeMFE','terminalSigned'],complete)); emit('q5-zf-conditional-comparisons',summary(joined,['variant','age','cushionBand','status','horizon'],['Z_F','closeMAE','closeMFE','terminalSigned'],complete)); emit('q5-zf-trajectory-summary',summary(positions,['variant','actualExit','terminalClass','age','exitRelative'],['Z_F','cushion','debit']))
    # Q6 and Q7: Decimal accounting, descriptive intrinsic arithmetic only.
    emit('q6-tail-event-ledger',[r for r in trades if r['variant']=='E0_H' and r['terminalClass']=='FULL_WIDTH_ITM']); emit('q6-terminal-payoff-reconciliation',[dict(zip(['variant','outcome','terminalClass'],k))|economics(rs) for k,rs in groups(trades,['variant','outcome','terminalClass']).items()]); emit('q6-paired-descriptive-differences',[{k:r[k] for k in ('date','variant','runId','outcome','terminalClass','grossPnl','terminalPayoffBeforeFees','pairedDifference')} for r in trades]); e0=[r for r in trades if r['variant']=='E0_H']; r2=[r for r in e0 if r['originalTrigger']=='EXIT_DEEP_BREAK']; emit('q6-leave-one-out-sensitivity',[dict(population=n)|loo(rs,f,u) for n,rs in [('E0',e0),('E0_R2',r2)] for f in ('grossPnl','fillFeeAdjustedPnl','terminalPayoffBeforeFees','pairedDifference') for u in ('runId','date')]); emit('q6-tail-contribution-summary',[dict(terminalClass=k[0])|economics(rs) for k,rs in groups(e0,['terminalClass']).items()]);
    orders=index(read_a('orders'),['runId','orderId']); fills=index(read_a('fills'),['runId','fillId']); fees=index(read_a('fee-receipts'),['runId','fillId']); assert len(orders)==349 and len(fills)==len(fees)==642 and set(fills)==set(fees) and all(key(r,['runId','orderId']) in orders for r in fills.values()); fee_by_run=C.defaultdict(lambda:D(0));
    for r in fees.values(): fee_by_run[r['runId']]+=D(r['dollars'])
    assert all(fee_by_run[r['runId']]==D(r['fillFees']) for r in trades)
    emit('q7-accounting-reconciliation',[dict(variant=k[0])|economics(rs) for k,rs in groups(trades,['variant']).items()]); emit('q7-exposure-duration-summary',summary(trades,['variant','entryState','side','outcome','terminalClass'],['entryToExitMinutes','fillToDecision','fillToFinalMinutes','holdingMinutes'])); emit('q7-economic-decomposition',[dict(zip(['variant','outcome','entryState','side'],k))|economics(rs) for k,rs in groups(trades,['variant','outcome','entryState','side']).items()]);
    for r in trades:
        duration=num(r['fillToFinalMinutes']); r['durationBand']='<=10' if duration<=10 else '11-20' if duration<=20 else '21-60' if duration<=60 else '>60'
    emit('q7-fee-duration-summary',summary(trades,['variant','outcome','durationBand'],['grossPnl','fillFees','fillFeeAdjustedPnl','feeCreditRatio','fillToFinalMinutes']))
    # ER10: pinned archive only; same-record equality is a descriptive fact.
    dates=sorted({r['date'] for r in daily.values()}); source_hashes={}; anomaly=[]; traces=[]; downstream=[]; alignment=read_b('add-slot-alignment'); addsession=read_b('add-session-availability'); anomaly_value=D('16.49')
    for date in dates:
        path=Path(manifest['archive'])/(date+'.json'); digest=ext.digest(path); assert digest==census[date]['archiveSha256']; source_hashes[date]=digest
        raw=json.loads(path.read_text(encoding='utf-8'),parse_float=D).get('market_data',{}).get('other_indexes_history') or []; numeric=[r for r in raw if isinstance(r.get('add'),(int,D)) and not isinstance(r['add'],bool)]; values=[D(r['add']) for r in numeric]; lab=groups(numeric,['time']); anomaly.append(dict(date=date,archiveRows=len(raw),numeric=len(numeric),integerType=sum(type(r['add']) is int for r in numeric),decimalType=sum(type(r['add']) is D for r in numeric),integerValued=sum(v==v.to_integral_value() for v in values),nonIntegerValued=sum(v!=v.to_integral_value() for v in values),duplicateLabels=sum(len(rs)-1 for rs in lab.values()),conflictingLabels=sum(len({D(r['add']) for r in rs})>1 for rs in lab.values()),repeatedValues=len(values)-len(set(values)),minimum=min(values,default=None),maximum=max(values,default=None),sameRecordVixMatch=sum(isinstance(r.get('vix'),(int,D)) and D(r['vix'])==D(r['add']) for r in numeric),sameRecordVixNumeric=sum(isinstance(r.get('vix'),(int,D)) for r in numeric)))
        for i,r in enumerate(raw):
            if not isinstance(r.get('add'),(int,D)) or isinstance(r['add'],bool):continue
            if date=='2026-06-22' and D(r['add'])==anomaly_value:
                for j in range(max(0,i-2),min(len(raw),i+3)):
                    item=raw[j]; traces.append(dict(date=date,fileHash=digest,locator=f'/market_data/other_indexes_history/{j}/add',label=item.get('time'),add=item.get('add'),numericType=type(item.get('add')).__name__,vix=item.get('vix'),relation='TARGET' if i==j else 'NEIGHBOR',modeledAvailableMinute=ext.minute(item['time'])+1.5))
                for row in alignment:
                    if row['date']==date and row['selectedArchiveOrdinal']==str(i):
                        for d in decisions:
                            if d['runId']==row['runId'] and (d['addSampleLabel']==r['time'] or ext.slot(d['nominal'])>=int(row['targetSlot'])):
                                downstream.append(dict(date=date,variant=d['variant'],runId=d['runId'],ordinal=d['ordinal'],side=d['side'],nominal=d['nominal'],sourceSlot=row['sourceSlot'],targetSlot=row['targetSlot'],referenceType='ALIGNED_CURRENT_LABEL' if d['addSampleLabel']==r['time'] else 'LATER_SNAPSHOT_POTENTIAL_BASELINE_ONLY',addOutcome=d['add'],state=d['state'],entryGate=d['entryGate'],decisionReason=d['reason']))
    emit('er10-anomaly-census',anomaly); emit('er10-observation-trace',traces); emit('er10-downstream-reference-trace',downstream); emit('er10-source-evidence-register',[dict(date=date,sha256=digest,locator='market_data.other_indexes_history',source='pinned archive') for date,digest in source_hashes.items()]); emit('er10-alignment-reconciliation',[dict(variant=k[0],**{f:sum(int(r[f] or 0) for r in rs) for f in ('archivedRows','numeric','nullOrAbsent','usableRecords','afterSourceCutoff','cutoffAvailableRecords','acceptedSamples','aligned_snapshots','baseline_eligible_snapshots','validAlphaSides')},determinateSessions=sum(truth(r['validAlphaSession']) for r in rs)) for k,rs in groups(addsession,['variant']).items()]);
    md(out/'er10-provenance-investigation.md','# ER-10\n\nHistoricalObservations.project reads the direct add field, separately from RadarsHistory VIX. No producer/acquisition code or native timestamp attestation is available in this repository. Numeric equality with VIX is descriptive, not mapping proof. Disposition SUSPICIOUS_VALUE_PROVENANCE_UNRESOLVED. Later snapshot trace denotes possible baseline membership only, not proven consumption. H3 moves an already own-slot-eligible H1 sample one target slot; it does not admit a source-cutoff-ineligible row. No value altered.')
    # Q8 exact private requirement wording is supplied separately, never committed.
    if args.requirements:
        requirements=json.loads(args.requirements.read_text(encoding='utf-8-sig'))
        for name, rows in requirements.items(): emit(name,rows)
        emit('q4-original-criteria-evidence',[r for r in requirements['q8-hypothesis-evidence-mapping'] if r['id'] in ('E-H2','E-H4','E-H7','E-H8','E-H9','E-H11','E-H16')])
    md(out/'q8-remaining-evidence-requirements.md','# Remaining requirements\n\nOriginal matched cushion/time, matched nulls, comparators, ablations, independent population and native provider provenance are not established by these calculations. No comparator was executed. See mappings for question-specific dependencies.')
    ledger=read_b('mechanism-evaluation-ledger'); late=[r for r in ledger if r['rule']=='SLOT76_FINAL_MARKET'];
    result=dict(rowCounts=counts,candidateDispositions=dict(C.Counter(r['disposition'] for r in candidates)),actualSelected=sum(truth(r['selected']) for r in candidates),candidateBands=[dict(band=k[0],floorPass=k[1],n=len(rs)) for k,rs in groups(candidates,['cushionBand','creditFloorPass']).items()],entryBands=dict(C.Counter(r['cushionBand'] for r in trades)),r2=dict(n=len(r2),firstDeepEqualsExit=sum(r['firstDeep']==r['exitAnchor'] for r in r2),medianMinutes=S.median(num(r['entryToExitMinutes']) for r in r2),firstCheck=sum(num(r['entryToExitMinutes'])==5 for r in r2),within10=sum(num(r['entryToExitMinutes'])<=10 for r in r2),within20=sum(num(r['entryToExitMinutes'])<=20 for r in r2),over60=sum(num(r['entryToExitMinutes'])>60 for r in r2),pre15Adverse15ByTerminal={k[0]:sum(num(r['preceding15SignedMove'])<=-15 for r in rs if num(r['preceding15SignedMove']) is not None) for k,rs in groups(r2,['terminalClass']).items()},economics=economics(r2)),e0=economics(e0),e0State30=[r for r in state_rows if r['variant']=='E0_H' and r['horizon']=='30'],zf=dict(C.Counter(r['variant']+'|'+r['status'] for r in positions)),archiveNumeric=sum(r['numeric'] for r in anomaly),archiveNonInteger=sum(r['nonIntegerValued'] for r in anomaly),archiveVixMatches=sum(r['sameRecordVixMatch'] for r in anomaly),lateFinalStatuses=dict(C.Counter(r['status'] for r in late)),pathStatuses=dict(C.Counter(r['pathStatus'] for r in paths)),maxCushionResidual=max(abs(r['checkResidual']) for r in decomposition if r['checkResidual'] is not None),orders=len(orders),fills=len(fills),fees=len(fees))
    assert ext.verify_original(run)==original_hashes and all(verify_zip(run,n,h[k])==inputs[n] for n,k in [('research-handoff','original'),('research-evidence-extension-001','extension')]); assert all(ext.digest(Path(manifest['archive'])/(date+'.json'))==digest for date,digest in source_hashes.items()); assert ext.digest(population)==h['population']
    jsonfile(out/'input-evidence-register.json',dict(packages=inputs,originalSummaryHashes=original_hashes,archiveHashes=source_hashes,population=h['population'])); jsonfile(out/'completion.json',result); print(json.dumps(result,default=str));
    # Packaging occurs after controlled tests and report reconciliation.

if __name__=='__main__': main()
