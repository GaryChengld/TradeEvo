"""Tests for v002-exp-a-q1-population.py on synthetic records only."""
import copy
import importlib.util
import json
import tempfile
import unittest
import zipfile
from decimal import Decimal
from pathlib import Path

_spec = importlib.util.spec_from_file_location('q1', Path(__file__).with_name('v002-exp-a-q1-population.py'))
q1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(q1)
D = Decimal
SERIES = 'SPXW:2000-01-03:PM'
ALL_PASS = {g: 'PASS' for g in q1.REUSE_GATES}


def contract(strike):
    return {'series': {'id': SERIES, 'expiration': '2000-01-03'}, 'type': 'PUT', 'strike': strike}


def leg_text(strike):
    return f'Leg[series=Series[id={SERIES}, expiration=2000-01-03], type=PUT, strike={strike}]'


def traded(settle=False):
    """A bull put 5970/5960 sold for 1.50, then bought back for 0.50 or settled worthless."""
    def order(number, action, sign, prices):
        legs = [{'leg': contract(5970), 'quantity': -sign}, {'leg': contract(5960), 'quantity': sign}]
        fills = {f'f{number}{i}': {'id': f'f{number}{i}', 'orderId': f'o{number}', 'contract': x['leg'],
                                   'quantity': x['quantity'], 'price': price} for i, (x, price) in
                 enumerate(zip(legs, prices))}
        cash = -sum(D(f['quantity']) * D(f['price']) for f in fills.values())
        return ({'order': {'id': f'o{number}', 'action': action, 'quantity': 1, 'legs': legs,
                           'pair': {'series': {'id': SERIES}, 'side': 'BULL_PUT', 'shortStrike': 5970,
                                    'longStrike': 5960}},
                 'filled': {leg_text(5970): 1, leg_text(5960): 1}, 'proceeds': str(cash), 'costs': '3.0'}, fills)

    entry, fills = order(1, 'SELL_LIMIT', 1, ('2.00', '0.50'))
    orders, proceeds = [entry], D(entry['proceeds'])
    if not settle:
        close, more = order(2, 'BUY_LIMIT', -1, ('0.80', '0.30'))
        orders.append(close)
        fills.update(more)
        proceeds += D(close['proceeds'])
    gross = proceeds * 100
    fees = D('1.5') * len(fills)
    closure = {'gross': str(gross), 'net': None if settle else str(gross - fees),
               'settledExposure': {leg_text(5970): -1, leg_text(5960): 1} if settle else {},
               'settlementsApplied': [{'series': {'id': SERIES}, 'spot': '6000'}] if settle else []}
    return {'date': '2000-01-03', 'variant': 'E0_H',
            'position': {'entryDecision': '12:00:00', 'pair': {'shortStrike': 5970, 'longStrike': 5960}},
            'finalAccounting': {'orders': orders, 'fills': fills, 'signedProceeds': str(proceeds),
                                'feeReceipts': [{'fee': {'fillId': k, 'dollars': '1.5'}} for k in fills]},
            'result': {'status': 'COMPLETED', 'closure': closure}}


def row(date, settle=False):
    out = traded(settle)
    out['date'] = date
    return out


DATES = [f'2000-01-{d:02d}' for d in range(3, 13)]
AFFECTED = tuple(DATES[:2])


def inputs():
    control = ({d: row(d) for d in DATES}, q1.source('corrected', 'ref', 'x', 'c', 'VIX-Q1'))
    originals = {a: ({d: row(d) for d in DATES}, q1.source(a, 'orig', 'y', 'c', 'LEDGER_ONLY')) for a in q1.ARMS}
    again = {a: ({d: row(d) for d in AFFECTED}, dict(q1.source(a, 'g7', 'z', 'c', 'VIX-Q1'), stage='G7'))
             for a in q1.ARMS}
    return control, originals, again


def build(control, originals, again, gates=ALL_PASS):
    return q1.build(control, originals, again, gates, affected=AFFECTED)


