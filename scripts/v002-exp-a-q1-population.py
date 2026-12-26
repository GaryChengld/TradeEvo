"""EXP-V002-A-Q1 combined population (G8 machinery): provenance, accounting, invariance, assessability and export.

Reads recorded JSONL only; no strategy code is run. Money is exact Decimal. Outputs are create-only.

  build  <g5-dir> <g6a-dir> <g6c-dir> <g7-dir> <original-experiment> <settlement-mapping.json> <gates.json>
         <new-output-dir>
  export <new-zip> <rejected-readings.json> <file>...

`build` needs the passed, chained receipts of G5, G6a, G6c and G7, bound to the frozen parent protocol, the frozen
supplement C1, one source, one register and one authorization, and every reuse gate recorded as PASS in gates.json,
which also quotes the accepted register digest. None of this exists before the authorized historical execution, so no
actual population can be produced before it.
"""
import collections
import hashlib
import importlib.util
import json
import re
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

D = Decimal
ZERO = D(0)
EXPERIMENT = 'EXP-V002-A-Q1'
CONTRACT = {'protocolCommit': '315132933291399117f3a63cafeb405ebceacbbc',
            'protocolBlob': '255574ff4ee995d9de0e20ebbc9bb198128e4c8d',
            'supplementCommit': 'f070ff260daa17db26819f20d5598b322bd4cddc',
            'supplementBlob': '96ce42b173ab974eb7ef670c5da838a29824e781'}
STAGES = ('G5', 'G6A', 'G6C', 'G7')
BOUND = tuple(CONTRACT) + ('sourceCommit', 'comparisonRegisterSha256', 'documentSchemaSha256', 'authorizationSha256')
AFFECTED = ('2026-04-06', '2026-05-04', '2026-06-10', '2026-06-16', '2026-06-29')
ARMS = ('A1_NO_R2', 'A2_NO_HARVEST', 'A3_HOLD')
CONTROL = 'A0_CONTROL'
REUSE_GATES = ('U1', 'U2', 'U3', 'U4', 'U5', 'U6')
MULTIPLIER, FEE = 100, D('1.5')
REFERENCE_LABEL = 'CORRECTED_CONTROL_REFERENCE'
REUSED_LABEL = 'REUSED_ORIGINAL_POLICY_RECORD'
REEXECUTED_LABEL = 'CORRECTED_POLICY_REEXECUTED_RECORD'
NOT_ASSESSABLE = 'NOT_ASSESSABLE'
MEASURES = ('grossDirection', 'knownFeeAdjustedDirection', 'tailT1toT5', 'exitTransitions', 'exposure',
            'completeNetLevel', 'markByMarkComparison')

_spec = importlib.util.spec_from_file_location('exp_a', Path(__file__).with_name('v002-exp-a-evidence.py'))
exp_a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp_a)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# Population and provenance

def source(name, run_id, artifact_sha, commit, policy):
    return dict(name=name, runId=run_id, checksum=artifact_sha, sourceCommit=commit, inputPolicy=policy)


def entry_identity(row):
    position = row.get('position')
    if not position:
        return dict(traded=False)
    accounting = row.get('finalAccounting') or {}
    entry_orders = {o['order']['id'] for o in accounting.get('orders') or [] if o['order']['action'] == 'SELL_LIMIT'}
    fills = sorted(k for k, f in (accounting.get('fills') or {}).items() if f['orderId'] in entry_orders)
    return dict(traded=True, decisionTime=position.get('entryDecision'), fillIds=fills,
                shortStrike=position['pair']['shortStrike'], longStrike=position['pair']['longStrike'])


def assessability(label, row):
    """Measure by measure; an outcome that is missing, or a charge that is unknown, is never read as zero."""
    if label == NOT_ASSESSABLE:
        return {m: NOT_ASSESSABLE for m in MEASURES}
    closure = ((row or {}).get('result') or {}).get('closure')
    traded = bool(row.get('position'))
    outcome = not traded or closure is not None
    settled = traded and bool(closure and closure.get('settledExposure'))
    out = {m: 'ASSESSABLE' if outcome else NOT_ASSESSABLE for m in MEASURES}
    out['completeNetLevel'] = 'UNAVAILABLE_UNKNOWN_SETTLEMENT_CHARGES' if settled else out['completeNetLevel']
    # Journals of the reused original sessions were deleted except for the affected ones.
    out['markByMarkComparison'] = NOT_ASSESSABLE if label == REUSED_LABEL else out['markByMarkComparison']
    return out


