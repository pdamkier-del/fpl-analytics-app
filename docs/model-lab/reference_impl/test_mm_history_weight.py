from datetime import datetime, timedelta, timezone
import unittest
import numpy as np
from mm_history_weight import weights, prior_block

CUT = datetime(2026, 11, 25, tzinfo=timezone.utc)
REF = {'kind': 'exponential', 'half_days': 180}
BLEND = {'kind': 'blend', 'a': .4, 'half_fast_days': 30, 'half_slow_days': 180}


def row(i, age, start, duration, **changes):
    t = CUT - timedelta(days=age)
    return dict(season='S', fixture_uuid=str(i), player_uuid='P', team_id=1,
                known_at=t.isoformat(), kickoff_at=(t-timedelta(hours=3)).isoformat(),
                started=start, minutes=duration, role_available=True) | changes


def block(rows, policy=REF):
    return prior_block(rows, cutoff=CUT.isoformat(), season='S', player_uuid='P', team_id=1,
                       normal_p=.6, policy=policy, target_fixture_uuid='target')


class WeightTests(unittest.TestCase):
    def test_exact_reference_weights(self):
        ages = np.array([1., 30., 180., 360.])
        np.testing.assert_array_equal(weights(ages, REF), np.exp2(-ages/180))

    def test_half_life_and_blend(self):
        self.assertEqual(weights([180], REF)[0], .5)
        np.testing.assert_allclose(weights([0, 30, 180], BLEND), .4*np.exp2(-np.array([0,30,180])/30)+.6*np.exp2(-np.array([0,30,180])/180), rtol=0, atol=1e-15)

    def test_reference_formula(self):
        x = block([row(1,180,1,80), row(2,360,0,20), row(3,180,0,0)])
        self.assertEqual(x['history_n'], 1.25)
        self.assertEqual(x['start_n'], .5)
        self.assertEqual(x['cameo_n'], .25)
        self.assertAlmostEqual(x['stable_p'], (8*.6+.5)/(8+1.25))
        self.assertEqual(x['starter_mean'], 80)
        self.assertEqual(x['cameo_mean'], 20)
        self.assertEqual(x['starter_hist'][80], .5)
        self.assertEqual(x['cameo_hist'][20], .25)
        self.assertEqual(len(x['starter_hist']), 91)

    def test_cutoff_and_scope(self):
        original = [row(1,1,1,90)]
        others = [row(2,0,1,90), row(3,-1,1,90), row(4,2,1,80,team_id=2),
                  row(5,2,0,0,role_available=False), row(6,2,1,90,season='other'),
                  row(7,2,1,90,player_uuid='other')]
        self.assertEqual(block(original), block(original+others))

    def test_empty_preserves_prior_and_missing(self):
        x = block([])
        self.assertEqual(x['stable_p'], .6)
        self.assertEqual(x['history_n'], 0)
        self.assertIsNone(x['starter_mean'])
        self.assertIsNone(x['cameo_mean'])
        self.assertEqual(sum(x['starter_hist']), 0)

    def test_order_and_histogram_moments(self):
        rows = [row(1,10,1,90), row(2,50,1,60), row(3,2,0,20), row(4,20,0,10)]
        for policy in (REF, BLEND):
            x = block(rows, policy)
            self.assertEqual(x, block(rows[::-1], policy))
            for tag in ('starter', 'cameo'):
                h = np.array(x[tag+'_hist'])
                self.assertAlmostEqual(x[tag+'_mean'], h@np.arange(91)/h.sum())
        self.assertNotEqual(block(rows), block(rows, BLEND))

    def test_target_and_duplicates(self):
        for rows in ([row('target',-1,1,90)], [row(1,1,1,90)]*2):
            with self.assertRaises(ValueError): block(rows)

    def test_invalid_prior_rows(self):
        for changes in ({'role_available':None}, {'minutes':91}, {'started':True},
                        {'known_at':'2026-11-20T12:00:00'}, {'kickoff_at':'2026-11-30T00:00:00Z'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError): block([row(1,1,1,80,**changes)])

    def test_invalid_policy(self):
        for p in ({'kind':'exponential','half_days':0}, {'kind':'exponential','half_days':True},
                  {'kind':'blend','a':1.1,'half_fast_days':30,'half_slow_days':180},
                  {'kind':'unknown'}, {'kind':'blend','a':.5,'half_fast_days':180,'half_slow_days':30}):
            with self.assertRaises(ValueError): block([], p)
        for ages in ([-1], [float('nan')], [[1]]):
            with self.assertRaises(ValueError): weights(ages, REF)


if __name__ == '__main__': unittest.main()
