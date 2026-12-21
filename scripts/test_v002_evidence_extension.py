import datetime as dt
import importlib.util
import pathlib
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('extension',pathlib.Path(__file__).with_name('v002-evidence-extension.py'))
ext=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ext)


class EvidenceExtensionTest(unittest.TestCase):
    def test_add_boundaries_and_repeat(self):
        raw=[{'time':'09:30','add':1},{'time':'09:34','add':2},{'time':'09:35','add':3},{'time':'09:39','add':3},{'time':'09:40','add':None},{'time':'09:44','add':4}]
        rows,h1=ext.archive_alignment(raw,1,'EP_H1')
        _,h2=ext.archive_alignment(raw,1,'EP_H2')
        _,h3=ext.archive_alignment(raw,1,'EP_H3')
        self.assertFalse(rows[0]['usable'])
        self.assertEqual(h1[0]['selected']['value'],2)
        self.assertEqual(h1[0]['candidates'][1]['disposition'],'AFTER_SOURCE_CUTOFF')
        self.assertEqual(h1[1]['selected']['value'],3)
        self.assertIsNone(h2[1]['selected'])
        self.assertEqual(h2[1]['repeatExcluded'],1)
        self.assertIsNone(h3[0]['selected'])
        self.assertEqual(h3[1]['selected']['value'],2)
        self.assertEqual(h3[1]['sourceSlot'],1)
        self.assertEqual(h3[1]['selected']['modeledAvailableMinute'],575.5)
        self.assertTrue(rows[4]['null'])

    def test_duplicate_labels_and_no_freshness_assumption(self):
        self.assertEqual(ext.minute('9:10'),550)
        self.assertEqual(ext.minute('09\uff1a00'),540)
        rows,slots=ext.archive_alignment([{'time':'09:34','add':2},{'time':'09:34','add':2},{'time':'09:39','add':2}],1,'EP_H1')
        self.assertEqual(len(rows),3)
        self.assertEqual(slots[0]['contained'],2)
        self.assertEqual(slots[0]['selected']['archiveOrdinal'],1)
        self.assertEqual(slots[1]['selected']['value'],2)

    def test_path_sign_missing_and_intrabar(self):
        anchor=dt.datetime(2026,4,1,19,45,tzinfo=dt.timezone.utc)
        bars=[dict(end=anchor+dt.timedelta(minutes=5*i),close=c,low=l,high=h) for i,c,l,h in [(1,102,99,105),(2,None,None,None),(3,97,95,103)]]
        pcs=ext.path_metrics(bars,anchor,anchor+dt.timedelta(minutes=1),100,'BULL_PUT',30,2,4)
        ccs=ext.path_metrics(bars,anchor,anchor+dt.timedelta(minutes=1),100,'BEAR_CALL',30,2,4)
        self.assertEqual((pcs['closeMAE'],pcs['closeMFE'],pcs['terminalSigned']),(3,2,-3))
        self.assertEqual((ccs['closeMAE'],ccs['closeMFE'],ccs['terminalSigned']),(2,3,3))
        self.assertEqual(pcs['extremeMAE'],5)
        self.assertEqual(pcs['extremeMFE'],3)
        self.assertEqual(pcs['missing'],1)
        self.assertEqual(pcs['extremeExpected'],2)
        self.assertTrue(pcs['truncated'])
        self.assertEqual(pcs['closeMAERuler'],1.5)
        self.assertEqual(pcs['pathStatus'],'INCOMPLETE')

    def test_terminal_and_cushion(self):
        t=dict(side='BULL_PUT',shortStrike='100',spreadWidth='10',entryCredit='1.2')
        self.assertEqual(ext.terminal(t,89),(ext.D(10),ext.D('-880'),'FULL_WIDTH_ITM'))
        self.assertEqual(ext.terminal(t,105),(ext.D(0),ext.D(120),'OTM'))
        t['side']='BEAR_CALL'
        self.assertEqual(ext.terminal(t,105),(ext.D(5),ext.D(-380),'PARTIAL_WIDTH_ITM'))
        self.assertEqual(ext.cushion(99,100,'BEAR_CALL',2),.5)
        self.assertIsNone(ext.cushion(100,100,'BULL_PUT',None))

    def test_recovery_and_hash_preservation(self):
        self.assertEqual(ext.first_recovery([{'close':None,'end':1},{'close':99,'end':2},{'close':100,'end':3}],lambda b:b['close']>=100),3)
        with tempfile.TemporaryDirectory() as temp:
            p=pathlib.Path(temp)/'original'; p.write_bytes(b'unchanged')
            before=ext.digest(p)
            out=pathlib.Path(temp)/'extension'; out.mkdir()
            with self.assertRaises(FileExistsError):out.mkdir()
            self.assertEqual(ext.digest(p),before)


if __name__=='__main__':unittest.main()
