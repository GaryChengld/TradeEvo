"""EXP-V002-A-Q1 combined population (G8 machinery): provenance, accounting, invariance, assessability and export.

Reads recorded JSONL only; no strategy code is run. Money is exact Decimal. Outputs are create-only.

  build  <g5-dir> <g6a-dir> <g6c-dir> <g7-dir> <original-experiment> <settlement-mapping.json> <reference-run>
         <g8-gate-dir> <coordinator-acceptance.json> <acceptance-sha256> <new-output-dir>
  export <new-zip> <rejected-readings.json> <file>...

`build` needs the passed, chained receipts of G5, G6a, G6c and G7, bound to the frozen parent protocol, the frozen
supplement C1, supplements C2 and C3, one source, one register and one authorization, the Coordinator's G7 acceptance record,
and the gate receipt the launcher's G8-GATE wrote over exactly these directories and that record. The builder takes
U1 to U6 from that receipt alone and computes U7 and U8. Receipts are not signed: the gate receipt is trusted as the
stage receipts are, as files of the operator's evidence folder. None of this
exists before the authorized historical execution, so no actual population can be produced before it.

The acceptance record is written by or for the Coordinator, never by this code, and <acceptance-sha256> is the digest
the Coordinator states in their decision. That is the whole trust boundary: nothing here authenticates a person.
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
            'supplementBlob': '96ce42b173ab974eb7ef670c5da838a29824e781',
            'evidenceSupplementCommit': '2f70379e7be67795fbb7e46210f97acc6b7d9057',
            'evidenceSupplementBlob': '9487d94209316e287bb509e22e2827e23c51b74e',
            'clockSupplementCommit': '8e53dd21da7bfd46e79d37f477bed24f02d1e388',
            'clockSupplementBlob': '68899a9512e303beb5ff021af9b7f3d6244de809'}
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
# Supplement C2: arm A1's reused records stand by value, and two items stay unassessable.
RETAINED_ARM = 'A1_NO_R2'
RETAINED_LABEL = 'RETAINED_BY_VALUE_RECORD'
QUALIFIED = 'PASS_WITHIN_RETAINED_RECORD_SCOPE'
LIMITATIONS = {'A1_PREPARATION': NOT_ASSESSABLE, 'A1_ORIGINAL_JOURNAL': NOT_ASSESSABLE}
A1_LIMITS = [RETAINED_LABEL, 'A1_PREPARATION_NOT_ASSESSABLE', 'A1_ORIGINAL_JOURNAL_NOT_ASSESSABLE']
ACCEPTANCE_TYPE = 'EXP_V002_A_Q1_G7_COORDINATOR_ACCEPTANCE'
GATE_TYPE = 'EXP_V002_A_Q1_G8_GATE_RECEIPT'
ACCEPTING = {'A': 'ACCEPTED_BY_COORDINATOR', 'C': 'RESOLVED_BY_COORDINATOR'}
REFERENCE_RUN_ID = 'v002-r5-vix-q1-exploratory-001'
REFERENCE_COMMIT = '65296e20c07904f2c25bff600dd4f6dbe1fb84ce'
ORIGINAL_COMMIT = 'c409e8a30bff57ce95137f6af53722394e29f946'
# Supplement C3 sections 6 and 7.
U4_STAGE1 = 'U4_CONDITIONALLY_ACCEPTED_FOR_HISTORICAL_VERIFICATION'
U4_STAGE2 = 'U4_HISTORICAL_CONDITIONS_ESTABLISHED'
FULL_STRATEGY, REPLAY_ORIGINAL, REPLAY_CORRECTED = 'FULL_STRATEGY', 'REPLAY_ORIGINAL', 'REPLAY_CORRECTED'
ORIGINAL_EXPERIMENT = 'EXP-V002-A'
CLOCK_FIELDS = ('PRODUCING_RUN', 'PRODUCING_SOURCE', 'PRODUCING_EXPERIMENT', 'ENTRY_CLOCK', 'ENTRY_CLOCK_BASIS',
                'INPUT_POLICY', 'C3_IDENTITY')
# The retained source files, as the launcher binds them.
SOURCE_SHA256 = {
    'reference/sessions.jsonl': '46250890c010bad62ac4ab7f8d99ef5cbaac3c996fbfafc94ed629b309a266fb',
    'reference/decisions.jsonl': 'ce155184b3be67dfee8cef00e1d2b78a667f1d7449fd2ae8e2455a1e3120b94e',
    'treatments/A1_NO_R2/sessions.jsonl': '6312c2e178a0cc8d2a5e33435dbe1eca0dc756f313eee2d2beaec364fbd82f07',
    'treatments/A1_NO_R2/decisions.jsonl': '27c7d300e68ea0043493d25f9404db0bb2b0268c01e906f11a62630597044ab7',
    'treatments/A2_NO_HARVEST/sessions.jsonl': '49e36f916575336d797a439599d969184ca6b2b46060c30dd7da3627b2d0ca24',
    'treatments/A2_NO_HARVEST/decisions.jsonl': '359f9a8c380a97007a94a7d04cc272a52d39576f1527f9340860558a62f27fcd',
    'treatments/A3_HOLD/sessions.jsonl': '81c2da120622488e404c258ff0baceaa35e3f5b41065328ba1352df89e13db02',
    'treatments/A3_HOLD/decisions.jsonl': 'b3e5b065642c705fa4ce603e2897b535f8be152df940e1120781b71a5232c731'}
# Parent protocol: cardinality (section 12) and the corrected control totals (section 2.1), at their quoted precision.
SHAPE = dict(sessions=148, noTrade=5, controlTotals=dict(
    entries=143, closedByFill=142, settled=1, gross='570.769509261155961', knownFees='855',
    knownFeeAdjusted='-284.230490738844039', T3maxDrawdown='1227.895142809082970',
    T1worstTrade='-138.08721915014303', T2sumWorst5pct='-985.97479192941818',
    noTradeDates=['2026-04-02', '2026-04-07', '2026-04-14', '2026-05-05', '2026-05-18'],
    reasons={'EXIT_HARVEST': 62, 'EXIT_DEEP_BREAK': 65, 'EXIT_DETERIORATION': 15, 'EXIT_TIME_SETTLED': 1}))

_spec = importlib.util.spec_from_file_location('exp_a', Path(__file__).with_name('v002-exp-a-evidence.py'))
exp_a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exp_a)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# Population and provenance

def source(name, run_id, artifact_sha, commit, policy):
    return dict(name=name, runId=run_id, checksum=artifact_sha, sourceCommit=commit, inputPolicy=policy)


def source_files(reference_dir, original):
    for name in SOURCE_SHA256:
        root, rest = name.split('/', 1)
        yield name, Path(reference_dir) / rest if root == 'reference' else Path(original) / name


def require_sources(reference_dir, original, pins):
    found = {}
    for name, path in source_files(reference_dir, original):
        if not path.is_file() or sha256(path) != pins.get(name):
            raise ValueError(f'checksum of {name} differs from the retained record')
        found[name] = pins[name]
    return found


def require_provenance(g7_dir, control_rows, a1_rows, checksums, affected=AFFECTED):
    """The retained labels G7 wrote under its receipt: exactly one, correct, for every reused A1 session."""
    path = Path(g7_dir) / 'a1-population-provenance.jsonl'
    entries = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    expected = {d: dict(
        labels=[REUSED_LABEL, RETAINED_LABEL], arm=RETAINED_ARM, session=d,
        originalRunId=a1_rows.get(d, {}).get('runId'), sourceFile=f'treatments/{RETAINED_ARM}/sessions.jsonl',
        sourceSha256=checksums[f'treatments/{RETAINED_ARM}/sessions.jsonl'],
        decisionsFile=f'treatments/{RETAINED_ARM}/decisions.jsonl',
        decisionsSha256=checksums[f'treatments/{RETAINED_ARM}/decisions.jsonl'], inputPolicy='LEDGER_ONLY',
        ORIGINAL_PER_RUN_FILE='UNAVAILABLE', evidenceSupplementCommit=CONTRACT['evidenceSupplementCommit'],
        evidenceSupplementBlob=CONTRACT['evidenceSupplementBlob'])
        for d in control_rows if d not in affected}
    given = {e.get('session'): e for e in entries}
    if len(entries) != len(given) or given != expected:
        raise ValueError('G7 retained provenance is wrong or incomplete')
    return given


def exposure(run, date):
    """Protocol section 8.1: minutes held, open after 15:45 and at the close, width held to the close."""
    trade = run.trades[date]
    if trade is None:
        return dict(minutesHeld=ZERO, openAfter1545=False, openAtClose=False, widthAtRiskAtCloseUSD=ZERO)
    if not trade['assessable']:
        return None
    if not run.decisions.get(date):
        raise ValueError(f'no decision records of the held session {date}')
    minutes, end, close = exp_a.times(run, date)
    width = abs(D(str(trade['shortStrike'])) - D(str(trade['longStrike']))) * MULTIPLIER
    return dict(minutesHeld=minutes, openAfter1545=end > close - 14 * 60, openAtClose=bool(trade['settled']),
                widthAtRiskAtCloseUSD=width if trade['settled'] else ZERO)


def as_run(records, decision_runs):
    """One arm's population as a run of the original experiment's measure functions; None if a record is missing."""
    if any(r['row'] is None for r in records):
        return None
    run = exp_a.Run.__new__(exp_a.Run)
    run.excluded = {}
    run.sessions = {r['session']: r['row'] for r in records}
    # Each session's decisions come from the same source as its record.
    run.decisions = {d: decision_runs(d).decisions.get(d, []) for d in run.sessions}
    run.trades = {d: exp_a.trade(row) for d, row in sorted(run.sessions.items())}
    return run


def arm_assessability(arm, run, summary):
    """Measure by measure for one arm, with the reason of everything that is not assessable."""
    trades = [t for t in run.trades.values() if t] if run else []
    full = run is not None and all(t['assessable'] for t in trades)
    settled = any(t['settled'] for t in trades)
    missing = [] if full else ['OUTCOME_UNASSESSABLE']

    def entry(status, *reasons):
        return dict(status=status, reasons=list(reasons), limitations=A1_LIMITS if arm == RETAINED_ARM else [])

    whole = entry('ASSESSABLE') if full else entry(NOT_ASSESSABLE, *missing)
    out = dict(exposure=whole, independentValidation=entry('NOT_ESTABLISHED', 'SAME_POPULATION'))
    for name in ('T1', 'T2', 'T3', 'T4', 'T5'):
        out[name] = entry('ASSESSABLE') if full else entry('PARTIALLY_ASSESSABLE', *missing)
    if not full or settled:
        out['completeNetLevel'] = entry('UNAVAILABLE', *(['UNKNOWN_SETTLEMENT_CHARGES'] if settled else missing))
    else:
        out['completeNetLevel'] = entry('ASSESSABLE')
    if arm == CONTROL:
        return out
    for name in ('grossDirection', 'knownFeeAdjustedDirection', 'exitTransitions', 'suppressedCheckPaths'):
        out[name] = dict(whole)
    if summary and summary['COMPLETE_NET_ECONOMIC_DIRECTION'] != NOT_ASSESSABLE:
        out['completeNetDirection'] = entry('ASSESSABLE')
    else:
        out['completeNetDirection'] = entry(NOT_ASSESSABLE, *(missing or
                                            ['UNKNOWN_SETTLEMENT_CHARGES_AND_DIFFERENT_SETTLED_SETS']))
    out['markByMarkComparison'] = entry(NOT_ASSESSABLE, 'DELETED_ORIGINAL_JOURNALS_OF_REUSED_SESSIONS')
    if arm == RETAINED_ARM:
        out['a1Preparation'] = entry(NOT_ASSESSABLE, 'ORIGINAL_FILES_UNAVAILABLE')
        out['a1OriginalJournal'] = entry(NOT_ASSESSABLE, 'ORIGINAL_FILES_UNAVAILABLE')
    return out


def control_reconciliation(run, expected):
    """The corrected control against the totals the protocol fixes, at their precision and without tolerance."""
    if not expected:
        return dict(status='NOT_APPLICABLE')
    measured, tail = exp_a.measures(run), exp_a.tails(run)
    actual = {**measured, **tail}
    failed = []
    for name, value in expected.items():
        if name == 'noTradeDates':
            ok = sorted(d for d, t in run.trades.items() if t is None) == value
        elif name == 'reasons':
            ok = dict(collections.Counter(t['reason'] for t in run.trades.values() if t)) == value
        elif isinstance(value, str):
            ok = actual[name].quantize(D(value)) == D(value)
        else:
            ok = actual[name] == value
        if not ok:
            failed.append(name)
    return dict(status='FAIL' if failed else 'PASS', failed=failed)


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


# Clock provenance (supplement C3 section 7)

def producing_manifest(path, required):
    """The producing execution's manifest, stating each required value. Anything else leaves the clock UNRESOLVED."""
    path = Path(path)
    if not path.is_file():
        raise ValueError(f'STOP: clock UNRESOLVED: no producing manifest {path.name} in {path.parent.name}')
    body = json.loads(path.read_text(encoding='utf-8'))
    for field, value in required.items():
        if body.get(field) != value:
            raise ValueError(f'STOP: clock UNRESOLVED: {field} of {path.parent.name}/{path.name} is missing or differs')
    return body


