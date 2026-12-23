"""Compare the VIX-Q1 corrected V002 run with the original V002 run, record by record. No strategy code is run.

  v002-vix-q1-comparison.py <original-run> <corrected-run> <a0-control-run> <new-output-dir>

The original run is compared through its retained sessions.jsonl and decisions.jsonl. MODEL evidence uses the
preparation records the EXP-V002-A control kept for all sessions, and its journals for the affected sessions
(same inputs, ledger-only preparation). Numbers compare by exact value. Outputs are create-only.
"""
import argparse
import csv
import importlib.util
import itertools
import json
import math
import mmap
from decimal import Decimal
from pathlib import Path


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


exp = _load('v002_exp_a', 'v002-exp-a-evidence.py')
hist = _load('v002_hist', 'v002-historical-evidence.py')
D = Decimal
VARIANTS = hist.VARIANTS
AFFECTED = ('2026-04-06', '2026-05-04', '2026-06-10', '2026-06-16', '2026-06-29')
SESSION_EXCLUDED = {
    '.runId': 'run UUID',
    '.result.binding.runId': 'run UUID',
    '.result.sessionRun.id': 'random session-run UUID',
    '.result.binding.identity.implementation': 'execution source commit, recorded in each run manifest',
}
DECISION_EXCLUDED = {'.runId': 'run UUID'}
NOT_ASSESSABLE = {
    'journal-level records': 'the original run journals are not retained',
    'MODEL mark values, unaffected sessions': 'no ledger-only journals are retained for these sessions',
}
# Listing strikes are a java.util.Set (Set.copyOf), whose iteration order differs on every JVM launch.
UNORDERED_FIELDS = {'strikes': 'listing strikes are a set; compared sorted by value, every member still exact'}
FLAGS = ('DIRECT_VIX_INPUT_CHANGE', 'DOWNSTREAM_MODEL_INPUT_CHANGE', 'LISTING_UNIVERSE_CHANGE',
         'STRATEGY_STATE_CHANGE', 'ENTRY_CHANGE', 'CONTRACT_SELECTION_CHANGE', 'EXIT_CHANGE', 'ACCOUNTING_CHANGE')


def parse(text):
    return json.loads(text, parse_float=D)


def write_json(path, value):
    with open(path, 'x', encoding='utf-8') as out:
        json.dump(value, out, indent=2, default=str)


def write_csv(path, rows):
    fields = list(dict.fromkeys(field for row in rows for field in row))
    with open(path, 'x', newline='', encoding='utf-8') as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def sessions(root):
    """(date, variant) -> row; calendar rows without a variant use ''. Duplicates are an error."""
    out = {}
    for row in exp.rows(Path(root) / 'sessions.jsonl'):
        key = (row['date'], row.get('variant', ''))
        if key in out:
            raise ValueError(f'Duplicate session record {key}')
        out[key] = row
    return out


def decision_groups(root):
    with open(Path(root) / 'decisions.jsonl', encoding='utf-8') as source:
        rows = (parse(line) for line in source if line.strip())
        for key, group in itertools.groupby(rows, key=lambda r: (r['date'], r['variant'])):
            yield key, list(group)


def canonical(value, key=None):
    """The same record with every unordered list field sorted."""
    if isinstance(value, dict):
        return {k: canonical(v, k) for k, v in value.items()}
    if isinstance(value, list):
        items = [canonical(v) for v in value]
        numbers = all(isinstance(x, (int, D)) and not isinstance(x, bool) for x in items)
        return sorted(items) if key in UNORDERED_FIELDS and numbers else items
    return value


def order_sensitive_differs(da, db):
    """Whether the decisions differ when set-valued lists are compared as written."""
    strip = lambda ds: [exp.without(d, DECISION_EXCLUDED) for d in ds]
    return next(exp.differences(strip(da), strip(db)), None) is not None


def session_differences(a, b):
    return list(exp.differences(canonical(exp.without(a, SESSION_EXCLUDED)),
                                canonical(exp.without(b, SESSION_EXCLUDED)), 'session'))


def decision_differences(a, b):
    a, b = canonical(a), canonical(b)
    found = list(exp.differences(len(a), len(b), 'decisions.count'))
    for x, y in zip(a, b):
        found += exp.differences(exp.without(x, DECISION_EXCLUDED), exp.without(y, DECISION_EXCLUDED),
                                 f"decision.{x.get('nominal')}")
    return found


