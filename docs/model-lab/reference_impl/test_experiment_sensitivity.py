import unittest
from experiment_sensitivity import score_curve


def rows(ref, work):
    return [{'key': ('S','O','F'+str(i),'P','points','points','player_fixture','L','mae'),
             'reference': r, 'working': w, 'delta': w-r if w is not None else None,
             'reason': None if w is not None else 'missing'}
            for i,(r,w) in enumerate(zip(ref, work, strict=True))]


def run(p, values, **kwargs):
    opts = dict(parameter='strength', reference_value=1, metric='mae', minimum_coverage=.5)
    opts.update(kwargs)
    return score_curve(p, candidate_values=values, **opts)


class SensitivityTests(unittest.TestCase):
    def test_irregular_grid(self):
        p = {'hi':rows([2],[3]),'lo':rows([2],[1])}
        s = run(p, {'hi':3,'lo':.5})
        self.assertEqual([x['value'] for x in s['points']], [.5,1,3])
        self.assertEqual(s['reference_secants'], {'left':2,'right':.5})

    def test_common_cohort(self):
        p = {'A':rows([1,100,1],[2,None,3]),'B':rows([1,100,1],[3,0,None])}
        s = run(p, {'A':0,'B':2},minimum_coverage=.3)
        self.assertEqual(s['summary']['common_n'],1)
        self.assertEqual([x['score'] for x in s['points']], [2,1,3])

    def test_low_coverage(self):
        s = run({'A':rows([1,2],[None,1])},{'A':0},minimum_coverage=.9)
        self.assertEqual(s['status'],'insufficient_coverage')
        self.assertEqual(s['points'],[])
        self.assertEqual(s['secants'],[])

    def test_missing_arm(self):
        with self.assertRaises(ValueError): run({'A':rows([1],[2])},{'A':0,'B':2})

    def test_duplicate_values(self):
        with self.assertRaises(ValueError): run({'A':rows([1],[2])},{'A':1})
        p = {'A':rows([1],[2]),'B':rows([1],[2])}
        with self.assertRaises(ValueError): run(p,{'A':0,'B':0})

    def test_invalid_input(self):
        p = {'A':rows([1],[2])}
        for x in (True,float('nan'),float('inf'),'1'):
            with self.assertRaises(ValueError): run(p,{'A':x})
        for t in (0,1.1,True):
            with self.assertRaises(ValueError): run(p,{'A':0},minimum_coverage=t)

    def test_one_sided(self):
        s = run({'A':rows([1],[2])},{'A':2})
        self.assertEqual(s['reference_secants'],{'right':1})

    def test_empty_common(self):
        s = run({'A':rows([1],[None])},{'A':0})
        self.assertEqual(s['status'],'insufficient_coverage')
        self.assertIsNone(s['summary']['reference'])

    def test_budget(self):
        p = {str(i):rows([1],[2]) for i in range(12)}
        with self.assertRaises(ValueError): run(p,{str(i):i+2 for i in range(12)})

if __name__ == '__main__': unittest.main()