def build(reference, originals, reexecuted, gates, affected=AFFECTED):
    """reference: {date: session row}; originals and reexecuted: {arm: ({date: row}, source)}; reference carries its
    source under the key None. Returns one record per arm and session, never fewer and never twice."""
    control_rows, control_source = reference
    for arm in list(originals) + list(reexecuted):
        if arm not in ARMS:
            raise ValueError(f'not a treatment arm: {arm}')
    for arm, (rows, src) in reexecuted.items():
        if src.get('stage') != 'G7':
            raise ValueError(f'{arm}: only G7 executions are population members; verification and repeat runs are not')
        extra = sorted(set(rows) - set(affected))
        if extra:
            raise ValueError(f'{arm}: re-executed records outside the affected sessions would double count: {extra}')
    records = []

    def add(arm, date, label, row, src, reason=None, gate_status=None, verification='NONE'):
        records.append(dict(
            experiment=EXPERIMENT, session=date, arm=arm, label=label, reason=reason,
            entryIdentity=entry_identity(row) if row else None, sourceRun=src and src['runId'],
            sourceEvidence=src and src['name'], sourceChecksum=src and src['checksum'],
            sourceCommit=src and src['sourceCommit'], inputPolicy=src and src['inputPolicy'],
            reuseEligible=label == REUSED_LABEL, reuseGates=gate_status, verificationStatus=verification,
            assessability=assessability(label, row), row=row))

    failed = [g for g in REUSE_GATES if gates.get(g) != 'PASS']
    for date in sorted(control_rows):
        add(CONTROL, date, REFERENCE_LABEL, control_rows[date], control_source, verification='G5')
    for arm in ARMS:
        for date in sorted(control_rows):
            if date in affected:
                rows, src = reexecuted.get(arm, ({}, None))
                row = rows.get(date)
                if row is None:
                    add(arm, date, NOT_ASSESSABLE, None, None, reason='NOT_EXECUTED')
                else:
                    add(arm, date, REEXECUTED_LABEL, row, src, verification='ENTRY_INVARIANCE')
            else:
                rows, src = originals.get(arm, ({}, None))
                row = rows.get(date)
                gate_status = {g: gates.get(g, 'NOT_RECORDED') for g in REUSE_GATES}
                if row is None:
                    add(arm, date, NOT_ASSESSABLE, None, None, reason='ORIGINAL_RECORD_MISSING', gate_status=gate_status)
                elif failed:
                    add(arm, date, NOT_ASSESSABLE, None, src, reason='REUSE_GATE_NOT_PASSED:' + ','.join(failed),
                        gate_status=gate_status)
                else:
                    add(arm, date, REUSED_LABEL, row, src, gate_status=gate_status, verification='REUSE_GATES')
    keys = [(r['session'], r['arm']) for r in records]
    if len(keys) != len(set(keys)) or len(records) != 4 * len(control_rows):
        raise ValueError('population cardinality or uniqueness violated')
    return records


# Accounting (U7): per leg, order, position and arm

LEG = re.compile(r'Leg\[series=Series\[id=(.+?), expiration=(.+?)\], type=(\w+), strike=([^\]]+)\]')


def key_of(contract):
    return (contract['series']['id'], contract['type'], D(str(contract['strike'])))


def key_from_text(text):
    match = LEG.fullmatch(text)
    return (match[1], match[3], D(match[4]))


