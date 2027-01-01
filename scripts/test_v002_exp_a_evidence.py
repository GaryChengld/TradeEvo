"""Tests for v002-exp-a-evidence.py. The last class reads the original run and is skipped where it is absent."""
import copy
import importlib.util
import os
import unittest
from decimal import Decimal as D
from pathlib import Path
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location('exp_a', Path(__file__).with_name('v002-exp-a-evidence.py'))
exp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exp)

ORIGINAL = Path(os.environ.get('V002_ORIGINAL_RUN',
                               r'C:/Workspaces/sharedData/ODTE-SPX/V002/backtest-restuls/v002-r5-exploratory-001'))


class Arithmetic(unittest.TestCase):
    def test_numbers_compare_by_value_without_tolerance(self):
        self.assertEqual([], list(exp.differences({'a': D('1.20')}, {'a': D('1.2')})))
        self.assertEqual([('.a', D('0.1'), D('0.1000000000000001'))],
                         list(exp.differences({'a': D('0.1')}, {'a': D('0.1000000000000001')})))
        self.assertTrue(list(exp.differences([1], [1, 2])))
        self.assertTrue(list(exp.differences(False, 0)))

    def test_linear_quartiles_and_counts(self):
        got = exp.distribution([D(4), D(-1), D(0), D(2)])
        self.assertEqual((D('-0.25'), D(1), D('2.5')), (got['q25'], got['median'], got['q75']))
        self.assertEqual((2, 1, 1), (got['improved'], got['unchanged'], got['worsened']))

    def test_drawdown_starts_at_zero(self):
        self.assertEqual(D(7), exp.drawdown([('a', D(-5)), ('b', D(2)), ('c', D(-4))]))

    def test_leave_one_out_reports_sign_changes(self):
        got = exp.leave_one_out([('a', D(10)), ('b', D(-4)), ('c', D(0))])
        self.assertEqual((D(6), D(-4), D(10)), (got['total'], got['minimum'], got['maximum']))
        self.assertEqual(['a'], got['sessionsChangingSign'])

    def test_terminal_payoff(self):
        put = dict(side='BULL_PUT', shortStrike=D(5955))
        call = dict(side='BEAR_CALL', shortStrike=D(6045))
        self.assertEqual([D(0), D(5), D(10)], [exp.terminal_payoff(put, D(s)) for s in ('5978', '5950', '5900')])
        self.assertEqual([D(0), D('2.30')], [exp.terminal_payoff(call, D(s)) for s in ('6044.90', '6047.30')])


def synthetic(outcomes):
    """outcomes: date -> None (no trade) or (gross, fees, settled); gross None means unassessable."""
    trades, sessions = {}, {}
    for date, o in outcomes.items():
        sessions[date] = dict(date=date, result=dict(status='COMPLETED'), finalAccounting=dict(orders=[]))
        if o is None:
            trades[date] = None
            continue
        gross, fees, settled = (None if o[0] is None else D(o[0])), D(o[1]), o[2]
        trades[date] = dict(date=date, status='COMPLETED' if gross is not None else 'NOT_TERMINAL_AT_HORIZON',
                            side='BULL_PUT', shortStrike=D(100), longStrike=D(90), gross=gross, knownFees=fees,
                            knownFeeAdjusted=None if gross is None else gross - fees,
                            settled=None if gross is None else settled, reason='EXIT_HARVEST' if gross is not None else None,
                            assessable=gross is not None)
    return SimpleNamespace(trades=trades, sessions=sessions, decisions={})


