import importlib.util
import json
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path

spec = importlib.util.spec_from_file_location('comparison', Path(__file__).with_name('v002-vix-q1-comparison.py'))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def session(run_id='a', source='x', credit='1.50'):
    return {'date': '2026-04-01', 'variant': 'E0_H', 'runId': run_id, 'disposition': 'COMPLETED',
            'result': {'binding': {'runId': run_id, 'identity': {'implementation': source}},
                       'sessionRun': {'id': run_id}, 'closure': None, 'status': 'COMPLETED',
                       'accountingStatus': 'NO_TRADE'},
            'position': None, 'finalAccounting': {'orders': [], 'fills': {}, 'entry': None, 'credit': D(credit)}}


def decision(run_id='a', state='OBSERVE', vix='16.0'):
    return {'date': '2026-04-01', 'variant': 'E0_H', 'runId': run_id, 'nominal': '10:00:00', 'lifecycleState': state,
            'currentVix': {'value': D(vix)}, 'sides': {}, 'entry': None, 'exit': None}


class ComparisonTest(unittest.TestCase):
    def test_run_identities_and_source_commit_are_the_only_exclusions(self):
        self.assertEqual([], tool.session_differences(session('a', 'x'), session('b', 'y')))
        self.assertEqual([], tool.decision_differences([decision('a')], [decision('b')]))
        self.assertEqual(['session.finalAccounting.credit'],
                         [p for p, _, _ in tool.session_differences(session(), session(credit='1.51'))])

    def test_numbers_compare_by_exact_value_without_tolerance(self):
        self.assertEqual([], tool.decision_differences([decision(vix='16.0')], [decision(vix='16.00')]))
        self.assertEqual(1, len(tool.decision_differences([decision(vix='16.0')], [decision(vix='16.000000001')])))
        self.assertEqual('decisions.count', tool.decision_differences([decision()], [])[0][0])

    def test_change_flags_report_only_what_differs(self):
        a, b = session(), session()
        self.assertEqual([], tool.change_flags(a, b, [decision()], [decision()]))
        self.assertEqual(['STRATEGY_STATE_CHANGE'],
                         tool.change_flags(a, b, [decision()], [decision(state='DONE_NO_TRADE')]))

    def test_listing_and_mark_changes_name_the_strikes_and_snapshots(self):
        at = '2026-04-06T13:36:00Z'
        rows = list(tool.listing_rows('d', {(at, 'PUT'): [D(5970), D(5975)]}, {(at, 'PUT'): [D(5975), D(5980)]}))
        self.assertEqual(('5970', '5980'), (rows[0]['removed'], rows[0]['added']))
        marks = list(tool.mark_rows('d', {'t1': {('PUT', D(1)): D('2.0')}, 't2': {}},
                                    {'t1': {('PUT', D(1)): D('2.5')}}))
        self.assertEqual(['CHANGED', 'ONLY_ORIGINAL'], [m['snapshot'] for m in marks])
        self.assertEqual(D('0.5'), marks[0]['largestAbsoluteChange'])

    def test_reconciliation_reports_missing_and_incomplete_units(self):
        row = session()
        row['result']['status'] = 'TECHNICALLY_INCOMPLETE'
        report = tool.reconciliation({('2026-04-01', 'E0_H'): row})
        self.assertEqual(3, len(report['missingUnits']))
        self.assertEqual([['2026-04-01', 'E0_H', 'not completed']], report['problems'])

    def test_strike_lists_are_sets_so_their_order_is_not_a_difference(self):
        a, b, c = decision(), decision(), decision()
        a['entry'] = {'listing': {'strikes': [D(5970), D(5975)]}}
        b['entry'] = {'listing': {'strikes': [D(5975), D('5970.0')]}}
        c['entry'] = {'listing': {'strikes': [D(5975), D(5980)]}}
        self.assertEqual([], tool.decision_differences([a], [b]))
        self.assertTrue(tool.decision_differences([a], [c]))
        self.assertTrue(tool.order_sensitive_differs([a], [b]))
        other = {'strikes': [{'short': 2}, {'short': 1}]}
        self.assertEqual(other, tool.canonical(other))

    def test_order_fill_reconciliation_compares_filled_quantities(self):
        row = session()
        row['finalAccounting']['orders'] = [{'order': {'id': 1}, 'filled': {'leg-a': 1, 'leg-b': 1}},
                                            {'order': {'id': 2}, 'filled': {}}]
        row['finalAccounting']['fills'] = {'1': {'orderId': 1, 'quantity': -1}, '2': {'orderId': 1, 'quantity': 1}}
        row['position'] = None
        self.assertEqual([], tool.reconciliation({('2026-04-01', 'E0_H'): row})['problems'])
        del row['finalAccounting']['fills']['2']
        self.assertEqual([['2026-04-01', 'E0_H', 'order fill quantity differs from fills']],
                         tool.reconciliation({('2026-04-01', 'E0_H'): row})['problems'])

    def test_provider_inputs_read_listings_and_marks_from_a_journal(self):
        records = [
            {'ordinal': 1, 'inputType': 'com.tradeevo.strategies.spxv002.ControlledRun$Input', 'input': {
                'projected': {'available': 't0', 'type': 'PUT', 'strikes': [5975, 5970.0], 'series': {}}}},
            {'ordinal': 2, 'inputType': 'com.tradeevo.strategies.spxv002.ControlledRun$Input', 'input': {
                'projected': {'observed': 't1', 'completed': 't2', 'source': 'MODEL', 'pairValues': {}, 'legValues': {
                    json.dumps({'series': {}, 'type': 'PUT', 'strike': 5970}): {'points': 1.25}}}}}]
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / 'runs' / 'r' / 'artifacts'
            folder.mkdir(parents=True)
            (folder / 'v002-journal.json').write_text(json.dumps(records, indent=2, separators=(',', ' : ')), encoding='utf-8')
            listings, marks = tool.provider_inputs(root, 'r')
        self.assertEqual({('t0', 'PUT'): [D(5970), D(5975)]}, listings)
        self.assertEqual({'t1': {('PUT', D(5970)): D('1.25')}}, marks)


if __name__ == '__main__':
    unittest.main()