def reconcile(row):
    """Failed checks of one session record, by name. Exact decimal equality; no tolerance."""
    failed = []

    def check(name, ok):
        if not ok:
            failed.append(name)

    def equal(a, b):
        return D(str(a)) == D(str(b))

    accounting = row.get('finalAccounting') or {}
    closure = (row.get('result') or {}).get('closure')
    orders = accounting.get('orders') or []
    fills = list((accounting.get('fills') or {}).values())
    receipts = collections.defaultdict(list)
    for r in accounting.get('feeReceipts') or []:
        receipts[r['fee']['fillId']].append(D(str(r['fee']['dollars'])))
    ids = [o['order']['id'] for o in orders]
    check('order identity unique', len(ids) == len(set(ids)))
    check('fill identity unique', len({f['id'] for f in fills}) == len(fills))
    check('every fill has a recorded order', all(f['orderId'] in ids for f in fills))
    check('every fee receipt has a fill', set(receipts) <= {f['id'] for f in fills})
    position = row.get('position')
    proceeds_total = ZERO
    for entry in orders:
        order, pair = entry['order'], entry['order']['pair']
        option = {'BULL_PUT': 'PUT', 'BEAR_CALL': 'CALL'}[pair['side']]
        selling = order['action'] == 'SELL_LIMIT'
        want = {(pair['series']['id'], option, D(str(pair['shortStrike']))): -1 if selling else 1,
                (pair['series']['id'], option, D(str(pair['longStrike']))): 1 if selling else -1}
        legs = {key_of(x['leg']): x['quantity'] for x in order['legs']}
        check('order legs match its spread', legs == {k: s * order['quantity'] for k, s in want.items()})
        own = [f for f in fills if f['orderId'] == order['id']]
        by_leg = collections.Counter()
        for f in own:
            k = key_of(f['contract'])
            check('fill contract is a leg of its order', k in legs)
            check('fill direction equals leg direction', k in legs and f['quantity'] * legs[k] > 0)
            by_leg[k] += abs(f['quantity'])
        recorded = {key_from_text(k): v for k, v in (entry.get('filled') or {}).items()}
        check('filled quantity per leg equals its fills', recorded == dict(by_leg))
        check('an order fills completely or not at all',
              not by_leg or by_leg == collections.Counter({k: abs(q) for k, q in legs.items()}))
        cash = -sum((D(f['quantity']) * D(str(f['price'])) for f in own), ZERO)
        check('order proceeds equal the signed fill cash', equal(cash, entry.get('proceeds') or 0))
        check('order costs equal its fee receipts',
              equal(sum((sum(receipts[f['id']], ZERO) for f in own), ZERO), entry.get('costs') or 0))
        proceeds_total += D(str(entry.get('proceeds') or 0))
    for f in fills:
        check('one known fee per fill at the declared rate', receipts[f['id']] == [FEE * abs(f['quantity'])])
    check('signed proceeds equal the order proceeds', equal(proceeds_total, accounting.get('signedProceeds') or 0))
    net = collections.Counter()
    for f in fills:
        net[key_of(f['contract'])] += f['quantity']
    net = {k: v for k, v in net.items() if v}
    check('a position exists exactly when an order filled', bool(position) == bool(fills))
    if not fills:
        check('no closure or exposure without fills', not closure and not accounting.get('exposure'))
        return failed
    check('a filled position reached closure', bool(closure))
    if not closure:
        return failed
    settled = {key_from_text(k): v for k, v in (closure.get('settledExposure') or {}).items()}
    check('residual exposure is zero', net == settled)
    spots = {s['series']['id']: D(str(s['spot'])) for s in closure.get('settlementsApplied') or []}
    value = ZERO
    for (series, option, strike), quantity in settled.items():
        check('settled contract has an applied settlement', series in spots)
        if series in spots:
            move = strike - spots[series] if option == 'PUT' else spots[series] - strike
            value += quantity * max(move, ZERO)
    cash = -sum((D(f['quantity']) * D(str(f['price'])) for f in fills), ZERO)
    fees = sum((sum(receipts[f['id']], ZERO) for f in fills), ZERO)
    gross = (cash + value) * MULTIPLIER
    check('gross equals fill cash plus settlement value', equal(gross, closure['gross']))
    if closure.get('net') is not None:
        check('net equals gross less known fees', equal(gross - fees, closure['net']))
    return failed


def accounting(records):
    """Per-arm totals and every failed per-record check. Settlement charges stay UNKNOWN, never zero."""
    arms, failures = {}, []
    for record in records:
        arm = arms.setdefault(record['arm'], dict(records=0, traded=0, noTrade=0, notAssessable=0, settled=0,
                                                  gross=ZERO, knownFees=ZERO, orders=0, fillLegs=0))
        arm['records'] += 1
        row = record['row']
        if row is None:
            arm['notAssessable'] += 1
            continue
        failures += [dict(arm=record['arm'], session=record['session'], check=name) for name in reconcile(row)]
        final = row.get('finalAccounting') or {}
        arm['orders'] += len(final.get('orders') or [])
        arm['fillLegs'] += len(final.get('fills') or {})
        arm['knownFees'] += sum((D(str(r['fee']['dollars'])) for r in final.get('feeReceipts') or []), ZERO)
        if not row.get('position'):
            arm['noTrade'] += 1
            continue
        arm['traded'] += 1
        closure = row['result'].get('closure')
        if closure:
            arm['gross'] += D(str(closure['gross']))
            arm['settled'] += bool(closure.get('settledExposure'))
    for arm in arms.values():
        arm['knownFeeAdjusted'] = arm['gross'] - arm['knownFees']
        arm['settlementCharges'] = 'UNKNOWN' if arm['settled'] else 'NOT_APPLICABLE'
        arm['completeNet'] = 'UNAVAILABLE' if arm['settled'] or arm['notAssessable'] else arm['knownFeeAdjusted']
    return dict(status='PASS' if not failures else 'FAIL', arms=arms, failures=failures)


