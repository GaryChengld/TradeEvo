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


class Gates(unittest.TestCase):
    def test_a_population_needs_the_passed_unchanged_receipts(self):
        with tempfile.TemporaryDirectory() as temp:
            stage = Path(temp)
            with self.assertRaisesRegex(ValueError, 'no receipt'):
                q1.require_receipt(stage, 'G7')
            (stage / 'units.jsonl').write_text('{}\n')
            receipt = dict(status='PASS', stage='G7', experiment=q1.EXPERIMENT, protocolCommit=q1.PROTOCOL_COMMIT,
                           files={'units.jsonl': q1.sha256(stage / 'units.jsonl')})
            (stage / 'receipt.json').write_text(json.dumps(receipt))
            q1.require_receipt(stage, 'G7')
            with self.assertRaisesRegex(ValueError, 'has not passed'):
                q1.require_receipt(stage, 'G5')
            (stage / 'units.jsonl').write_text('{"changed":1}\n')
            with self.assertRaisesRegex(ValueError, 'changed'):
                q1.require_receipt(stage, 'G7')


class BuildCommand(unittest.TestCase):
    """The whole `build` command over synthetic stage directories with the protocol's cardinality."""

    def test_builds_592_records_and_refuses_without_the_receipts(self):
        dates = list(q1.AFFECTED) + [f'2025-{m:02d}-{d:02d}' for m in range(1, 7) for d in range(1, 25)][:143]
        no_trade = set(dates[-5:])

        def session(date, hold=False):
            if date in no_trade:
                return {'date': date, 'variant': 'E0_H', 'position': None, 'finalAccounting': {},
                        'result': {'status': 'COMPLETED', 'closure': None}}
            out = row(date, settle=hold)
            out['position'].update(credit=1.5)
            out['position']['pair']['side'] = 'BULL_PUT'
            out['result']['closure'].update(reason='SETTLED_HOLD_COMPARATOR' if hold else 'EXIT_TIME',
                                            originalTrigger=None, debit=0)
            for order in out['finalAccounting']['orders']:
                order.update(costs=3, signed=0, finalAt=None, cancellationAt=None, expiryFired=False)
            return out

        def write(directory, rows):
            directory.mkdir(parents=True)
            (directory / 'sessions.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
            (directory / 'decisions.jsonl').write_text('')

        def receipt(directory, stage):
            (directory / 'units.jsonl').write_text('{}\n')
            (directory / 'receipt.json').write_text(json.dumps(dict(
                status='PASS', stage=stage, experiment=q1.EXPERIMENT, protocolCommit=q1.PROTOCOL_COMMIT,
                sourceCommit='s', files={'units.jsonl': q1.sha256(directory / 'units.jsonl')})))

        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            write(temp / 'reference', [session(d) for d in dates])
            for arm in q1.ARMS:
                write(temp / 'original' / 'treatments' / arm, [session(d, arm == 'A3_HOLD') for d in dates])
                write(temp / 'g7' / arm, [session(d, arm == 'A3_HOLD') for d in q1.AFFECTED])
            (temp / 'g5').mkdir()
            (temp / 'mapping.json').write_text(json.dumps({'dates': {d: {'value': '6000'} for d in dates}}))
            (temp / 'gates.json').write_text(json.dumps(dict(ALL_PASS, referenceRun=str(temp / 'reference'))))
            args = [str(temp / n) for n in ('g5', 'g7', 'original', 'mapping.json', 'gates.json', 'out')]
            with self.assertRaisesRegex(ValueError, 'no receipt'):
                q1.command_build(*args)
            self.assertFalse((temp / 'out').exists())
            receipt(temp / 'g5', 'G5')
            receipt(temp / 'g7', 'G7')
            status = q1.command_build(*args)
            accounting = json.loads((temp / 'out' / 'accounting.json').read_text())
            invariance = json.loads((temp / 'out' / 'invariance.json').read_text())
            self.assertEqual(592, len((temp / 'out' / 'population.jsonl').read_text().splitlines()))
            self.assertEqual([], accounting['failures'])
            self.assertEqual({a: 'PASS' for a in q1.ARMS}, {a: v['status'] for a, v in invariance.items()},
                             {a: v.get('violations', [])[:2] for a, v in invariance.items()})
            self.assertEqual(0, status)
            with self.assertRaises(FileExistsError):
                q1.command_build(*args)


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