def entry_decision(row, decisions):
    at = (row.get('position') or {}).get('entryDecision')
    return next((d for d in decisions if d.get('nominal') == at and (d.get('entry') or {}).get('selected')), None)


def exit_decision(decisions):
    return next((d for d in decisions if (d.get('exit') or {}).get('reason')), None)


def trade_of(row, decisions):
    if not (row.get('result') or {}).get('closure'):
        return None
    return hist.summarize_trade(row, entry_decision(row, decisions), exit_decision(decisions))


def change_flags(a, b, da, db):
    """Observable differences between two records of one session-variant; no causal statement."""
    a, b, da, db = canonical(a), canonical(b), canonical(da), canonical(db)
    pair = lambda row: (row.get('position') or {}).get('pair')
    closure = lambda row: (row.get('result') or {}).get('closure') or {}
    state = lambda ds: [(d.get('nominal'), d.get('lifecycleState'), d.get('sides')) for d in ds]
    exits = lambda ds: [(d.get('nominal'), (d.get('exit') or {}).get('reason')) for d in ds if d.get('exit')]
    money = lambda row, ds: {k: (trade_of(row, ds) or {}).get(k) for k in ('grossPnl', 'fillFees', 'fillFeeAdjustedPnl')}
    differs = lambda x, y: next(exp.differences(x, y), None) is not None
    out = []
    if differs(state(da), state(db)):
        out.append('STRATEGY_STATE_CHANGE')
    if differs(exp.entry_view(a), exp.entry_view(b)):
        out.append('ENTRY_CHANGE')
    if differs(pair(a), pair(b)):
        out.append('CONTRACT_SELECTION_CHANGE')
    if differs([closure(a).get(k) for k in ('reason', 'originalTrigger', 'terminalAt')] + exits(da),
               [closure(b).get(k) for k in ('reason', 'originalTrigger', 'terminalAt')] + exits(db)):
        out.append('EXIT_CHANGE')
    if differs(money(a, da), money(b, db)):
        out.append('ACCOUNTING_CHANGE')
    return out


def lifecycle_rows(source, key, decisions):
    for d in decisions:
        entry, exit_check = d.get('entry') or {}, d.get('exit') or {}
        for side, v in sorted((d.get('sides') or {'': {}}).items()):
            vol = v.get('volatility') or {}
            gate = next((s for s in entry.get('sides', []) if s.get('side') == side), {})
            current, reference = vol.get('current') or {}, vol.get('reference') or {}
            yield dict(source=source, date=key[0], variant=key[1], nominal=d.get('nominal'), side=side,
                       currentVix=(d.get('currentVix') or {}).get('value'),
                       currentVixObserved=(d.get('currentVix') or {}).get('observed'), sideVix=current.get('value'),
                       referenceVix=reference.get('value'), deltaV=vol.get('deltaV'), deltaS=vol.get('deltaS'),
                       ruler=d.get('ruler'), activity=d.get('activity'), barStatus=d.get('barStatus'),
                       lifecycleState=d.get('lifecycleState'), sideState=v.get('state'), price=v.get('price'),
                       reason=d.get('reason'), entryGate=gate.get('reason'), entryStep=gate.get('step'),
                       candidates='|'.join(str(c.get('disposition')) for c in gate.get('candidateAssessments', [])),
                       selected=json.dumps(entry.get('selected'), default=str) if entry.get('selected') else None,
                       exitReason=exit_check.get('reason'), cushion=exit_check.get('cushion'),
                       debit=exit_check.get('debit'), hold=exit_check.get('hold'))


def accounting_rows(source, key, row):
    accounting = row.get('finalAccounting') or {}
    for o in accounting.get('orders') or []:
        order = o['order']
        yield 'orders', dict(source=source, date=key[0], variant=key[1], orderId=order.get('id'),
                             action=order.get('action'), submitted=order.get('submitted'), nominal=order.get('nominal'),
                             minimumCredit=order.get('minimumCredit'), filled=o.get('filled'),
                             proceeds=o.get('proceeds'), costs=o.get('costs'), finalAt=o.get('finalAt'))
    for f in (accounting.get('fills') or {}).values():
        leg = f['contract']
        yield 'fills', dict(source=source, date=key[0], variant=key[1], orderId=f['orderId'], optionType=leg['type'],
                            strike=leg['strike'], quantity=f['quantity'], price=f['price'], occurred=f['occurred'])