def paired(records):
    """Treatment minus the corrected control, by session and in total; missing outcomes are reported, not zeroed."""
    def gross(record):
        row = record['row']
        if row is None:
            return None
        if not row.get('position'):
            return ZERO
        closure = row['result'].get('closure')
        return None if closure is None else D(str(closure['gross']))

    by_key = {(r['session'], r['arm']): r for r in records}
    out = {}
    for arm in ARMS:
        differences, missing = {}, []
        for (session, name), record in by_key.items():
            if name != arm:
                continue
            a, b = gross(by_key[session, CONTROL]), gross(record)
            if a is None or b is None:
                missing.append(session)
            else:
                differences[session] = b - a
        out[arm] = dict(total=sum(differences.values(), ZERO), bySession=differences, missing=sorted(missing))
    return out


# Evidence export

EXPORTABLE = {'sessions.jsonl', 'decisions.jsonl', 'population.jsonl', 'accounting.json', 'paired.json',
              'invariance.json', 'receipt.json', 'units.jsonl', 'comparisons.jsonl', 'stage-manifest.json',
              'lc-matrix.json', 'lc-sessions.jsonl', 'provenance.json'}
# A numeric VIX reading, classified by meaning: a VIX-named value that is not a time, count, status, window or
# identity, a volatility value, a selected reading, or any object holding a value and its observation time.
READING_PATH = re.compile(r"(?i)vix(?!.*(available|observed|threshold|count|status|window|selection|quality|policy|"
                          r"row|observation|reference_?time|validator|source|id$))|"
                          r"volatility(\[\])?\.(current|reference)(\.value)?$|(selected|newest|visible(\[\])?)\.value$|"
                          r"rawValue|comparedWith|deltaV$")


def number(node):
    if node is None or isinstance(node, bool):
        return None
    try:
        return D(str(node))
    except ArithmeticError:
        return None


def readings(node, path=''):
    if isinstance(node, dict):
        if 'value' in node and 'observed' in node and number(node['value']) is not None:
            yield path + ' (reading object)', number(node['value'])
        for key, value in node.items():
            yield from readings(value, f'{path}.{key}')
    elif isinstance(node, list):
        for value in node:
            yield from readings(value, path + '[]')
    elif READING_PATH.search(path) and number(node) is not None:
        yield path, number(node)
    elif isinstance(node, str) and node[:1] in '[{':
        try:
            yield from readings(json.loads(node, parse_float=D), path)
        except ValueError:
            pass


def session_of(node, current):
    if isinstance(node, dict):
        date = node.get('date') or node.get('session')
        if isinstance(date, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
            return date
    return current


def leaks(name, text, rejected):
    """Rejected readings of a session found at a reading path of that session. Classified by meaning, not by name."""
    found = []
    lines = text.splitlines() if name.endswith('.jsonl') else [text]
    for line in filter(str.strip, lines):
        node = json.loads(line, parse_float=D)
        date = session_of(node, None)
        values = {D(str(v)) for d, vs in rejected.items() if date is None or d == date for v in vs}
        found += [path for path, value in readings(node) if value in values]
    return found


def export(target, rejected, files):
    """A create-only package of structured evidence only: no journal, raw archive or rejected reading."""
    for path in map(Path, files):
        if path.name not in EXPORTABLE:
            raise ValueError(f'{path.name} is not an exportable evidence file')
        found = leaks(path.name, path.read_text(encoding='utf-8'), rejected)
        if found:
            raise ValueError(f'{path.name} holds a rejected reading at {sorted(set(found))[:3]}')
    index = {}
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED) as package:
        for number, path in enumerate(map(Path, files)):
            member = f'{number:02d}-{path.parent.name}/{path.name}'
            package.write(path, member)
            index[member] = sha256(path)
        package.writestr('SHA256.json', json.dumps(index, indent=1))
    return index


# Command line

def read_rows(path):
    return {r['date']: r for r in exp_a.rows(path) if r.get('variant') == 'E0_H'}


