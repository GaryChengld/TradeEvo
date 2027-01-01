import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('addendum',Path(__file__).with_name('v002-quantitative-addendum.py'))
a=importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)

class AddendumTests(unittest.TestCase):
    def test_support(self):
        r=a.support([{'flag':True,'x':'2'},{'flag':False,'x':'1'},{'flag':False,'x':''}],'flag','x')
        self.assertEqual(r['difference'],1); self.assertEqual(r['negative'],1)
        self.assertIsNone(a.support([{'flag':True,'x':'2'}],'flag','x')['difference'])
    def test_correlation(self):
        rows=[dict(x=i,y=i*2,date=str(i),runId=str(i)) for i in range(3)]
        self.assertAlmostEqual(a.corr(rows,'x','y')['pearson'],1)
        for r in rows:r['date']='same'
        self.assertIsNone(a.corr(rows,'x','y')['pearson'])
    def test_bands(self):
        self.assertEqual(a.age_band(10),'<=10'); self.assertEqual(a.age_band(30),'11-30'); self.assertEqual(a.ab(1.5),'(1,1.5]')
    def test_stamp(self):
        self.assertEqual((a.stamp('2026-06-22T14:05:00Z')-a.stamp('2026-06-22T14:01:01Z')).total_seconds(),239)

if __name__=='__main__':unittest.main()
