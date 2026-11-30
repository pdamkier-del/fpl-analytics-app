import unittest
from experiment_design import factorial, ablation
from test_experiment_sensitivity import rows


def fac(p, **kwargs):
    opts = dict(a='A', b='B', both='AB', factors=['history','form'], metric='mae', minimum_coverage=.5)
    opts.update(kwargs)
    return factorial(p, **opts)


class DesignTests(unittest.TestCase):
    def test_interaction_reversal(self):
        p = {k:rows([2],[v]) for k,v in [('A',3),('B',3),('AB',1)]}
        c = fac(p)['contrasts']
        self.assertEqual(c['interaction'],-3)
        self.assertEqual(c['joint_change'],-1)
        self.assertEqual(c['a_at_b1'],-2)

    def test_additive(self):
        p = {k:rows([2],[v]) for k,v in [('A',3),('B',4),('AB',5)]}
        self.assertEqual(fac(p)['contrasts']['interaction'],0)

    def test_common_support(self):
        p = {'A':rows([2,100],[3,None]),'B':rows([2,100],[4,0]),'AB':rows([2,100],[5,0])}
        self.assertEqual(fac(p)['summary']['common_n'],1)
        self.assertEqual(fac(p)['contrasts']['interaction'],0)
        self.assertIsNone(fac(p,minimum_coverage=.9)['contrasts'])

    def test_missing_and_duplicate_arms(self):
        p = {'A':rows([2],[3]),'B':rows([2],[4])}
        with self.assertRaises(ValueError): fac(p)
        with self.assertRaises(ValueError): fac(p,both='A')

    def test_bad_factors_threshold(self):
        p = {k:rows([2],[3]) for k in ('A','B','AB')}
        with self.assertRaises(ValueError): fac(p,factors=['x','x'])
        with self.assertRaises(ValueError): fac(p,minimum_coverage=True)

    def test_ablation(self):
        p = {'A':rows([2],[1]),'B':rows([2],[3])}
        s = ablation(p,removed_terms={'A':'form','B':'load'},metric='mae',minimum_coverage=1)
        self.assertEqual(s['contrasts'],{'form':-1,'load':1})

    def test_ablation_reject_duplicate_and_unplanned(self):
        p = {'A':rows([2],[1]),'B':rows([2],[3])}
        for terms in ({'A':'form','B':'form'},{'A':'form'}):
            with self.assertRaises(ValueError): ablation(p,removed_terms=terms,metric='mae',minimum_coverage=1)

    def test_bias_signed(self):
        p = {'A':rows([.1],[.2])}
        p['A'][0]['key'] = (*p['A'][0]['key'][:-1],'bias')
        s = ablation(p,removed_terms={'A':'form'},metric='bias',minimum_coverage=1)
        self.assertAlmostEqual(s['contrasts']['form'],.1)

if __name__ == '__main__': unittest.main()