def clock_entry(run, source_commit, experiment, clock, path, launch, unavailable):
    return dict(run=run, source=source_commit, experiment=experiment, clock=clock, basis=dict(
        producingSource=source_commit, experimentIdentity=experiment, manifestFile=Path(path).name,
        manifestSha256=sha256(path), launchBehaviour=launch, unavailable=unavailable))


def clock_sources(reference_dir, original, g7, g7_receipt):
    """The three producing executions. The clock is never taken from the arm or the population category."""
    out = {}
    path = Path(reference_dir) / 'run-manifest.json'
    body = producing_manifest(path, dict(runId=REFERENCE_RUN_ID, sourceCommit=REFERENCE_COMMIT, mode='RUN'))
    if ('E0_H' not in (body.get('variants') or []) or not body.get('authorization')
            or not body.get('configuration')):
        raise ValueError('STOP: clock UNRESOLVED: the reference manifest does not establish a full strategy run')
    out[REFERENCE_LABEL] = clock_entry(
        REFERENCE_RUN_ID, REFERENCE_COMMIT, body['authorization'], FULL_STRATEGY, path,
        'the verified source evaluates variant E0_H with the full strategy; it replays no fixed entry',
        ['the manifest records no entry-clock flag'])

    path = Path(original) / 'treatments' / 'run-manifest.json'
    body = producing_manifest(path, dict(experiment=ORIGINAL_EXPERIMENT, sourceCommit=ORIGINAL_COMMIT,
                                         mode='TREATMENTS'))
    engine = body.get('engine') or {}
    if (not set(ARMS) <= set(body.get('arms') or []) or not body.get('configuration')
            or engine.get('dirty') is not False or not ORIGINAL_COMMIT.startswith(engine.get('commit') or '-')):
        raise ValueError('STOP: clock UNRESOLVED: the original manifest does not establish the treatment replay')
    out[REUSED_LABEL] = clock_entry(
        'exp-v002-a-001', ORIGINAL_COMMIT, ORIGINAL_EXPERIMENT, REPLAY_ORIGINAL, path,
        'a treatment replay of this source has no entry-clock option, so it used the original replay clock',
        ['the original artifacts record no entry-clock flag', 'no run identifier in the manifest'])

    path = Path(g7) / 'stage-manifest.json'
    producing_manifest(path, dict(stage='G7', entryClock=REPLAY_CORRECTED,
                                  sourceCommit=g7_receipt['sourceCommit'], inputQualityPolicy='VIX-Q1'))
    out[REEXECUTED_LABEL] = clock_entry(
        'EXP-V002-A-Q1/G7', g7_receipt['sourceCommit'], EXPERIMENT, REPLAY_CORRECTED, path,
        'the launcher of this source replays every unit with the entry clock and records it in the stage manifest',
        [])
    return out