class Pairing(unittest.TestCase):
    control = synthetic({'d1': ('50', '6', False), 'd2': None, 'd3': ('-200', '6', False)})

    def test_paired_differences_reconcile_with_arm_totals(self):
        treated = synthetic({'d1': ('80', '3', True), 'd2': None, 'd3': ('-900', '3', True)})
        pairs, missing, summary, loo = exp.paired(self.control, treated, 'A3_HOLD')
        for trade_key, delta_key in (('gross', 'deltaGross'), ('knownFees', 'deltaKnownFees'),
                                     ('knownFeeAdjusted', 'deltaKfa')):
            total = lambda run: sum(t[trade_key] for t in run.trades.values() if t)
            self.assertEqual(total(treated) - total(self.control), sum(p[delta_key] for p in pairs))
        self.assertEqual([], missing)
        self.assertEqual(sum(p['deltaKfa'] for p in pairs), loo['deltaKfa']['total'])
        self.assertEqual('DETERIORATED', summary['GROSS_ECONOMIC_DIRECTION'])
        self.assertEqual('NOT_ASSESSABLE', summary['COMPLETE_NET_ECONOMIC_DIRECTION'])
        self.assertIsNone(summary['conditionalBreakEvenSettlementCharge'])

    def test_break_even_settlement_charge(self):
        treated = synthetic({'d1': ('80', '3', True), 'd2': None, 'd3': ('-100', '3', True)})
        summary = exp.paired(self.control, treated, 'A3_HOLD')[2]
        self.assertEqual(D(136) / 2, summary['conditionalBreakEvenSettlementCharge'])

    def test_missing_settlement_is_registered_and_never_a_zero(self):
        treated = synthetic({'d1': ('80', '3', True), 'd2': None, 'd3': (None, '3', True)})
        pairs, missing, summary, _ = exp.paired(self.control, treated, 'A3_HOLD')
        self.assertEqual(['d1'], [p['date'] for p in pairs])
        self.assertEqual([('d3', 'OUTCOME_UNASSESSABLE')], [(m['date'], m['status']) for m in missing])
        self.assertEqual(('INCOMPLETE', 'NOT_ASSESSABLE', 'NOT_ASSESSABLE'),
                         (summary['totalsStatus'], summary['GROSS_ECONOMIC_DIRECTION'],
                          summary['KNOWN_FEE_ADJUSTED_DIRECTION']))


class Settlement(unittest.TestCase):
    """CR-A03: a settled call spread in the evidence tool."""

    def row(self, debit):
        gross = (D('1.20') - D(debit)) * 100
        order = dict(order=dict(id=1, action='SELL_LIMIT'), filled={'s': 1, 'l': 1}, costs=D('3.00'))
        return dict(date='d', position=dict(pair=dict(side='BEAR_CALL', shortStrike=D(6025), longStrike=D(6035)),
                                             credit=D('1.20')),
                    finalAccounting=dict(orders=[order]),
                    result=dict(status='COMPLETED', closure=dict(reason='SETTLED_HOLD_COMPARATOR', gross=gross,
                                                                  debit=D(debit), settledExposure={'s': -1, 'l': 1})))

    def test_settlement_charges_stay_unknown_and_complete_net_unavailable(self):
        for spot, debit in (('6024', '0'), ('6027.30', '2.30'), ('6050', '10')):
            got = exp.trade(self.row(debit))
            self.assertEqual(D(debit), exp.terminal_payoff(got, D(spot)))
            self.assertEqual((D(3), 'UNKNOWN', 'UNAVAILABLE'),
                             (got['knownFees'], got['settlementCharges'], got['completeNet']))
            self.assertEqual((D('1.20') - D(debit)) * 100 - 3, got['knownFeeAdjusted'])