class Population(unittest.TestCase):
    def test_protocol_cardinality_is_592(self):
        self.assertEqual(592, 148 + 3 * 143 + 3 * 5)

    def test_every_arm_and_session_once_with_provenance(self):
        records = build(*inputs())
        self.assertEqual(40, len(records))
        self.assertEqual(40, len({(r['session'], r['arm']) for r in records}))
        labels = {(r['arm'] == 'A0_CONTROL', r['session'] in AFFECTED, r['label']) for r in records}
        self.assertEqual({(True, True, q1.REFERENCE_LABEL), (True, False, q1.REFERENCE_LABEL),
                          (False, True, q1.REEXECUTED_LABEL), (False, False, q1.REUSED_LABEL)}, labels)
        for r in records:
            for field in ('session', 'arm', 'entryIdentity', 'sourceRun', 'sourceEvidence', 'sourceChecksum',
                          'inputPolicy', 'reuseEligible', 'verificationStatus', 'assessability'):
                self.assertIsNotNone(r[field], field)
            self.assertEqual(r['label'] == q1.REUSED_LABEL, r['reuseEligible'])

    def test_a_failed_or_absent_gate_never_reuses_a_record(self):
        for gates in ({**ALL_PASS, 'U6': 'PENDING_AUTHORIZED_EXECUTION'}, {}):
            records = build(*inputs(), gates=gates)
            self.assertNotIn(q1.REUSED_LABEL, {r['label'] for r in records})
            self.assertEqual(24, sum(r['label'] == q1.NOT_ASSESSABLE for r in records))

    def test_missing_evidence_stays_missing_and_is_not_filled_from_elsewhere(self):
        control, originals, again = inputs()
        del again['A1_NO_R2'][0][DATES[0]]
        del originals['A3_HOLD'][0][DATES[5]]
        records = {(r['session'], r['arm']): r for r in build(control, originals, again)}
        self.assertEqual('NOT_EXECUTED', records[DATES[0], 'A1_NO_R2']['reason'])
        self.assertIsNone(records[DATES[0], 'A1_NO_R2']['row'])
        self.assertEqual('ORIGINAL_RECORD_MISSING', records[DATES[5], 'A3_HOLD']['reason'])
        self.assertEqual({q1.NOT_ASSESSABLE}, set(records[DATES[5], 'A3_HOLD']['assessability'].values()))

    def test_verification_and_repeat_runs_and_double_counting_are_refused(self):
        control, originals, again = inputs()
        for stage in ('G5', 'G6A', 'G6C'):
            changed = copy.deepcopy(again)
            changed['A1_NO_R2'][1]['stage'] = stage
            with self.assertRaisesRegex(ValueError, 'only G7 executions'):
                build(control, originals, changed)
        again['A1_NO_R2'][0][DATES[5]] = row(DATES[5])
        with self.assertRaisesRegex(ValueError, 'double count'):
            build(control, originals, again)


class Accounting(unittest.TestCase):
    def test_closed_and_settled_records_reconcile(self):
        self.assertEqual([], q1.reconcile(traded()))
        self.assertEqual([], q1.reconcile(traded(settle=True)))

    def test_broken_records_are_flagged(self):
        breaks = {
            'per-leg swap': lambda r: r['finalAccounting']['orders'][0].update(filled={leg_text(5970): 2}),
            'duplicate order': lambda r: r['finalAccounting']['orders'].append(r['finalAccounting']['orders'][0]),
            'missing fee': lambda r: r['finalAccounting']['feeReceipts'].pop(),
            'wrong gross': lambda r: r['result']['closure'].update(gross='100.01'),
            'no closure': lambda r: r['result'].update(closure=None)}
        for name, apply in breaks.items():
            record = traded()
            apply(record)
            self.assertNotEqual([], q1.reconcile(record), name)

    def test_unknown_settlement_charges_are_never_zero(self):
        control, originals, again = inputs()
        control[0][DATES[3]] = row(DATES[3], settle=True)
        records = build(control, originals, again)
        result = q1.accounting(records)
        self.assertEqual('PASS', result['status'])
        arm = result['arms']['A0_CONTROL']
        self.assertEqual('UNKNOWN', arm['settlementCharges'])
        self.assertEqual('UNAVAILABLE', arm['completeNet'])
        self.assertEqual(arm['gross'] - arm['knownFees'], arm['knownFeeAdjusted'])
        self.assertEqual('NOT_APPLICABLE', result['arms']['A1_NO_R2']['settlementCharges'])
        settled = next(r for r in records if r['arm'] == 'A0_CONTROL' and r['session'] == DATES[3])
        self.assertEqual('UNAVAILABLE_UNKNOWN_SETTLEMENT_CHARGES', settled['assessability']['completeNetLevel'])

    def test_paired_differences_report_missing_outcomes(self):
        control, originals, again = inputs()
        del again['A2_NO_HARVEST'][0][DATES[1]]
        paired = q1.paired(build(control, originals, again))
        self.assertEqual([DATES[1]], paired['A2_NO_HARVEST']['missing'])
        self.assertEqual(9, len(paired['A2_NO_HARVEST']['bySession']))
        self.assertEqual(D(0), paired['A2_NO_HARVEST']['total'])


EXPLANATION = json.dumps(dict(location='preparation', path='preparation.provenance', expected='a', actual='b',
                              rule=None))


INTEGRITY = dict(ORIGINAL_RUN_ARTIFACT_INTEGRITY='NOT_ESTABLISHED', CURRENT_ARTIFACT_IDENTITY='VERIFIED',
                 POST_PIN_MODIFICATION_DETECTION='ENABLED')


def stage_directory(directory, stage, prior=None, **changes):
    """A synthetic passed stage, sealed over whatever the directory holds. Returns the directory."""
    directory.mkdir(parents=True, exist_ok=True)
    bound = dict(q1.CONTRACT, sourceCommit='s', comparisonRegisterSha256='r', documentSchemaSha256='d', authorizationSha256='z',
                 artifactIntegrity=INTEGRITY)
    bound.update(changes)
    (directory / 'units.jsonl').write_text('{}\n')
    (directory / 'stage-manifest.json').write_text('{}')
    row = dict(bound, unit=stage + '/u', status='PASS', differences=[])
    if stage == 'G7':
        name = 'explanatory/u.jsonl'
        (directory / 'explanatory').mkdir(exist_ok=True)
        (directory / name).write_text(EXPLANATION + '\n')
        row['explanatory'] = dict(comparison='B', judged=False, differences=1,
                                  byPath={'preparation.provenance': 1}, file=name)
    (directory / 'comparisons.jsonl').write_text(json.dumps(row) + '\n')
    seal(directory, stage, bound, prior)
    return directory