def clock_fields(record, sources):
    """The seven fields of one record, taken from the execution that produced it."""
    found = sources.get(record['label'])
    if found is None or not record['row'] or record['sourceCommit'] != found['source'] or not record['inputPolicy']:
        raise ValueError(f'STOP: clock UNRESOLVED: {record["arm"]} {record["session"]} ({record["reason"]})')
    run_id = record['row'].get('runId')
    if not run_id:
        raise ValueError(f'STOP: clock UNRESOLVED: no run identifier for {record["arm"]} {record["session"]}')
    return dict(PRODUCING_RUN=f'{found["run"]}/{run_id}', PRODUCING_SOURCE=found['source'],
                PRODUCING_EXPERIMENT=found['experiment'], ENTRY_CLOCK=found['clock'],
                ENTRY_CLOCK_BASIS=found['basis'], INPUT_POLICY=record['inputPolicy'],
                C3_IDENTITY=dict(commit=CONTRACT['clockSupplementCommit'], blob=CONTRACT['clockSupplementBlob']))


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
              'lc-matrix.json', 'lc-sessions.jsonl', 'provenance.json', 'measures.json', 'pairs.jsonl',
              'assessability.json', 'gate-table.json', 'population-manifest.json'}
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
    out = {}
    for r in exp_a.rows(path):
        if r.get('variant') == 'E0_H':
            if r['date'] in out:
                raise ValueError(f"two records of one session in {path}: {r['date']}")
            out[r['date']] = r
    return out