class Corrections(unittest.TestCase):
    """OD-RA-5: CR-A11 exit labels, CR-A07 assessability and CR-A08 reproduction instructions."""

    def runs(self, nominal):
        control = synthetic({'d1': ('50', '6', False)})
        control.trades['d1'].update(reason='EXIT_HARVEST')
        treated = synthetic({'d1': ('20', '6', False)})
        treated.trades['d1'].update(reason='EXIT_DEEP_BREAK', trigger='EXIT_DEEP_BREAK')
        check = lambda at, reason: dict(nominal=at, exit=dict(reason=reason, fired=[reason] if reason else []))
        control.decisions = {'d1': [check('11:00:00', 'EXIT_HARVEST')]}
        treated.decisions = {'d1': [check('11:00:00', None), check(nominal, 'EXIT_DEEP_BREAK')]}
        return control, treated

    def test_ordinary_and_late_deep_breaks_are_reported_separately(self):
        for nominal, label in (('13:00:00', 'ordinary deep break'), ('15:45:00', 'ordinary deep break'),
                               ('15:50:00', '15:50 deep break')):
            control, treated = self.runs(nominal)
            matrix = exp.transitions(control, treated, 'A2_NO_HARVEST')
            self.assertEqual([label], [row['outcome'] for row in matrix], nominal)

    def test_assessability_names_the_limitation_of_each_measure(self):
        runs = {'A0_CONTROL': synthetic({'d1': ('50', '6', False), 'd2': ('-200', '3', True)}),
                'A1_NO_R2': synthetic({'d1': ('50', '6', False), 'd2': ('-300', '3', True)})}
        summaries = {'A1_NO_R2': exp.paired(runs['A0_CONTROL'], runs['A1_NO_R2'], 'A1_NO_R2')[2]}
        got = exp.assessability(runs, summaries, 'NOT_ASSESSABLE', 7)
        self.assertEqual(['A0_CONTROL', 'A1_NO_R2'], sorted(got['arms']))
        level = got['arms']['A0_CONTROL']['completeNetLevel']
        self.assertEqual(('NOT_ASSESSABLE', ['UNKNOWN_SETTLEMENT_CHARGES']),
                         (level['status'], level['limitations']))
        for measure in ('counts', 'gross', 'knownFeeAdjusted', 'tradeStatistics', 'exposure',
                        'T1', 'T2', 'T3', 'T4', 'T5'):
            self.assertIn(measure, got['arms']['A0_CONTROL'])
        self.assertIn('NO_CLOSING_FILL_BOUND', got['arms']['A0_CONTROL']['gross']['limitations'])
        self.assertIn('UNKNOWN_SETTLEMENT_CHARGES', got['arms']['A0_CONTROL']['knownFeeAdjusted']['limitations'])
        self.assertEqual(['MISSING_ORIGINAL_JOURNALS'],
                         got['arms']['A0_CONTROL']['journalLevelReproducibility']['limitations'])
        self.assertEqual('NOT_ASSESSABLE', got['arms']['A1_NO_R2']['repeatRunDeterminism']['status'])
        # A1 - A0: the direction is assessable while the level is not.
        self.assertEqual('ASSESSABLE', got['comparisons']['A1_NO_R2']['completeNetDirection']['status'])
        self.assertEqual('NOT_ASSESSABLE', got['arms']['A1_NO_R2']['completeNetLevel']['status'])
        self.assertEqual(7, got['limitationDefinitions']['INPUT_GAPS']['count'])

    def test_reproduction_instructions_name_the_script_where_it_ran(self):
        for folder in ('scripts', 'tools'):
            text = exp.reproduction(Path('x') / folder / 'v002-exp-a-evidence.py')
            self.assertIn(folder + '/v002-exp-a-evidence.py', text)
            self.assertNotIn({'scripts': 'tools', 'tools': 'scripts'}[folder] + '/v002', text)
        for required in ('c409e8a30bff57ce95137f6af53722394e29f946', '25.0.4.1', 'PREFLIGHT', 'CONTROL', ' gate ',
                         'TREATMENTS', '[single-arm]', ' report ', 'A1_NO_R2, A2_NO_HARVEST, A3_HOLD'):
            self.assertIn(required, text)


