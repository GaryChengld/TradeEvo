import importlib.util
from pathlib import Path
import unittest
from decimal import Decimal

spec = importlib.util.spec_from_file_location('quant', Path(__file__).with_name('v002-quantitative-analysis.py'))
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)

class QuantitativeTests(unittest.TestCase):
    def test_unique(self):
        with self.assertRaises(ValueError): q.index([{'id':'a'},{'id':'a'}],['id'])
    def test_missing(self):
        self.assertIsNone(q.num('')); self.assertEqual(q.stats([None,1,3])['mean'],2)
        self.assertEqual(q.stats([None])['n'],0)
    def test_denominator(self):
        rows=[{'pathStatus':s,'closeMAERuler':v,'date':'d'} for s,v in [('COMPLETE','2'),('COMPLETE','0'),('INCOMPLETE','0'),('REFERENCE_UNAVAILABLE','')]]
        self.assertEqual(q.event_summary(rows)['denominator'],2); self.assertEqual(q.event_summary(rows)['rate'],.5)
    def test_boundaries(self):
        self.assertEqual(q.band(.4),'<=0.40'); self.assertEqual(q.band(.7),'(0.40,0.70]'); self.assertEqual(q.band(.70001),'>0.70')
    def test_cushion(self):
        self.assertEqual(q.ext.cushion(110,100,'BULL_PUT',20),.5); self.assertEqual(q.ext.cushion(90,100,'BEAR_CALL',20),.5)
        self.assertIsNone(q.ext.sigma(100,20,78)); self.assertGreater(q.ext.cushion(110,100,'BULL_PUT',10),.5)
    def test_payoff(self):
        row={'spreadWidth':'10','entryCredit':'1.2','shortStrike':'100','officialSettlement':'95','side':'BULL_PUT','terminalIntrinsicDebit':'5','terminalPayoffBeforeFees':'-380'}
        self.assertEqual(q.payoff(row),Decimal('-380'))
    def test_loo(self):
        rows=[dict(runId='a',date='d',gross='4'),dict(runId='b',date='d',gross='-2'),dict(runId='c',date='e',gross='1')]
        self.assertEqual(q.loo(rows,'gross','date')['minimum'],Decimal('1')); self.assertEqual(q.loo(rows,'gross','runId')['minimum'],Decimal('-1'))
    def test_minutes(self):
        self.assertEqual(q.minutes('2026-01-01T15:00:01Z','2026-01-01T15:05:00Z'),299/60)
    def test_add_alignment(self):
        rows=[{'time':'09:34','add':Decimal('16.49')},{'time':'09:35','add':20}]
        _, h1=q.ext.archive_alignment(rows,1,'EP_H1'); _,h3=q.ext.archive_alignment(rows,1,'EP_H3')
        self.assertEqual(h1[0]['selected']['value'],Decimal('16.49')); self.assertEqual(h3[1]['selected']['value'],Decimal('16.49')); self.assertIsNone(h3[0]['selected'])
    def test_create_only(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'a.csv'; q.write_csv(target,[{'x':1}]); b=target.read_bytes()
            with self.assertRaises(FileExistsError): q.write_csv(target,[{'x':2}])
            self.assertEqual(target.read_bytes(),b)

if __name__=='__main__': unittest.main()
