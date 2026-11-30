import unittest
from experiment_uncertainty import intervals


def data(n=12, metric='mae', delta=1):
    return [{'key':('S',str(i),'F','P','points','points','player_fixture','L',metric),
             'reference':2,'working':2+delta,'delta':delta,'reason':None} for i in range(n)]


def run(p, n=12, **kwargs):
    opt = dict(metric='mae',origin_order=[str(i) for i in range(n)],block=3,seed=7,minimum_coverage=1,draws=1000)
    opt.update(kwargs)
    return intervals(p, **opt)


class UncertaintyTests(unittest.TestCase):
    def test_constant_paired_delta(self):
        r = run({'A':data()})
        self.assertEqual(r['intervals']['A'],{'delta':1,'lower':1,'upper':1})

    def test_noop(self):
        self.assertEqual(run({'A':data(delta=0)})['intervals']['A']['upper'],0)

    def test_repeat_and_shared_blocks(self):
        x=data()
        for i,r in enumerate(x): r.update(working=2+i,delta=i)
        p={'A':x,'B':x[::-1]}
        r=run(p)
        self.assertEqual(r,run(p))
        self.assertEqual(r['intervals']['A'],r['intervals']['B'])
        self.assertLess(r['intervals']['A']['lower'],r['intervals']['A']['upper'])

    def test_coverage_per_origin(self):
        x=data(); x[-1].update(working=None,delta=None,reason='missing')
        r=run({'A':x},minimum_coverage=.8)
        self.assertEqual(r['status'],'insufficient_coverage')
        self.assertEqual(r['intervals'],{})

    def test_few_origins(self):
        self.assertEqual(run({'A':data(8)},n=8)['status'],'insufficient_origins')
        self.assertEqual(run({'A':data()},block=6)['status'],'insufficient_origins')

    def test_origin_population(self):
        with self.assertRaises(ValueError): run({'A':data()},origin_order=['1'])
        with self.assertRaises(ValueError): run({'A':data()},origin_order=['1','1'])

    def test_rmse(self):
        r=run({'A':data(metric='mse',delta=2)},metric='rmse',aggregation='micro')
        self.assertAlmostEqual(r['intervals']['A']['lower'],2-2**.5)

    def test_invalid_budget(self):
        for opt in ({'draws':5},{'alpha':True},{'block':0},{'minimum_coverage':0}):
            with self.assertRaises(ValueError): run({'A':data()},**opt)

if __name__ == '__main__': unittest.main()