def require_receipt(stage_dir, stage):
    """A receipt counts only with the frozen identities and a directory holding exactly the files it lists."""
    stage_dir = Path(stage_dir)
    receipt_path = stage_dir / 'receipt.json'
    if not receipt_path.is_file():
        raise ValueError(f'{stage} has not passed: no receipt')
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))

    def retained(unit):
        parts = str(unit).split('/')
        return len(parts) == 3 and parts[1] == RETAINED_ARM and stage in ('G6A', 'G7')

    def supports(body, qualified):
        return (body.get('status') == (QUALIFIED if qualified else 'PASS')
                and (not qualified or all(body.get(k) == v for k, v in LIMITATIONS.items())))

    if ((receipt.get('stage'), receipt.get('experiment')) != (stage, EXPERIMENT)
            or not supports(receipt, any(map(retained, receipt.get('units', []))))):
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
            not supports(row, retained(row.get('unit'))) or row.get('differences') != []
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


def require_chain(directories):
    """G5, G6a, G6c and G7 share one binding and each follows the one before it."""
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
    return receipts


def require_acceptance(g7_dir, receipt, path, stated):
    """G8 starts only over the Coordinator's own record of this evidence, identified by the digest they state."""
    path, g7_dir = Path(path), Path(g7_dir)
    if not path.is_file():
        raise ValueError('G8 is closed: no Coordinator acceptance record')
    if sha256(path) != stated:
        raise ValueError('G8 is closed: this is not the record whose digest was stated by the Coordinator')
    body = json.loads(path.read_text(encoding='utf-8'))
    items_file = g7_dir / 'a1-dispositions.jsonl'
    expected = dict({f: receipt[f] for f in BOUND}, experiment=EXPERIMENT, recordType=ACCEPTANCE_TYPE,
                    issuedBy='COORDINATOR', g7ReceiptSha256=sha256(g7_dir / 'receipt.json'),
                    dispositionItemsSha256=sha256(items_file))
    for field, value in expected.items():
        if body.get(field) != value:
            raise ValueError(f'G8 is closed: {field} of the acceptance record is missing or differs')
    for field in ('coordinatorDecisionReference', 'coordinatorReadinessConfirmation'):
        if not str(body.get(field) or '').strip():
            raise ValueError(f'G8 is closed: no {field}')
    unknown = set(body) - set(expected) - {'coordinatorDecisionReference', 'coordinatorReadinessConfirmation',
                                           'dispositions'}
    if unknown:
        raise ValueError(f'G8 is closed: unknown field {sorted(unknown)}')
    items = [json.loads(line) for line in items_file.read_text(encoding='utf-8').splitlines()]
    rows = [json.loads(line) for line in (g7_dir / 'comparisons.jsonl').read_text(encoding='utf-8').splitlines()]
    observed = {f"{r['unit']}|{p}" for r in rows if r['unit'].split('/')[1:2] == [RETAINED_ARM]
                for p in (r.get('explanatory') or {}).get('byPath', {})}
    if observed != {i['id'] for i in items if i['kind'] == 'RETAINED_DIFFERENCE'}:
        raise ValueError('G8 is closed: the disposition list is not that of the explanatory evidence')
    given = {}
    for entry in body.get('dispositions') or []:
        if given.setdefault(entry.get('id'), entry) is not entry:
            raise ValueError('G8 is closed: two dispositions of one item')
    for item in items:
        entry = given.pop(item['id'], None)
        if item['kind'] == 'AUTHORIZED_UNAVAILABILITY':
            # Case B alone stops nothing and needs no disposition; it can never become anything else.
            if entry and (entry.get('case'), entry.get('status')) != ('B', NOT_ASSESSABLE):
                raise ValueError(f"G8 is closed: an authorized limitation stays case B: {item['id']}")
            continue
        if entry is None:
            raise ValueError(f"G8 is closed: unresolved difference {item['id']}")
        if (entry.get('case') not in ACCEPTING or entry.get('status') != ACCEPTING[entry['case']]
                or not str(entry.get('basis') or '').strip()):
            raise ValueError(f"G8 is closed: not an accepted disposition of {item['id']}")
    if given:
        raise ValueError(f'G8 is closed: a disposition of no recorded item: {sorted(map(str, given))}')
    return stated