def reconciliation(found):
    """Engineering reconciliation of one run's session records."""
    units = {k: r for k, r in found.items() if k[1]}
    problems = []
    for key, row in units.items():
        accounting = row.get('finalAccounting') or {}
        orders = {o['order']['id']: o for o in accounting.get('orders') or []}
        if row['result']['status'] != 'COMPLETED':
            problems.append([*key, 'not completed'])
        if any(f['orderId'] not in orders for f in (accounting.get('fills') or {}).values()):
            problems.append([*key, 'fill without order'])
        # An order records its filled quantity per leg; the fills must add up to it.
        if any(sum((o.get('filled') or {}).values()) !=
               sum(abs(f['quantity']) for f in (accounting.get('fills') or {}).values() if f['orderId'] == i)
               for i, o in orders.items()):
            problems.append([*key, 'order fill quantity differs from fills'])
        if not row['result'].get('closure') and row.get('position'):
            problems.append([*key, 'position without closure'])
    dates = {k[0] for k in units}
    expected = {(d, v) for d in dates for v in VARIANTS}
    return dict(sessionDates=len(found) and len({k[0] for k in found}), populationSessions=len(dates),
                variants=sorted({k[1] for k in units}), sessionVariantRecords=len(units),
                missingUnits=sorted(map(list, expected - set(units))),
                calendarRecords={s: sum(r.get('disposition') == s for k, r in found.items() if not k[1])
                                 for s in ('CALENDAR_CLOSED', 'MISSING_SOURCE_UNATTEMPTED')},
                accountingStatus={v: exp.counts(r['result']['accountingStatus'] for k, r in units.items() if k[1] == v)
                                  for v in VARIANTS},
                problems=problems)


def preparation(run, run_id):
    return parse((Path(run) / 'runs' / run_id / 'artifacts' / 'v001-preparation.json').read_text(encoding='utf-8'))


def control_runs(control):
    """date -> run id of the control's E-0/H session."""
    return {k[0]: r['runId'] for k, r in sessions(control).items() if k[1] == 'E0_H'}


def provider_inputs(run, run_id):
    """Listings (strike sets) and MODEL snapshots (leg values) a session was given, from its journal."""
    path = Path(run) / 'runs' / run_id / 'artifacts' / 'v002-journal.json'
    marker = b'"inputType" : "com.tradeevo.strategies.spxv002.ControlledRun$Input"'
    listings, marks, decoder = {}, {}, json.JSONDecoder(parse_float=D)
    with open(path, 'rb') as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as data:
        found = data.find(marker)
        while found >= 0:
            start = data.find(b'"input" : ', found) + len(b'"input" : ')
            following = data.find(b'"inputType" : ', start)
            text = data[start:following if following >= 0 else len(data)].decode('utf-8')
            value = decoder.raw_decode(text)[0].get('projected') or {}
            if 'strikes' in value:
                listings[(value['available'], value['type'])] = sorted(D(str(s)) for s in value['strikes'])
            elif 'legValues' in value:
                marks[value['observed']] = {
                    (leg['type'], D(str(leg['strike']))): mark['points']
                    for leg, mark in ((parse(k), v) for k, v in value['legValues'].items())}
            found = data.find(marker, start)
    return listings, marks


def listing_rows(date, original, corrected):
    for key in sorted(set(original) | set(corrected)):
        a, b = set(original.get(key, [])), set(corrected.get(key, []))
        if a != b:
            yield dict(date=date, available=key[0], optionType=key[1], originalStrikes=len(a), correctedStrikes=len(b),
                       removed='|'.join(str(s) for s in sorted(a - b)), added='|'.join(str(s) for s in sorted(b - a)))


def mark_rows(date, original, corrected):
    for observed in sorted(set(original) | set(corrected)):
        a, b = original.get(observed), corrected.get(observed)
        if a is None or b is None:
            yield dict(date=date, observed=observed, snapshot='ONLY_ORIGINAL' if b is None else 'ONLY_CORRECTED',
                       legs=len(a if b is None else b))
            continue
        changed = [k for k in set(a) & set(b) if a[k] != b[k]]
        if changed or set(a) != set(b):
            yield dict(date=date, observed=observed, snapshot='CHANGED', legs=len(set(a) | set(b)),
                       changedValues=len(changed), legsOnlyOriginal=len(set(a) - set(b)),
                       legsOnlyCorrected=len(set(b) - set(a)),
                       largestAbsoluteChange=max((abs(a[k] - b[k]) for k in changed), default=D(0)))


