import unittest
from experiment_compare import summarize


def rows(ref, work, metric='brier'):
    return [{'key': ('S', 'O1' if i < 3 else 'O2', 'F'+str(i), 'P', 'start', 'probability', 'player_fixture', 'L1', metric),
             'reference': r, 'working': w, 'delta': w-r if r is not None and w is not None else None,
             'reason': None if r is not None and w is not None else 'unmatched_or_missing'}
            for i,(r,w) in enumerate(zip(ref,work,strict=True))]


class ExperimentCompare(unittest.TestCase):
    def test_micro_macro_reversal(self):
        p = {'A':rows([.1]*4,[.05,.05,.05,.2])}
        self.assertAlmostEqual(summarize(p,metric='brier')['candidates']['A']['delta'],-.0125)
        self.assertAlmostEqual(summarize(p,metric='brier',aggregation='macro_origin')['candidates']['A']['delta'],.025)

    def test_common_across_all(self):
        p = {'A':rows([.1]*4,[.05,.05,None,.2]), 'B':rows([.1]*4,[.2,None,.1,.1])}
        s = summarize(p,metric='brier')
        self.assertEqual(s['common_n'],2)
        self.assertEqual(s['coverage'],.5)
        self.assertEqual(s['candidates']['A']['pairwise_n'],3)
        self.assertAlmostEqual(s['candidates']['A']['score'],.125)
        self.assertAlmostEqual(s['candidates']['B']['score'],.15)

    def test_rmse(self):
        p = {'A':rows([1,4,9,16],[4,4,4,4],'mse')}
        s = summarize(p,metric='rmse')
        self.assertAlmostEqual(s['reference'],7.5**.5)
        self.assertEqual(s['candidates']['A']['score'],2)

    def test_missing_empty(self):
        p = {'A':rows([None,.1],[.2,None])}
        s = summarize(p,metric='brier')
        self.assertIsNone(s['reference'])
        self.assertIsNone(s['candidates']['A']['delta'])
        self.assertEqual(s['reference_missing'],1)
        self.assertEqual(s['coverage'],0)

    def test_reference_mismatch(self):
        p = {'A':rows([.1],[.2]),'B':rows([.2],[.2])}
        with self.assertRaises(ValueError): summarize(p,metric='brier')

    def test_duplicate_and_scope(self):
        r = rows([.1,.2],[.2,.3])
        with self.assertRaises(ValueError): summarize({'A':r+[r[0]]},metric='brier')
        r[1]['key'] = (*r[1]['key'][:7], 'L2','brier')
        with self.assertRaises(ValueError): summarize({'A':r},metric='brier')

    def test_invalid_loss_and_delta(self):
        for v in (float('nan'),-1,True):
            r = rows([.1],[.2]); r[0]['working']=v
            with self.assertRaises(ValueError): summarize({'A':r},metric='brier')
        r = rows([.1],[.2]); r[0]['delta']=0
        with self.assertRaises(ValueError): summarize({'A':r},metric='brier')

    def test_signed_bias_and_order(self):
        r = rows([-.1,.1],[-.2,.1],'bias')
        s = summarize({'A':r},metric='bias')
        self.assertAlmostEqual(s['candidates']['A']['delta'],-.05)
        self.assertEqual(s,summarize({'A':r[::-1]},metric='bias'))


if __name__ == '__main__': unittest.main()
