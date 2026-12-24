import importlib.util
from pathlib import Path
import unittest
from datetime import datetime
spec=importlib.util.spec_from_file_location("ec",Path(__file__).with_name("v002-final-completion.py"))
ec=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ec)

class CompletionTest(unittest.TestCase):
    def test_rank_before_cap(self):
        items=[{"pair":{"shortStrike":90,"longStrike":80},"mark":{"points":1.2}},
               {"pair":{"shortStrike":85,"longStrike":75},"mark":{"points":1.6}}]
        self.assertEqual(ec.rank(items,"BULL_PUT",100)[0],items[1])
        items[0]["mark"]=None
        self.assertIsNone(ec.rank(items,"BULL_PUT",100)[0])
    def test_side_precedence(self):
        a={"state":"QUIET","buffer":1.0}; b={"state":"DEFICIT","buffer":0.0}
        self.assertEqual(ec.choose_side([a,b])[0],b)
        b["state"]="QUIET"; b["buffer"]=.8
        self.assertIsNone(ec.choose_side([a,b])[0])
    def test_prefix_tie_and_cutoff(self):
        rows=[dict(slot=i,status="VALID",close=c,end=f"2026-01-01T10:{i*5:02d}:00+00:00",available=f"2026-01-01T10:{i*5:02d}:30+00:00") for i,c in enumerate([100,104,104,98],1)]
        cut=datetime.fromisoformat("2026-01-01T10:16:00+00:00")
        r=ec.prefix_value(rows,1,3,cut,"BULL_PUT",2)
        self.assertEqual((r["F"],r["q"],r["elapsedSlots"],r["Z_F"]),(104,2,1,0))
        self.assertEqual(ec.prefix_value(rows,1,2,cut,"BULL_PUT",2)["reason"],"ZERO_ELAPSED_SLOT")
        self.assertIsNone(ec.prefix_value(rows[1:],1,3,cut,"BULL_PUT",2))
        r=ec.prefix_value(rows,1,4,cut,"BEAR_CALL",2)
        self.assertEqual(r["reason"],"CURRENT_CLOSE_NOT_VALID")
    def test_sign_and_clock_elapsed(self):
        rows=[dict(slot=i,status="VALID" if i!=2 else "MISSING",close=c,end=f"2026-01-01T10:{i*5:02d}:00+00:00",available=f"2026-01-01T10:{i*5:02d}:30+00:00") for i,c in enumerate([90,None,94],1)]
        r=ec.prefix_value(rows,1,3,datetime.fromisoformat("2026-01-01T10:16:00+00:00"),"BEAR_CALL",2)
        self.assertAlmostEqual(r["Z_F"],2/(2**.5))
        self.assertEqual(r["elapsedSlots"],2)
    def test_tolerance(self):
        self.assertTrue(ec.numerical_match(-0.0,0.0))
        self.assertFalse(ec.numerical_match(1e-15,0))
        self.assertTrue(ec.numerical_match(1+1e-12,1))
        self.assertFalse(ec.numerical_match(1+1e-6,1))

if __name__=="__main__":
    unittest.main()