def require_gate_receipt(gate_dir, directories, receipts, acceptance_sha256, checksums):
    """The launcher's G8-GATE passed over exactly this evidence; nothing it decided is decided again here."""
    path = Path(gate_dir) / 'g8-gate-receipt.json'
    if not path.is_file():
        raise ValueError('G8 is closed: no gate receipt')
    body = json.loads(path.read_text(encoding='utf-8'))
    g7 = receipts['G7']
    expected = dict({f: g7[f] for f in BOUND}, experiment=EXPERIMENT, recordType=GATE_TYPE, status='PASS',
                    stageReceipts={s: sha256(Path(d) / 'receipt.json') for s, d in zip(STAGES, directories)},
                    acceptanceSha256=acceptance_sha256,
                    dispositionItemsSha256=sha256(Path(directories[-1]) / 'a1-dispositions.jsonl'),
                    sources=checksums)
    for field, value in expected.items():
        if body.get(field) != value:
            raise ValueError(f'G8 is closed: {field} of the gate receipt is missing or differs')
    if not body.get('preflightSha256'):
        raise ValueError('G8 is closed: the gate receipt names no preflightSha256')
    gates = body.get('gates') or {}
    if set(gates) != set(REUSE_GATES):
        raise ValueError('G8 is closed: the gate receipt does not state exactly the reuse gates')
    for name in REUSE_GATES:
        if gates[name].get('status') != 'PASS' or not gates[name].get('basis'):
            raise ValueError(f'G8 is closed: {name} has not passed with its evidence')
    u4 = body.get('u4') or {}
    if (u4.get('stage1'), u4.get('stage2')) != (U4_STAGE1, U4_STAGE2) or not u4.get('stage2RecordSha256'):
        raise ValueError('G8 is closed: U4 is not established by both stages')
    return {name: gates[name]['status'] for name in REUSE_GATES}, sha256(path)