@unittest.skipUnless((ORIGINAL / 'sessions.jsonl').is_file(), 'original run not present')
class OriginalEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = exp.Run(ORIGINAL)
        # What a faithful control looks like: the same records without a recomputed entry selection.
        cls.replay = copy.copy(cls.original)
        cls.replay.decisions = {date: [dict(d, entry=None) for d in rows]
                                for date, rows in cls.original.decisions.items()}

    def test_a_settled_position_makes_complete_net_unavailable(self):
        got = exp.measures(self.original)
        self.assertEqual(('UNAVAILABLE', 1, 3), (got['completeNet'], got['settled'], got['unfilledAttempts']))

    def test_gate_passes_on_identical_records(self):
        got = exp.gate(self.original, self.replay)
        self.assertEqual('PASS', got['CONTROL_REPLAY_FIDELITY'], got['differences'][:5])
        self.assertEqual(307, got['entryChecksCompared'])

    def test_gate_rejects_a_control_that_reran_entry_selection(self):
        got = exp.gate(self.original, self.original)
        self.assertEqual(('FAIL', 307), (got['CONTROL_REPLAY_FIDELITY'], got['differenceCount']))

    def test_gate_fails_on_one_changed_value(self):
        for path in (('result', 'closure', 'gross'), ('finalAccounting', 'signedProceeds')):
            changed = copy.copy(self.replay)
            changed.sessions = dict(self.replay.sessions)
            date = '2026-04-01'
            row = copy.deepcopy(changed.sessions[date])
            node = row
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] += D('0.000000000000001')
            changed.sessions[date] = row
            self.assertEqual('FAIL', exp.gate(self.original, changed)['CONTROL_REPLAY_FIDELITY'], path)

    def test_gate_compares_receipts_causes_and_configuration(self):
        def fee(row):
            row['finalAccounting']['feeReceipts'][0]['fee']['available'] += 'x'

        def cause(row):
            row['finalAccounting']['directCause']['clock'] += 'x'

        def receipts(row):
            row['finalAccounting']['receiptSequences'].append(1)

        def configuration(row):
            row['result']['binding']['configuration']['adversePointsPerLeg'] += 1

        for change in (fee, cause, receipts, configuration):
            changed = copy.copy(self.replay)
            changed.sessions = dict(self.replay.sessions)
            row = copy.deepcopy(changed.sessions['2026-04-06'])
            change(row)
            changed.sessions['2026-04-06'] = row
            got = exp.gate(self.original, changed)
            self.assertEqual(1, got['differenceCount'], change.__name__)
            self.assertEqual('FAIL', got['CONTROL_REPLAY_FIDELITY'])

    def test_run_identifiers_are_the_only_permitted_session_changes(self):
        changed = copy.copy(self.replay)
        changed.sessions = dict(self.replay.sessions)
        row = copy.deepcopy(changed.sessions['2026-04-06'])
        row['runId'] = row['result']['binding']['runId'] = 'other'
        row['result']['binding']['identity']['implementation'] = 'other'
        changed.sessions['2026-04-06'] = row
        self.assertEqual('PASS', exp.gate(self.original, changed)['CONTROL_REPLAY_FIDELITY'])

    def test_every_mandatory_field_is_retained(self):
        self.assertEqual([], [m for m in exp.coverage_matrix(self.original) if m['status'] != 'COVERED'])

    def test_gate_fails_on_a_changed_rule_status(self):
        changed = copy.copy(self.replay)
        changed.decisions = dict(self.replay.decisions)
        rows = copy.deepcopy(changed.decisions['2026-04-01'])
        next(d for d in rows if d['exit'])['exit']['evaluated'][0]['status'] = 'FIRED'
        changed.decisions['2026-04-01'] = rows
        self.assertEqual('FAIL', exp.gate(self.original, changed)['CONTROL_REPLAY_FIDELITY'])

    def test_invariance_rejects_an_arm_that_did_not_suppress(self):
        spots = {d: D(0) for d in self.original.sessions}
        got = exp.invariance(self.original, self.original, 'A2_NO_HARVEST', spots)
        self.assertEqual('FAIL', got['status'])
        # Every finding is about the rule that should have been suppressed: its status or its co-trigger entry.
        self.assertEqual([], [v for v in got['violations'] if not (
            v['category'] == 'B' and v['field'].endswith('.H') or v['category'] == 'C' and '.fired' in v['field'])][:5])


if __name__ == '__main__':
    unittest.main()