def flatten(value, prefix=''):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from flatten(item, f'{prefix}.{key}' if prefix else key)
    else:
        yield prefix, value


def aggregate_rows(original, corrected, what):
    rows = []
    for variant in VARIANTS:
        a, b = dict(flatten(original[variant])), dict(flatten(corrected[variant]))
        for metric in dict.fromkeys([*a, *b]):
            x, y = a.get(metric), b.get(metric)
            rows.append(dict(source=what, variant=variant, metric=metric, original=x, corrected=y,
                             changed=next(exp.differences(x, y), None) is not None))
    return rows


class VariantRun:
    """The shape the established tail-loss definition reads, for one variant."""

    def __init__(self, found, variant):
        self.sessions = {k[0]: r for k, r in found.items() if k[1] == variant}
        self.trades = {d: exp.trade(r) for d, r in sorted(self.sessions.items())}


def tails(found):
    out = {}
    for variant in VARIANTS:
        run = VariantRun(found, variant)
        exp.WORST_COUNT = max(1, math.ceil(sum(1 for t in run.trades.values() if t) * 0.05))
        out[variant] = exp.tails(run)
    return out


def statistics_of(run):
    return parse((Path(run) / 'research-handoff' / 'statistics.json').read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser()
    for name in ('original', 'corrected', 'control', 'out'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if not (args.corrected / 'completion.json').is_file():
        raise ValueError('The corrected run has no completion record')
    args.out.mkdir()

    original, corrected = sessions(args.original), sessions(args.corrected)
    if set(original) != set(corrected):
        raise ValueError('Session-variant keys differ between the runs')
    calendar_differences = [k for k in original if not k[1] and session_differences(original[k], corrected[k])]
    records, lifecycle, ledger, trades, differences = [], [], {'orders': [], 'fills': []}, [], []
    compared_decisions = 0
    for left, right in itertools.zip_longest(decision_groups(args.original), decision_groups(args.corrected)):
        if left is None or right is None or left[0] != right[0]:
            raise ValueError(f'Decision streams diverge at {left and left[0]} / {right and right[0]}')
        key, da, db = left[0], left[1], right[1]
        a, b = original[key], corrected[key]
        compared_decisions += len(da)
        as_written = order_sensitive_differs(da, db)
        found = session_differences(a, b) + decision_differences(da, db)
        group = 'A' if key[0] in AFFECTED else 'U'
        records.append(dict(date=key[0], variant=key[1], group=group, match=not found, differences=len(found),
                            orderSensitiveMatch=not as_written,
                            flags=change_flags(a, b, da, db) if found else []))
        differences += [dict(date=key[0], variant=key[1], group=group, field=p, original=str(x)[:300],
                             corrected=str(y)[:300]) for p, x, y in found[:200]]
        if group == 'A':
            for source, row, ds in (('ORIGINAL', a, da), ('CORRECTED', b, db)):
                lifecycle += lifecycle_rows(source, key, ds)
                for kind, item in accounting_rows(source, key, row):
                    ledger[kind].append(item)
                trade = trade_of(row, ds)
                trades.append(dict(dict(source=source, date=key[0], variant=key[1],
                                        status=row['result']['accountingStatus'],
                                        lastDecisionReason=ds[-1].get('reason') if ds else None), **(trade or {})))
    if len(records) != sum(1 for k in original if k[1]):
        raise ValueError('Some session-variant records have no decisions')

    # MODEL preparation evidence, all sessions, against the control's ledger-only preparation.
    control, preparation_rows, model_rows = control_runs(args.control), [], []
    for key, row in sorted((k, r) for k, r in corrected.items() if k[1]):
        date = key[0]
        before, after = preparation(args.control, control[date]), preparation(args.corrected, row['runId'])
        same = {f: next(exp.differences(before.get(f), after.get(f)), None) is None
                for f in ('pricingEvidence', 'coverageIssues')}
        preparation_rows.append(dict(date=date, variant=key[1], group='A' if date in AFFECTED else 'U', **same))
        if date in AFFECTED and key[1] == 'E0_H':
            x = {p['snapshot']: p for p in before['pricingEvidence']}
            y = {p['snapshot']: p for p in after['pricingEvidence']}
            model_rows += [dict(date=date, snapshot=s, originalVixObserved=x.get(s, {}).get('vixObserved'),
                                correctedVixObserved=y.get(s, {}).get('vixObserved'))
                           for s in sorted(set(x) | set(y)) if x.get(s) != y.get(s)]

    # Listings and marks of the affected sessions, from the retained control journals.
    listings, marks = [], []
    for date in AFFECTED:
        al, am = provider_inputs(args.control, control[date])
        bl, bm = provider_inputs(args.corrected, corrected[(date, 'E0_H')]['runId'])
        listings += listing_rows(date, al, bl)
        marks += mark_rows(date, am, bm)

    qualification = parse((args.corrected / 'vix-q1-qualification.json').read_text(encoding='utf-8'))
    vix_rows = [dict(date=date, **row) for date in AFFECTED for row in qualification[date]['rows']]
    vix_windows = [dict(date=date, decision=label, **{k: json.dumps(v, default=str) if isinstance(v, (dict, list)) else v
                                                      for k, v in window.items()})
                   for date in AFFECTED for label, window in qualification[date]['windows'].items()]
    direct = {d for d, s in qualification.items() if any(r['status'] in ('OUT_OF_RANGE', 'JUMP') for r in s['rows'])}
    model_changed = {r['date'] for r in preparation_rows if not r['pricingEvidence']} | {r['date'] for r in marks}
    listing_changed = {r['date'] for r in listings}
    for record in records:
        for flag, dates in (('DIRECT_VIX_INPUT_CHANGE', direct), ('DOWNSTREAM_MODEL_INPUT_CHANGE', model_changed),
                            ('LISTING_UNIVERSE_CHANGE', listing_changed)):
            if record['date'] in dates:
                record['flags'].append(flag)

    unaffected = [r for r in records if r['group'] == 'U']
    affected = [r for r in records if r['group'] == 'A']
    prep_u = [r for r in preparation_rows if r['group'] == 'U']
    write_json(args.out / 'equivalence.json', dict(
        comparisonConvention='Exact equality of values; no tolerance',
        excludedSessionFields=SESSION_EXCLUDED, excludedDecisionFields=DECISION_EXCLUDED,
        unorderedFields=UNORDERED_FIELDS,
        unaffectedDecisionMatchesComparedAsWritten=sum(r['orderSensitiveMatch'] for r in unaffected),
        notAssessable=NOT_ASSESSABLE, decisionRecordsCompared=compared_decisions,
        unaffectedSessions=len({r['date'] for r in unaffected}), unaffectedRecords=len(unaffected),
        unaffectedMatches=sum(r['match'] for r in unaffected),
        unaffectedDifferences=sum(not r['match'] for r in unaffected),
        unaffectedPreparationRecords=len(prep_u),
        unaffectedPricingEvidenceMatches=sum(r['pricingEvidence'] for r in prep_u),
        unaffectedCoverageIssueMatches=sum(r['coverageIssues'] for r in prep_u),
        unaffectedVixRejections=sorted(direct - set(AFFECTED)),
        calendarRecordDifferences=list(map(list, calendar_differences)),
        affectedSessions=len({r['date'] for r in affected}), affectedRecords=len(affected),
        affectedRecordsWithDifferences=sum(not r['match'] for r in affected)))
    write_json(args.out / 'reconciliation.json', dict(original=reconciliation(original),
                                                       corrected=reconciliation(corrected)))
    write_csv(args.out / 'session-comparison.csv',
              [dict(r, flags='|'.join(r['flags'])) for r in records])
    for name, rows in (('differences', differences), ('affected-lifecycle', lifecycle), ('affected-trades', trades),
                       ('affected-orders', ledger['orders']), ('affected-fills', ledger['fills']),
                       ('affected-model-snapshots', model_rows), ('affected-model-marks', marks),
                       ('affected-listings', listings), ('affected-vix-observations', vix_rows),
                       ('affected-vix-selection', vix_windows), ('preparation-comparison', preparation_rows)):
        write_csv(args.out / f'{name}.csv', rows or [dict(note='no rows')])
    write_csv(args.out / 'metrics-comparison.csv',
              aggregate_rows(statistics_of(args.original), statistics_of(args.corrected), 'statistics')
              + aggregate_rows(tails(original), tails(corrected), 'tail-loss'))
    print((args.out / 'equivalence.json').read_text(encoding='utf-8'))


if __name__ == '__main__':
    main()
