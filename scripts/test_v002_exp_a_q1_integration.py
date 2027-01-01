#!/usr/bin/env python3
"""The G8 builder over directories the Java launcher's stage writers and gate produced from synthetic inputs.

Make the fixture with `-Dtest=ExpAQ1G8GateTest` and `-Dexpaq1.integration=<new dir>`, then run this with
EXPAQ1_JAVA_FIXTURE=<that dir>. Skipped when the variable is not set."""
import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location('q1', Path(__file__).with_name('v002-exp-a-q1-population.py'))
q1 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(q1)

FIXTURE = os.environ.get('EXPAQ1_JAVA_FIXTURE')
REUSED, AFFECTED, A1 = '2026-04-09', '2026-04-06', 'A1_NO_R2'
SHAPE = dict(sessions=2, noTrade=0, controlTotals=None, affected=(AFFECTED,))


def producing_manifests(root):
    """Stand-ins for the two historical executions' manifests, with the fields the clock rule reads. The G7
    manifest is the one the Java launcher wrote."""
    (root / 'reference' / 'run-manifest.json').write_text(json.dumps(dict(
        runId=q1.REFERENCE_RUN_ID, sourceCommit=q1.REFERENCE_COMMIT, mode='RUN', variants=['E0_H'],
        authorization='synthetic', configuration={'revision': 'fixture'})))
    (root / 'original' / 'treatments' / 'run-manifest.json').write_text(json.dumps(dict(
        experiment=q1.ORIGINAL_EXPERIMENT, sourceCommit=q1.ORIGINAL_COMMIT, mode='TREATMENTS', arms=list(q1.ARMS),
        engine={'commit': q1.ORIGINAL_COMMIT[:7], 'dirty': False}, configuration={'revision': 'fixture'})))


@unittest.skipUnless(FIXTURE, 'no Java-written fixture: set EXPAQ1_JAVA_FIXTURE')
class JavaWrittenChain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name) / 'fixture'
        shutil.copytree(FIXTURE, cls.root, ignore=shutil.ignore_patterns('archive'))
        producing_manifests(cls.root)
        cls.pins = {n: q1.sha256(p) for n, p in q1.source_files(cls.root / 'reference', cls.root / 'original')}
        cls.status = cls.build(cls.root, Path(cls.temp.name) / 'out')

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    @classmethod
    def build(cls, root, out):
        dirs = [str(root / n) for n in ('G5', 'G6A', 'G6C', 'G7', 'original', 'mapping.json', 'reference', 'gate')]
        return q1.command_build(*dirs, str(root / 'acceptance.json'), q1.sha256(root / 'acceptance.json'), str(out),
                                shape=SHAPE, pins=cls.pins)

    def read(self, name):
        text = (Path(self.temp.name) / 'out' / name).read_text()
        return [json.loads(x) for x in text.splitlines()] if name.endswith('.jsonl') else json.loads(text)

    def test_the_population_is_complete_unique_and_passes(self):
        records = self.read('population.jsonl')
        self.assertEqual(0, self.status, (self.read('accounting.json'), self.read('invariance.json')))
        self.assertEqual(8, len({(r['session'], r['arm']) for r in records}))
        self.assertEqual(8, len({r['runId'] for r in records}))
        self.assertEqual({q1.REFERENCE_LABEL: 2, q1.REUSED_LABEL: 3, q1.REEXECUTED_LABEL: 3},
                         self.read('population-manifest.json')['labelCounts'])
        for arm, gates in self.read('gate-table.json').items():
            self.assertEqual({f'U{n}': 'PASS' for n in range(1, 9)}, gates, arm)

    def test_provenance_status_and_assessability_come_through(self):
        records = {(r['session'], r['arm']): r for r in self.read('population.jsonl')}
        retained = records[REUSED, A1]
        self.assertEqual([q1.REUSED_LABEL, q1.RETAINED_LABEL], retained['provenanceLabels'])
        self.assertEqual(retained['runId'], retained['retainedProvenance']['originalRunId'])
        self.assertEqual(q1.QUALIFIED, records[AFFECTED, A1]['verificationPointers'][0]['status'])
        self.assertEqual('PASS', records[AFFECTED, 'A2_NO_HARVEST']['verificationPointers'][0]['status'])
        self.assertIsNone(records[AFFECTED, A1]['retainedProvenance'])
        self.assertEqual({'FULL_STRATEGY': 2, 'REPLAY_ORIGINAL': 3, 'REPLAY_CORRECTED': 3},
                         self.read('population-manifest.json')['entryClockCounts'])
        arms = self.read('assessability.json')['arms']
        self.assertEqual('NOT_ASSESSABLE', arms[A1]['a1OriginalJournal']['status'])
        for arm, measures in arms.items():
            for name, value in measures.items():
                self.assertTrue(value['status'] == 'ASSESSABLE' or value['reasons'], (arm, name))

    def test_accounting_and_exposure_reconcile(self):
        accounting = self.read('accounting.json')
        self.assertEqual(('PASS', []), (accounting['status'], accounting['failures']))
        self.assertEqual('PASS', accounting['exposureReconciliation']['status'])
        self.assertEqual({'PASS'}, {v['status'] for v in self.read('invariance.json').values()})

    def test_invalid_prerequisite_evidence_publishes_nothing(self):
        def stage_receipt(root):
            (root / 'G6C' / 'receipt.json').unlink()

        def stage_file(root):
            path = root / 'G7' / 'comparisons.jsonl'
            path.write_bytes(path.read_bytes() + b' ')

        def gate(root):
            (root / 'gate' / 'g8-gate-receipt.json').unlink()

        def source(root):
            path = root / 'reference' / 'decisions.jsonl'
            path.write_bytes(path.read_bytes() + b'\n')

        def acceptance(root):
            path = root / 'acceptance.json'
            path.write_bytes(path.read_bytes() + b' ')

        for message, damage in {'G6C has not passed': stage_receipt, 'G7 output changed': stage_file,
                                'no gate receipt': gate, 'checksum of reference': source,
                                'acceptanceSha256|stated by the Coordinator': acceptance}.items():
            with self.subTest(message), tempfile.TemporaryDirectory() as temp:
                root = Path(temp) / 'fixture'
                shutil.copytree(self.root, root, ignore=shutil.ignore_patterns('archive'))
                stated = q1.sha256(root / 'acceptance.json')
                damage(root)
                dirs = [str(root / n) for n in
                        ('G5', 'G6A', 'G6C', 'G7', 'original', 'mapping.json', 'reference', 'gate')]
                with self.assertRaisesRegex(ValueError, message):
                    q1.command_build(*dirs, str(root / 'acceptance.json'), stated, str(Path(temp) / 'out'),
                                     shape=SHAPE, pins=self.pins)
                self.assertFalse((Path(temp) / 'out').exists())


if __name__ == '__main__':
    unittest.main()