def command_build(g5, g6a, g6c, g7, original, mapping, reference, gate_dir, acceptance, acceptance_sha256, out,
                  shape=SHAPE, pins=SOURCE_SHA256):
    directories = (g5, g6a, g6c, g7)
    receipts = require_chain(directories)
    g7_receipt = receipts['G7']
    original = Path(original)
    require_acceptance(g7, g7_receipt, acceptance, acceptance_sha256)
    # The corrected control of the unreplayed sessions is the accepted reference record (protocol section 2).
    reference_dir = Path(reference)
    checksums = require_sources(reference_dir, original, pins)
    gates, gate_sha256 = require_gate_receipt(gate_dir, directories, receipts, acceptance_sha256, checksums)
    affected = tuple(shape.get('affected', AFFECTED))
    control = read_rows(reference_dir / 'sessions.jsonl')
    if len(control) != shape['sessions'] or not set(affected) <= set(control):
        raise ValueError(f'session coverage: the control holds {len(control)} sessions')
    control_source = source('corrected-reference/sessions.jsonl', REFERENCE_RUN_ID,
                            checksums['reference/sessions.jsonl'], REFERENCE_COMMIT, 'VIX-Q1')
    originals, reexecuted = {}, {}
    for arm in ARMS:
        path = original / 'treatments' / arm / 'sessions.jsonl'
        originals[arm] = (read_rows(path), source(f'exp-v002-a-001/{arm}', 'exp-v002-a-001',
                                                  checksums[f'treatments/{arm}/sessions.jsonl'], ORIGINAL_COMMIT,
                                                  'LEDGER_ONLY'))
        if set(originals[arm][0]) - set(control):
            raise ValueError(f'session coverage: {arm} holds sessions the control does not')
        path = Path(g7) / arm / 'sessions.jsonl'
        reexecuted[arm] = (read_rows(path), dict(source(f'G7/{arm}', 'EXP-V002-A-Q1/G7', sha256(path),
                                                        g7_receipt['sourceCommit'], 'VIX-Q1'), stage='G7'))
    retained = require_provenance(g7, control, originals[RETAINED_ARM][0], checksums, affected)
    records = build((control, control_source), originals, reexecuted, gates, affected)
    # C3 section 7, before anything is written: a record without an established clock stops the build.
    clocks = clock_sources(reference_dir, original, g7, g7_receipt)
    for record in records:
        record.update(clock_fields(record, clocks))

    # Each record: its run, its labels, and the checks that cover it. Evidence runs are pointers, never members.
    pointers, evidence_runs = collections.defaultdict(list), set()
    for stage, directory in zip(STAGES, directories):
        digest = sha256(Path(directory) / 'receipt.json')
        for line in (Path(directory) / 'comparisons.jsonl').read_text(encoding='utf-8').splitlines():
            compared = json.loads(line)
            _, arm, date = compared['unit'].split('/')
            pointers[arm, date].append(dict(stage=stage, unit=compared['unit'], status=compared['status'],
                                            receiptSha256=digest))
        if stage != 'G7':
            units = (Path(directory) / 'units.jsonl').read_text(encoding='utf-8').splitlines()
            evidence_runs |= {json.loads(x).get('runId') for x in units if x.strip()}
    for record in records:
        arm, date = record['arm'], record['session']
        own = retained.get(date) if arm == RETAINED_ARM and record['label'] == REUSED_LABEL else None
        record['runId'] = (record['row'] or {}).get('runId')
        record['provenanceLabels'] = [record['label']] + ([RETAINED_LABEL] if own else [])
        record['retainedProvenance'] = own
        record['verificationPointers'] = pointers.get((arm, date), [])
        record['assessabilityReasons'] = {
            m: record['reason'] or ('DELETED_ORIGINAL_JOURNAL' if m == 'markByMarkComparison'
                                    else 'UNKNOWN_SETTLEMENT_CHARGES' if m == 'completeNetLevel'
                                    else 'OUTCOME_UNASSESSABLE')
            for m, status in record['assessability'].items() if status != 'ASSESSABLE'}
        if own:
            for item in ('a1Preparation', 'a1OriginalJournal'):
                record['assessability'][item] = NOT_ASSESSABLE
                record['assessabilityReasons'][item] = 'ORIGINAL_FILES_UNAVAILABLE'
    run_ids = [r['runId'] for r in records if r['runId']]
    if len(run_ids) != len(set(run_ids)) or set(run_ids) & evidence_runs:
        raise ValueError('one run would be counted twice, or a verification run would be counted')

    # Measures, pairing and invariance over the population, each arm against the corrected control.
    spots = exp_a.settlements(mapping)
    control_run = exp_a.Run(reference_dir)
    runs = {CONTROL: control_run}
    for arm in ARMS:
        original_run, rerun = exp_a.Run(original / 'treatments' / arm), exp_a.Run(Path(g7) / arm)
        runs[arm] = as_run([r for r in records if r['arm'] == arm],
                           lambda d, a=original_run, b=rerun: b if d in affected else a)
    for record in records:
        run = runs[record['arm']]
        record['exposure'] = exposure(run, record['session']) if run and record['row'] else None

    invariance, measures, comparisons, assessable, pairs = {}, {}, {}, {}, []
    exposure_check = {}
    for arm in (CONTROL, *ARMS):
        run, summary = runs[arm], None
        if run is None:
            measures[arm] = dict(status=NOT_ASSESSABLE, reason='MISSING_RECORDS')
            invariance[arm] = dict(status=NOT_ASSESSABLE, reason='MISSING_RECORDS')
        else:
            totals = exp_a.measures(run)
            held = [r['exposure'] for r in records if r['arm'] == arm and r['exposure']]
            summed = dict(holdingMinutesTotal=sum((e['minutesHeld'] for e in held), ZERO),
                          openAfter1545=sum(e['openAfter1545'] for e in held),
                          openAtClose=sum(e['openAtClose'] for e in held),
                          widthAtRiskAtCloseUSD=sum((e['widthAtRiskAtCloseUSD'] for e in held), ZERO))
            exposure_check[arm] = all(summed[k] == totals[k] for k in
                                      ('openAfter1545', 'openAtClose', 'widthAtRiskAtCloseUSD'))
            measures[arm] = dict(totals=totals, tail=exp_a.tails(run), exposure=summed)
            if arm != CONTROL:
                invariance[arm] = exp_a.invariance(control_run, run, arm, spots)
                matched, missing, summary, loo = exp_a.paired(control_run, run, arm)
                comparisons[arm] = dict(controlArm=CONTROL, summary=summary, loo=loo, missing=missing)
                pairs += [dict(p, arm=arm, controlArm=CONTROL) for p in matched]
        assessable[arm] = arm_assessability(arm, run, summary)

    money = accounting(records)
    money['exposureReconciliation'] = dict(
        status='PASS' if len(exposure_check) == 4 and all(exposure_check.values()) else 'FAIL', arms=exposure_check)
    money['controlReconciliation'] = control_reconciliation(control_run, shape['controlTotals'])
    labels = dict(collections.Counter(r['label'] for r in records))
    complete = labels == {REFERENCE_LABEL: shape['sessions'],
                          REUSED_LABEL: len(ARMS) * (shape['sessions'] - len(affected)),
                          REEXECUTED_LABEL: len(ARMS) * len(affected)}
    gate_table = {}
    for arm in ARMS:
        mine = [r for r in records if r['arm'] == arm]
        u7 = (not [f for f in money['failures'] if f['arm'] == arm] and invariance[arm]['status'] == 'PASS'
              and exposure_check.get(arm, False))
        u8 = all(r['sourceRun'] and r['sourceChecksum'] and r['inputPolicy'] and r['label'] != NOT_ASSESSABLE
                 for r in mine)
        gate_table[arm] = dict({g: gates.get(g, 'NOT_RECORDED') for g in REUSE_GATES},
                               U7='PASS' if u7 else 'FAIL', U8='PASS' if u8 else 'FAIL')
    passed = (complete and money['status'] == 'PASS' and money['exposureReconciliation']['status'] == 'PASS'
              and money['controlReconciliation']['status'] != 'FAIL'
              and all(v == 'PASS' for table in gate_table.values() for v in table.values()))

    out = Path(out)
    out.mkdir(parents=True)
    written = {'accounting.json': money, 'invariance.json': {a: invariance[a] for a in ARMS},
               'paired.json': paired(records), 'measures.json': dict(arms=measures, comparisons=comparisons),
               'assessability.json': dict(arms=assessable), 'gate-table.json': gate_table}
    for name, value in written.items():
        with open(out / name, 'x', encoding='utf-8') as f:
            json.dump(value, f, indent=1, default=str)
    for name, lines in (('population.jsonl', records), ('pairs.jsonl', pairs)):
        with open(out / name, 'x', encoding='utf-8', newline='\n') as f:
            for line in lines:
                f.write(json.dumps(line, default=str) + '\n')
    files = {name: sha256(out / name) for name in (*written, 'population.jsonl', 'pairs.jsonl')}
    manifest = dict(
        {field: g7_receipt[field] for field in BOUND}, experiment=EXPERIMENT,
        description='Combined population of corrected control references, reused original-policy records and '
                    're-executed affected sessions; not a 592-unit rerun.',
        status='PASS' if passed else 'FAIL', populationRecords=len(records),
        populationSha256=files['population.jsonl'], labelCounts=labels,
        entryClockCounts=dict(collections.Counter(r['ENTRY_CLOCK'] for r in records)),
        entryClockStatement='Combined results mix records produced under different entry clocks.',
        receipts={stage: sha256(Path(d) / 'receipt.json') for stage, d in zip(STAGES, directories)},
        artifactIntegrity={stage: receipts[stage]['artifactIntegrity'] for stage in STAGES},
        acceptanceSha256=acceptance_sha256, gateReceiptSha256=gate_sha256, sources=checksums,
        files=files)
    with open(out / 'population-manifest.json', 'x', encoding='utf-8') as f:
        json.dump(manifest, f, indent=1)
    return 0 if passed else 1


def main(argv):
    if len(argv) >= 4 and argv[0] == 'export':
        export(argv[1], json.loads(Path(argv[2]).read_text(encoding='utf-8'), parse_float=D), argv[3:])
        return 0
    if len(argv) == 12 and argv[0] == 'build':
        return command_build(*argv[1:])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