def require_receipt(stage_dir, stage):
    """A receipt counts only with the frozen identities and a directory holding exactly the files it lists."""
    stage_dir = Path(stage_dir)
    receipt_path = stage_dir / 'receipt.json'
    if not receipt_path.is_file():
        raise ValueError(f'{stage} has not passed: no receipt')
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    if (receipt.get('status'), receipt.get('stage'), receipt.get('experiment')) != ('PASS', stage, EXPERIMENT):
        raise ValueError(f'{stage} has not passed')
    for field, value in CONTRACT.items():
        if receipt.get(field) != value:
            raise ValueError(f'{stage} has not passed: {field} is missing or differs')
    for field in BOUND:
        if not receipt.get(field):
            raise ValueError(f'{stage} has not passed: {field} is missing')
    present = {p.relative_to(stage_dir).as_posix() for p in stage_dir.rglob('*') if p.is_file()} - {'receipt.json'}
    if present != set(receipt['files']):
        raise ValueError(f'{stage} output changed after its receipt: files differ '
                         f'{sorted(present ^ set(receipt["files"]))[:5]}')
    for name, digest in receipt['files'].items():
        if sha256(stage_dir / name) != digest:
            raise ValueError(f'{stage} output changed after its receipt: {name}')
    for required in ('stage-manifest.json', 'units.jsonl', 'comparisons.jsonl'):
        if required not in receipt['files']:
            raise ValueError(f'{stage} evidence is incomplete: {required}')
    rows = [json.loads(line) for line in (stage_dir / 'comparisons.jsonl').read_text(encoding='utf-8').splitlines()]
    units = [row.get('unit') for row in rows]
    if sorted(units) != sorted(receipt.get('units', [])) or any(
            row.get('status') != 'PASS' or row.get('differences') != []
            or any(row.get(field) != receipt[field] for field in BOUND) for row in rows):
        raise ValueError(f'{stage} has not passed: its comparison rows do not support the receipt')
    require_integrity_statement(stage, receipt)
    if stage == 'G7':
        require_explanatory(stage_dir, receipt, rows)
    return receipt


def require_integrity_statement(stage, receipt):
    """The pins never establish that an artifact is what its run wrote, and every stage record says so."""
    statement = receipt.get('artifactIntegrity') or {}
    current = (statement.get('CURRENT_ARTIFACT_IDENTITY'), statement.get('POST_PIN_MODIFICATION_DETECTION'))
    if (statement.get('ORIGINAL_RUN_ARTIFACT_INTEGRITY') != 'NOT_ESTABLISHED'
            or current not in (('VERIFIED', 'ENABLED'), ('NOT_VERIFIED', 'NOT_ENFORCED'))):
        raise ValueError(f'{stage} has not passed: its artifact integrity is not stated')


def require_explanatory(stage_dir, receipt, rows):
    """Each affected unit's comparison B file is listed, complete and as its row summarises it; no other exists."""
    names = []
    for row in rows:
        summary = row.get('explanatory') or {}
        name = summary.get('file')
        if (summary.get('comparison') != 'B' or summary.get('judged') is not False
                or name not in receipt['files'] or not name.startswith('explanatory/')):
            raise ValueError('G7 evidence is incomplete: explanatory evidence of ' + str(row.get('unit')))
        names.append(name)
        by_path = collections.Counter()
        for line in (stage_dir / name).read_text(encoding='utf-8').splitlines():
            difference = json.loads(line)
            if set(difference) != {'location', 'path', 'expected', 'actual', 'rule'}:
                raise ValueError(f'G7 evidence is malformed: {name}')
            by_path[difference['path']] += 1
        if sum(by_path.values()) != summary.get('differences') or dict(by_path) != summary.get('byPath'):
            raise ValueError(f'G7 evidence is incomplete or substituted: {name}')
    if sorted(names) != sorted(f for f in receipt['files'] if f.startswith('explanatory/')):
        raise ValueError('G7 evidence holds explanatory files of no approved unit')


def require_chain(directories, accepted_register):
    """G5, G6a, G6c and G7 share one binding, the accepted register, and each follows the one before it."""
    receipts, link = {}, None
    for stage, directory in zip(STAGES, directories):
        receipt = require_receipt(directory, stage)
        if receipt.get('priorReceiptSha256') != link:
            raise ValueError(f'{stage} has not passed: it does not follow the given earlier stage')
        link = sha256(Path(directory) / 'receipt.json')
        receipts[stage] = receipt
    for field in BOUND:
        if len({r[field] for r in receipts.values()}) != 1:
            raise ValueError(f'the stages disagree on {field}')
    if receipts['G5']['comparisonRegisterSha256'] != accepted_register:
        raise ValueError('the stages did not use the accepted comparison register')
    return receipts