def seal(directory, stage, bound, prior=None):
    files = {p.relative_to(directory).as_posix(): q1.sha256(p)
             for p in directory.rglob('*') if p.is_file() and p.name != 'receipt.json'}
    link = q1.sha256(prior / 'receipt.json') if prior else None
    (directory / 'receipt.json').write_text(json.dumps(dict(
        bound, status='PASS', stage=stage, experiment=q1.EXPERIMENT, units=[stage + '/u'],
        priorReceiptSha256=link, files=files)))


def chain(temp, **changes):
    directories, prior = [], None
    for stage in q1.STAGES:
        prior = stage_directory(temp / stage.lower(), stage, prior, **changes.get(stage, {}))
        directories.append(prior)
    return directories


class Gates(unittest.TestCase):
    def test_a_population_needs_the_passed_unchanged_receipts(self):
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp) / 'g7'
            stage.mkdir()
            with self.assertRaisesRegex(ValueError, 'no receipt'):
                q1.require_receipt(stage, 'G7')
            stage_directory(stage, 'G7')
            q1.require_receipt(stage, 'G7')
            with self.assertRaisesRegex(ValueError, 'has not passed'):
                q1.require_receipt(stage, 'G5')
            (stage / 'extra.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'files differ'):
                q1.require_receipt(stage, 'G7')
            (stage / 'extra.json').unlink()
            (stage / 'units.jsonl').write_text('{"changed":1}\n')
            with self.assertRaisesRegex(ValueError, 'changed'):
                q1.require_receipt(stage, 'G7')

    def test_a_receipt_without_the_frozen_identities_or_over_failed_rows_is_refused(self):
        for field in q1.CONTRACT:
            with tempfile.TemporaryDirectory() as temp:
                stage = stage_directory(Path(temp) / 'g5', 'G5', **{field: '0' * 40})
                with self.assertRaisesRegex(ValueError, field):
                    q1.require_receipt(stage, 'G5')
        with tempfile.TemporaryDirectory() as temp:
            stage = stage_directory(Path(temp) / 'g5', 'G5')
            receipt = json.loads((stage / 'receipt.json').read_text())
            rows = (stage / 'comparisons.jsonl').read_text().replace('"PASS"', '"FAIL"')
            (stage / 'comparisons.jsonl').write_text(rows)
            seal(stage, 'G5', {f: receipt[f] for f in (*q1.BOUND, 'artifactIntegrity')})
            with self.assertRaisesRegex(ValueError, 'do not support'):
                q1.require_receipt(stage, 'G5')

    def test_a_g7_pass_needs_every_explanatory_artifact(self):
        def rows_change(stage, change):
            path = stage / 'comparisons.jsonl'
            row = json.loads(path.read_text())
            change(row)
            path.write_text(json.dumps(row) + '\n')

        damage = {
            'missing': lambda s: (s / 'explanatory/u.jsonl').unlink(),
            'malformed': lambda s: (s / 'explanatory/u.jsonl').write_text('{'),
            'incomplete': lambda s: (s / 'explanatory/u.jsonl').write_text(''),
            'substituted': lambda s: (s / 'explanatory/u.jsonl').write_text('{}\n'),
            'no summary': lambda s: rows_change(s, lambda r: r.pop('explanatory')),
            'judged': lambda s: rows_change(s, lambda r: r['explanatory'].update(judged=True)),
        }
        for name, apply in damage.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as temp:
                stage = stage_directory(Path(temp) / 'g7', 'G7')
                receipt = json.loads((stage / 'receipt.json').read_text())
                apply(stage)
                seal(stage, 'G7', {f: receipt[f] for f in (*q1.BOUND, *q1.CONTRACT, 'artifactIntegrity')})
                with self.assertRaises(ValueError):
                    q1.require_receipt(stage, 'G7')

    def test_a_stage_must_state_the_integrity_limitation(self):
        for statement in (None, dict(INTEGRITY, ORIGINAL_RUN_ARTIFACT_INTEGRITY='ESTABLISHED')):
            with self.subTest(statement=statement), tempfile.TemporaryDirectory() as temp:
                stage = stage_directory(Path(temp) / 'g5', 'G5', artifactIntegrity=statement)
                with self.assertRaisesRegex(ValueError, 'integrity'):
                    q1.require_receipt(stage, 'G5')

    def test_the_stages_form_one_chain_under_one_binding(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(4, len(q1.require_chain(chain(Path(temp)))))
        for field in ('sourceCommit', 'comparisonRegisterSha256', 'documentSchemaSha256', 'authorizationSha256'):
            with tempfile.TemporaryDirectory() as temp:
                directories = chain(Path(temp), G6C={field: 'x'})
                with self.assertRaisesRegex(ValueError, 'disagree on ' + field):
                    q1.require_chain(directories)
        with tempfile.TemporaryDirectory() as temp:
            directories = chain(Path(temp))
            other = stage_directory(Path(temp) / 'other', 'G6A', None)
            with self.assertRaisesRegex(ValueError, 'does not follow'):
                q1.require_chain([directories[0], other, *directories[2:]])


C2 = ('evidenceSupplementCommit', 'evidenceSupplementBlob')
LIMITS = dict(A1_PREPARATION='NOT_ASSESSABLE', A1_ORIGINAL_JOURNAL='NOT_ASSESSABLE')
QUALIFIED = 'PASS_WITHIN_RETAINED_RECORD_SCOPE'
A1 = 'A1_NO_R2'
CHECKS = ('2000-02-01', '2000-02-02')
DAYS = list(q1.AFFECTED) + [f'2025-{m:02d}-{d:02d}' for m in range(1, 7) for d in range(1, 25)][:143]
NO_TRADE = set(DAYS[-5:])
SHAPE = dict(sessions=148, noTrade=5, controlTotals=None)


def session(date, arm, hold=False):
    run_id = f'{arm}/{date}'
    if date in NO_TRADE:
        return {'date': date, 'variant': 'E0_H', 'runId': run_id, 'position': None, 'finalAccounting': {},
                'result': {'status': 'COMPLETED', 'closure': None}}
    out = row(date, settle=hold)
    out['runId'] = run_id
    out['position'].update(credit=1.5, filled=f'{date}T12:01:00Z')
    out['position']['pair']['side'] = 'BULL_PUT'
    out['result']['closure'].update(reason='SETTLED_HOLD_COMPARATOR' if hold else 'EXIT_TIME',
                                    originalTrigger=None, debit=0)
    for order in out['finalAccounting']['orders']:
        order.update(costs=3, signed=0, finalAt=None, cancellationAt=None, expiryFired=False)
    for fill in out['finalAccounting']['fills'].values():
        fill['occurred'] = f'{date}T12:01:00Z' if fill['orderId'] == 'o1' else f'{date}T15:00:00Z'
    return out


def write_run(directory, rows):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'sessions.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    (directory / 'decisions.jsonl').write_text(''.join(json.dumps(
        {'date': r['date'], 'variant': 'E0_H', 'nominal': '12:00:00', 'cutoff': r['date'] + 'T12:01:00Z'}) + '\n'
        for r in rows if r['position']))