def command_build(g5, g6a, g6c, g7, original, mapping, gates_file, out):
    gates = json.loads(Path(gates_file).read_text(encoding='utf-8'))
    directories = (g5, g6a, g6c, g7)
    receipts = require_chain(directories, gates.get('comparisonRegisterSha256'))
    g7_receipt = receipts['G7']
    original = Path(original)
    # The corrected control of the unreplayed sessions is the accepted reference record (protocol section 2).
    reference_dir = Path(gates['referenceRun'])
    control = read_rows(reference_dir / 'sessions.jsonl')
    control_source = source('corrected-reference/sessions.jsonl', 'v002-r5-vix-q1-exploratory-001',
                            sha256(reference_dir / 'sessions.jsonl'), '65296e20c07904f2c25bff600dd4f6dbe1fb84ce', 'VIX-Q1')
    originals, reexecuted = {}, {}
    for arm in ARMS:
        path = original / 'treatments' / arm / 'sessions.jsonl'
        originals[arm] = (read_rows(path), source(f'exp-v002-a-001/{arm}', 'exp-v002-a-001', sha256(path),
                                                  'c409e8a30bff57ce95137f6af53722394e29f946', 'LEDGER_ONLY'))
        path = Path(g7) / arm / 'sessions.jsonl'
        reexecuted[arm] = (read_rows(path), dict(source(f'G7/{arm}', 'EXP-V002-A-Q1/G7', sha256(path),
                                                        g7_receipt['sourceCommit'], 'VIX-Q1'), stage='G7'))
    records = build((control, control_source), originals, reexecuted, gates)
    if len(records) != 592:
        raise ValueError(f'expected 592 records, built {len(records)}')
    out = Path(out)
    out.mkdir(parents=True)
    spots = exp_a.settlements(mapping)
    control_run = exp_a.Run(reference_dir)
    invariance = {}
    for arm in ARMS:
        treated = exp_a.Run.__new__(exp_a.Run)
        treated.excluded = control_run.excluded
        treated.sessions = {r['session']: r['row'] for r in records if r['arm'] == arm and r['row']}
        missing = sorted(set(control_run.sessions) - set(treated.sessions))
        if missing:
            invariance[arm] = dict(status=NOT_ASSESSABLE, missing=missing)
            continue
        # Each session's decisions come from the same source as its record.
        original_run, rerun = exp_a.Run(original / 'treatments' / arm), exp_a.Run(Path(g7) / arm)
        treated.decisions = {d: (rerun if d in AFFECTED else original_run).decisions.get(d, [])
                             for d in treated.sessions}
        treated.trades = {d: exp_a.trade(row) for d, row in sorted(treated.sessions.items())}
        invariance[arm] = exp_a.invariance(control_run, treated, arm, spots)
    results = dict(accounting=accounting(records), paired=paired(records), invariance=invariance)
    provenance = dict({field: g7_receipt[field] for field in BOUND}, experiment=EXPERIMENT,
                      receipts={stage: sha256(Path(d) / 'receipt.json') for stage, d in zip(STAGES, directories)},
                      artifactIntegrity={stage: receipts[stage]['artifactIntegrity'] for stage in STAGES},
                      populationRecords=len(records))
    with open(out / 'provenance.json', 'x', encoding='utf-8') as f:
        json.dump(provenance, f, indent=1)
    with open(out / 'population.jsonl', 'x', encoding='utf-8') as f:
        for record in records:
            f.write(json.dumps(record, default=str) + '\n')
    for name, value in results.items():
        with open(out / f'{name}.json', 'x', encoding='utf-8') as f:
            json.dump(value, f, indent=1, default=str)
    bad = results['accounting']['status'] != 'PASS' or any(v['status'] != 'PASS' for v in invariance.values())
    return 1 if bad else 0


def main(argv):
    if len(argv) >= 4 and argv[0] == 'export':
        export(argv[1], json.loads(Path(argv[2]).read_text(encoding='utf-8'), parse_float=D), argv[3:])
        return 0
    if len(argv) == 9 and argv[0] == 'build':
        return command_build(*argv[1:])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