def stage_units(stage):
    arms = ['A0_CONTROL'] if stage == 'G5' else list(q1.ARMS)
    dates = q1.AFFECTED if stage == 'G7' else CHECKS[:1] if stage == 'G6C' else CHECKS
    return [f'{stage}/{a}/{d}' for a in arms for d in dates]


def bound():
    return dict(q1.CONTRACT, sourceCommit='s', comparisonRegisterSha256='r', documentSchemaSha256='d',
                authorizationSha256='z', artifactIntegrity=INTEGRITY)


def c2_stage(directory, stage, prior, provenance, rows_change=None, receipt_change=None):
    """A passed C2 stage with one row per unit; A1 is qualified where it is compared with its retained records."""
    directory.mkdir(parents=True, exist_ok=True)
    for arm in q1.ARMS:
        if stage == 'G7':
            write_run(directory / arm, [session(d, arm, arm == 'A3_HOLD') for d in q1.AFFECTED])
    (directory / 'units.jsonl').write_text('{}\n')
    (directory / 'stage-manifest.json').write_text(json.dumps(dict(
        stage=stage, entryClock='REPLAY_CORRECTED', sourceCommit='s', inputQualityPolicy='VIX-Q1')))
    rows, items = [], []
    for unit in stage_units(stage):
        _, arm, date = unit.split('/')
        row_ = dict(bound(), unit=unit, status='PASS', differences=[])
        retained = arm == A1 and stage in ('G6A', 'G7')
        if retained:
            row_.update(LIMITS, status=QUALIFIED)
        if stage == 'G7':
            name = f'explanatory/{arm}-{date}.jsonl'
            (directory / 'explanatory').mkdir(exist_ok=True)
            (directory / name).write_text(EXPLANATION + '\n')
            row_['explanatory'] = dict(comparison='B', judged=False, differences=1,
                                       byPath={'preparation.provenance': 1}, file=name)
            if retained:
                items.append(dict(id=f'{unit}|preparation.provenance', kind='RETAINED_DIFFERENCE', unit=unit,
                                  status='UNRESOLVED'))
                items += [dict(id=f'{unit}|{k}', kind='AUTHORIZED_UNAVAILABILITY', unit=unit, case='B',
                               status='NOT_ASSESSABLE') for k in sorted(LIMITS)]
        rows.append(row_)
    if rows_change:
        rows_change(rows)
    (directory / 'comparisons.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    if stage == 'G7':
        (directory / 'a1-dispositions.jsonl').write_text(''.join(json.dumps(i) + '\n' for i in items))
        (directory / 'a1-population-provenance.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in provenance))
    units = stage_units(stage)
    body = dict(bound(), status='PASS', stage=stage, experiment=q1.EXPERIMENT, units=units,
                priorReceiptSha256=q1.sha256(prior / 'receipt.json') if prior else None)
    if stage in ('G6A', 'G7'):
        body.update(LIMITS, status=QUALIFIED)
    if receipt_change:
        receipt_change(body)
    body['files'] = {p.relative_to(directory).as_posix(): q1.sha256(p)
                     for p in directory.rglob('*') if p.is_file() and p.name != 'receipt.json'}
    (directory / 'receipt.json').write_text(json.dumps(body))
    return directory


def producing_manifests(temp):
    """The manifests of the two earlier executions, with the fields the clock rule reads."""
    (temp / 'reference' / 'run-manifest.json').write_text(json.dumps(dict(
        runId=q1.REFERENCE_RUN_ID, sourceCommit=q1.REFERENCE_COMMIT, mode='RUN', variants=['E0_H'],
        authorization='synthetic', configuration={'revision': 'fixture'})))
    (temp / 'original' / 'treatments' / 'run-manifest.json').write_text(json.dumps(dict(
        experiment=q1.ORIGINAL_EXPERIMENT, sourceCommit=q1.ORIGINAL_COMMIT, mode='TREATMENTS', arms=list(q1.ARMS),
        engine={'commit': q1.ORIGINAL_COMMIT[:7], 'dirty': False}, configuration={'revision': 'fixture'})))


class World:
    """Reference, original records, four stages, gates and the Coordinator's acceptance record."""

    def __init__(self, temp, provenance_change=None, **stage_changes):
        self.temp = temp
        write_run(temp / 'reference', [session(d, 'A0_CONTROL') for d in DAYS])
        for arm in q1.ARMS:
            write_run(temp / 'original' / 'treatments' / arm,
                      [session(d, arm, arm == 'A3_HOLD') for d in DAYS])
        producing_manifests(temp)
        self.pins = {name: q1.sha256(path) for name, path in q1.source_files(temp / 'reference', temp / 'original')}
        a1 = temp / 'original' / 'treatments' / A1
        provenance = [dict(labels=[q1.REUSED_LABEL, q1.RETAINED_LABEL], arm=A1, session=d,
                           originalRunId=f'{A1}/{d}', sourceFile=f'treatments/{A1}/sessions.jsonl',
                           sourceSha256=q1.sha256(a1 / 'sessions.jsonl'),
                           decisionsFile=f'treatments/{A1}/decisions.jsonl',
                           decisionsSha256=q1.sha256(a1 / 'decisions.jsonl'), inputPolicy='LEDGER_ONLY',
                           ORIGINAL_PER_RUN_FILE='UNAVAILABLE', **{f: q1.CONTRACT[f] for f in C2})
                      for d in sorted(DAYS) if d not in q1.AFFECTED]
        if provenance_change:
            provenance_change(provenance)
        prior = None
        for stage in q1.STAGES:
            prior = c2_stage(temp / stage.lower(), stage, prior, provenance, **stage_changes.get(stage, {}))
        (temp / 'mapping.json').write_text(json.dumps({'dates': {d: {'value': '6000'} for d in DAYS}}))
        self.gate()

    def gate(self, change=None):
        """The launcher's gate receipt over these directories, as G8-GATE writes it."""
        temp, directory = self.temp, self.temp / 'gate'
        directory.mkdir(exist_ok=True)
        acceptance = self.acceptance()
        body = dict(bound(), experiment=q1.EXPERIMENT, recordType=q1.GATE_TYPE, status='PASS',
                    stageReceipts={s: q1.sha256(temp / s.lower() / 'receipt.json') for s in q1.STAGES},
                    preflightSha256='p' * 64, acceptanceSha256=q1.sha256(acceptance),
                    dispositionItemsSha256=q1.sha256(temp / 'g7' / 'a1-dispositions.jsonl'), sources=self.pins,
                    coordinatorEngineeringAcceptance='synthetic',
                    u4=dict(stage1=q1.U4_STAGE1, stage2=q1.U4_STAGE2, stage2RecordSha256='u' * 64),
                    gates={g: {'status': 'PASS', 'basis': ['synthetic']} for g in q1.REUSE_GATES})
        del body['artifactIntegrity']
        if change:
            change(body)
        (directory / 'g8-gate-receipt.json').write_text(json.dumps(body))

    def acceptance(self, change=None):
        g7 = self.temp / 'g7'
        items = [json.loads(x) for x in (g7 / 'a1-dispositions.jsonl').read_text().splitlines()]
        record = dict(bound(), experiment=q1.EXPERIMENT, recordType='EXP_V002_A_Q1_G7_COORDINATOR_ACCEPTANCE', issuedBy='COORDINATOR',
                      coordinatorDecisionReference='decision-1', coordinatorReadinessConfirmation='ready',
                      g7ReceiptSha256=q1.sha256(g7 / 'receipt.json'),
                      dispositionItemsSha256=q1.sha256(g7 / 'a1-dispositions.jsonl'),
                      dispositions=[dict(id=i['id'], case='A', status='ACCEPTED_BY_COORDINATOR', basis='fixture')
                                    for i in items if i['kind'] == 'RETAINED_DIFFERENCE'])
        del record['artifactIntegrity']
        if change:
            change(record)
        path = self.temp / 'acceptance.json'
        path.write_text(json.dumps(record))
        return path

    def build(self, acceptance=None, digest=None, out='out'):
        acceptance = acceptance or self.acceptance()
        temp = self.temp
        return q1.command_build(*[str(temp / n) for n in ('g5', 'g6a', 'g6c', 'g7', 'original', 'mapping.json',
                                                          'reference', 'gate')],
                                str(acceptance), digest or q1.sha256(acceptance), str(temp / out),
                                shape=SHAPE, pins=self.pins)

    def read(self, name):
        text = (self.temp / 'out' / name).read_text()
        return [json.loads(x) for x in text.splitlines()] if name.endswith('.jsonl') else json.loads(text)


class BuildCommand(unittest.TestCase):
    """The whole `build` command over synthetic stage directories with the protocol's cardinality."""

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.world = World(Path(cls.temp.name))
        cls.status = cls.world.build()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_592_records_with_the_frozen_labels_and_no_evidence_run_counted(self):
        records = self.world.read('population.jsonl')
        self.assertEqual(0, self.status, self.world.read('invariance.json'))
        self.assertEqual(592, len(records))
        self.assertEqual(592, len({(r['session'], r['arm']) for r in records}))
        self.assertEqual(592, len({r['runId'] for r in records}))
        count = lambda label, arm=None: sum(r['label'] == label and arm in (None, r['arm']) for r in records)
        self.assertEqual((148, 429, 15), (count(q1.REFERENCE_LABEL), count(q1.REUSED_LABEL),
                                          count(q1.REEXECUTED_LABEL)))
        for arm in q1.ARMS:
            self.assertEqual((143, 5), (count(q1.REUSED_LABEL, arm), count(q1.REEXECUTED_LABEL, arm)))
        with self.assertRaises(FileExistsError):
            self.world.build()

    def test_every_record_carries_the_seven_clock_fields_of_its_producing_execution(self):
        records = self.world.read('population.jsonl')
        for record in records:
            self.assertTrue(all(record[f] for f in q1.CLOCK_FIELDS), record['session'])
            self.assertEqual({'commit': q1.CONTRACT['clockSupplementCommit'],
                              'blob': q1.CONTRACT['clockSupplementBlob']}, record['C3_IDENTITY'])
            self.assertEqual(record['sourceCommit'], record['PRODUCING_SOURCE'])
            self.assertTrue(record['PRODUCING_RUN'].endswith('/' + record['row']['runId']))
        counts = {'FULL_STRATEGY': 148, 'REPLAY_ORIGINAL': 429, 'REPLAY_CORRECTED': 15}
        self.assertEqual(counts, self.world.read('population-manifest.json')['entryClockCounts'])

    def test_an_unestablished_clock_stops_the_build_and_publishes_nothing(self):
        def edit_manifest(path, change):
            body = json.loads(path.read_text())
            change(body)
            path.write_text(json.dumps(body))

        def reference(temp):
            return temp / 'reference' / 'run-manifest.json'

        def original(temp):
            return temp / 'original' / 'treatments' / 'run-manifest.json'

        damages = {
            'no producing manifest': lambda t: reference(t).unlink(),
            'sourceCommit of reference': lambda t: edit_manifest(reference(t), lambda b: b.update(sourceCommit='x')),
            'full strategy run': lambda t: edit_manifest(reference(t), lambda b: b.update(variants=['EP_H1'])),
            'experiment of treatments': lambda t: edit_manifest(original(t), lambda b: b.pop('experiment')),
            'treatment replay': lambda t: edit_manifest(original(t), lambda b: b['engine'].update(dirty=True))}
        for message, damage in damages.items():
            with self.subTest(message), tempfile.TemporaryDirectory() as temp:
                world = World(Path(temp))
                damage(Path(temp))
                with self.assertRaisesRegex(ValueError, message):
                    world.build()
                self.assertFalse((Path(temp) / 'out').exists())

    def test_retained_provenance_is_on_the_reused_a1_records_only(self):
        for r in self.world.read('population.jsonl'):
            retained = r['arm'] == A1 and r['label'] == q1.REUSED_LABEL
            self.assertEqual(retained, q1.RETAINED_LABEL in r['provenanceLabels'], (r['arm'], r['session']))
            if retained:
                self.assertEqual('UNAVAILABLE', r['retainedProvenance']['ORIGINAL_PER_RUN_FILE'])
                self.assertEqual(r['runId'], r['retainedProvenance']['originalRunId'])
            else:
                self.assertIsNone(r['retainedProvenance'])
            self.assertTrue(r['sourceChecksum'])
            self.assertIsNotNone(r['exposure'] if r['entryIdentity']['traded'] else {})

    def test_records_point_at_the_checks_that_cover_them(self):
        records = {(r['session'], r['arm']): r for r in self.world.read('population.jsonl')}
        g7 = records[q1.AFFECTED[0], A1]['verificationPointers']
        self.assertEqual(['G7'], [p['stage'] for p in g7])
        self.assertEqual(QUALIFIED, g7[0]['status'])
        self.assertEqual(q1.sha256(self.world.temp / 'g7' / 'receipt.json'), g7[0]['receiptSha256'])

    def test_assessability_states_reasons_per_measure_and_arm(self):
        arms = self.world.read('assessability.json')['arms']
        self.assertEqual({'A0_CONTROL', *q1.ARMS}, set(arms))
        for arm, measures in arms.items():
            for name, value in measures.items():
                self.assertTrue(value['status'] == 'ASSESSABLE' or value['reasons'], (arm, name))
        self.assertEqual('NOT_ASSESSABLE', arms[A1]['a1Preparation']['status'])
        self.assertEqual('NOT_ASSESSABLE', arms[A1]['a1OriginalJournal']['status'])
        self.assertNotIn('a1Preparation', arms['A2_NO_HARVEST'])
        self.assertEqual('UNAVAILABLE', arms['A3_HOLD']['completeNetLevel']['status'])
        self.assertIn('UNKNOWN_SETTLEMENT_CHARGES', arms['A3_HOLD']['completeNetLevel']['reasons'])
        self.assertEqual('NOT_ASSESSABLE', arms['A3_HOLD']['completeNetDirection']['status'])
        self.assertEqual('NOT_ASSESSABLE', arms['A2_NO_HARVEST']['markByMarkComparison']['status'])
        self.assertEqual('NOT_ESTABLISHED', arms['A2_NO_HARVEST']['independentValidation']['status'])

    def test_exposure_accounting_and_pairing_reconcile_against_the_control(self):
        accounting = self.world.read('accounting.json')
        self.assertEqual([], accounting['failures'])
        self.assertEqual('PASS', accounting['exposureReconciliation']['status'])
        self.assertEqual('UNKNOWN', accounting['arms']['A3_HOLD']['settlementCharges'])
        measures = self.world.read('measures.json')
        self.assertEqual(143, measures['arms']['A3_HOLD']['exposure']['openAtClose'])
        self.assertEqual(0, measures['arms'][A1]['exposure']['openAtClose'])
        self.assertIn('T3maxDrawdown', measures['arms'][A1]['tail'])
        self.assertIn('loo', measures['comparisons'][A1])
        pairs = self.world.read('pairs.jsonl')
        self.assertEqual(3 * 143, len(pairs))
        self.assertTrue(all(p['controlArm'] == 'A0_CONTROL' for p in pairs))

    def test_the_control_is_reconciled_with_the_fixed_totals_without_tolerance(self):
        run = q1.exp_a.Run(self.world.temp / 'reference')
        good = dict(entries=143, settled=0, gross='14300.000', knownFees='858', knownFeeAdjusted='13442.000',
                    noTradeDates=sorted(NO_TRADE), reasons={'EXIT_TIME': 143})
        self.assertEqual(dict(status='PASS', failed=[]), q1.control_reconciliation(run, good))
        for name, wrong in dict(gross='14300.001', entries=142, reasons={'EXIT_TIME': 142},
                                noTradeDates=[]).items():
            self.assertEqual([name], q1.control_reconciliation(run, dict(good, **{name: wrong}))['failed'])

    def test_no_population_is_published_without_the_launchers_gate_receipt(self):
        def refused(message, change=None, remove=False):
            self.world.gate(change)
            if remove:
                (self.world.temp / 'gate' / 'g8-gate-receipt.json').unlink()
            with self.assertRaisesRegex(ValueError, message):
                self.world.build(out='gated')
            self.assertFalse((self.world.temp / 'gated').exists())

        try:
            refused('no gate receipt', remove=True)
            refused('status', lambda r: r.update(status='FAIL'))
            refused('recordType', lambda r: r.update(recordType='x'))
            for field in (*q1.BOUND, 'experiment', 'acceptanceSha256', 'dispositionItemsSha256'):
                refused(field, lambda r, f=field: r.update({f: 'x'}))
            refused('stageReceipts', lambda r: r['stageReceipts'].update(G5='0' * 64))
            refused('stageReceipts', lambda r: r['stageReceipts'].pop('G7'))
            refused('sources', lambda r: r.update(sources=dict(r['sources'], **{'reference/sessions.jsonl': '0'})))
            refused('preflightSha256', lambda r: r.pop('preflightSha256'))
            refused('U4', lambda r: r['gates']['U4'].update(status='PENDING'))
            refused('U6', lambda r: r['gates']['U6'].update(basis=[]))
            refused('gates', lambda r: r['gates'].pop('U1'))
        finally:
            self.world.gate()

    def test_manifest_identifies_the_population_and_its_outputs(self):
        manifest = self.world.read('population-manifest.json')
        self.assertEqual(q1.sha256(self.world.temp / 'out' / 'population.jsonl'), manifest['populationSha256'])
        self.assertEqual({'CORRECTED_CONTROL_REFERENCE': 148, 'REUSED_ORIGINAL_POLICY_RECORD': 429,
                          'CORRECTED_POLICY_REEXECUTED_RECORD': 15}, manifest['labelCounts'])
        self.assertIn('not a 592-unit rerun', manifest['description'])
        self.assertEqual(q1.sha256(self.world.temp / 'acceptance.json'), manifest['acceptanceSha256'])
        for name, digest in manifest['files'].items():
            self.assertEqual(q1.sha256(self.world.temp / 'out' / name), digest)
        self.assertEqual(q1.CONTRACT, {f: manifest[f] for f in q1.CONTRACT})
        gates = self.world.read('gate-table.json')
        for arm in q1.ARMS:
            self.assertEqual({f'U{n}': 'PASS' for n in range(1, 9)}, gates[arm])


class CoordinatorAcceptance(unittest.TestCase):
    """G8 stays closed, with nothing written, without the Coordinator's own record."""

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.world = World(Path(cls.temp.name))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def closed(self, message, change=None, digest=None):
        with self.assertRaisesRegex(ValueError, message):
            self.world.build(self.world.acceptance(change), digest)
        self.assertFalse((self.world.temp / 'out').exists())

    def test_the_record_must_be_the_one_whose_digest_the_coordinator_stated(self):
        self.closed('stated by the Coordinator', digest='0' * 64)
        with self.assertRaisesRegex(ValueError, 'no Coordinator acceptance record'):
            self.world.build(self.world.temp / 'none.json', '0' * 64)

    def test_a_record_bound_to_other_evidence_or_identity_is_refused(self):
        for field in (*q1.BOUND, 'g7ReceiptSha256', 'dispositionItemsSha256', 'recordType', 'issuedBy'):
            with self.subTest(field):
                self.closed(field, lambda r: r.update({field: 'x'}))
        for field in ('coordinatorDecisionReference', 'coordinatorReadinessConfirmation'):
            with self.subTest(field):
                self.closed(field, lambda r: r.update({field: ' '}))
        self.closed('unknown field', lambda r: r.update(proposedBy='engineering'))

    def test_every_retained_difference_needs_an_accepted_disposition(self):
        self.closed('unresolved', lambda r: r['dispositions'].pop())
        for case, status in (('A', 'PROPOSED'), ('C', 'PROPOSED'), ('B', 'NOT_ASSESSABLE'),
                             ('D', 'ACCEPTED_BY_COORDINATOR')):
            with self.subTest(case=case, status=status):
                self.closed('not an accepted disposition',
                            lambda r: r['dispositions'][0].update(case=case, status=status))
        self.closed('not an accepted disposition', lambda r: r['dispositions'][0].update(basis=''))
        self.closed('of no recorded item', lambda r: r['dispositions'].append(dict(r['dispositions'][0], id='x')))
        self.closed('two dispositions', lambda r: r['dispositions'].append(r['dispositions'][0]))


class RetainedEvidence(unittest.TestCase):
    """What C2 changes in the stage receipts and in the reused records."""

    def refused(self, message, provenance_change=None, **stage_changes):
        with tempfile.TemporaryDirectory() as temp:
            world = World(Path(temp), provenance_change, **stage_changes)
            with self.assertRaisesRegex(ValueError, message):
                world.build()
            self.assertFalse((Path(temp) / 'out').exists())

    def test_a_retained_result_is_never_an_unqualified_pass(self):
        def unqualified(rows):
            next(r for r in rows if '/A1_NO_R2/' in r['unit']).update(status='PASS')

        def limitation(rows):
            next(r for r in rows if '/A1_NO_R2/' in r['unit']).update(A1_PREPARATION='PASS')

        def other_arm(rows):
            next(r for r in rows if '/A2_NO_HARVEST/' in r['unit']).update(status=QUALIFIED)

        for change in (unqualified, limitation, other_arm):
            with self.subTest(change.__name__):
                self.refused('G6A has not passed', G6A=dict(rows_change=change))
        self.refused('G7 has not passed', G7=dict(receipt_change=lambda r: r.update(status='PASS')))
        self.refused('evidenceSupplementBlob', G5=dict(receipt_change=lambda r: r.pop('evidenceSupplementBlob')))

    def test_wrong_retained_provenance_is_refused(self):
        for name, change in {'missing': lambda p: p.pop(), 'run': lambda p: p[0].update(originalRunId='x'),
                             'arm': lambda p: p[0].update(arm='A2_NO_HARVEST'),
                             'checksum': lambda p: p[0].update(sourceSha256='0' * 64),
                             'label': lambda p: p[0].update(labels=[q1.REUSED_LABEL]),
                             'identity': lambda p: p[0].update(evidenceSupplementBlob='x'),
                             'affected': lambda p: p[0].update(session=q1.AFFECTED[0])}.items():
            with self.subTest(name):
                self.refused('retained provenance', change)

    def test_changed_or_duplicated_source_records_are_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            world = World(Path(temp))
            path = Path(temp) / 'original' / 'treatments' / 'A2_NO_HARVEST' / 'sessions.jsonl'
            path.write_text(path.read_text() + path.read_text().splitlines()[0] + '\n')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                world.build()
            with self.assertRaisesRegex(ValueError, 'two records'):
                q1.read_rows(path)


class Export(unittest.TestCase):
    def test_only_structured_evidence_without_rejected_readings_is_exported(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            rejected = {'2000-01-03': ['142.5']}
            clean = temp / 'sessions.jsonl'
            clean.write_text(json.dumps({'date': '2000-01-03', 'vixObservedAt': 142.5, 'vix': {'value': 14.0},
                                         'price': 142.5}) + '\n')
            index = q1.export(temp / 'ok.zip', rejected, [clean])
            self.assertEqual(1, len(index))
            with zipfile.ZipFile(temp / 'ok.zip') as package:
                self.assertEqual(2, len(package.namelist()))
            with self.assertRaises(FileExistsError):
                q1.export(temp / 'ok.zip', rejected, [clean])
            journal = temp / 'v002-journal.json'
            journal.write_text('[]')
            with self.assertRaisesRegex(ValueError, 'not an exportable'):
                q1.export(temp / 'journal.zip', rejected, [journal])
            for leak in ({'date': '2000-01-03', 'vix': {'value': 142.5}}, {'date': '2000-01-03', 'currentVix': 142.5},
                         {'date': '2000-01-03', 'reading': {'value': 142.5, 'observed': 'x'}},
                         {'date': '2000-01-03', 'text': '{"vix": 142.5}'}):
                dirty = temp / 'decisions.jsonl'
                dirty.write_text(json.dumps(leak) + '\n')
                with self.assertRaisesRegex(ValueError, 'rejected reading'):
                    q1.export(temp / 'bad.zip', rejected, [dirty])
                self.assertFalse((temp / 'bad.zip').exists())


if __name__ == '__main__':
    unittest.main()
