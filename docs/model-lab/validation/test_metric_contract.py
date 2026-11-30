"""Independent numerical oracles for the existing pinned scorer, not model tests."""
import importlib.util
import math
import os
import unittest
from pathlib import Path

path = Path(os.environ['FPL_METRICS_FILE'])
spec = importlib.util.spec_from_file_location('reference_metrics', path)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class MetricContract(unittest.TestCase):
    def test_bernoulli(self):
        for p, y in [(0.8, 1), (0.25, 0), (0.5, 1)]:
            with self.subTest(p=p, y=y):
                s = m.bernoulli(p, y)
                self.assertAlmostEqual(s['brier'], (p-y)**2)
                self.assertAlmostEqual(s['log_loss'], -math.log(p if y else 1-p))

    def test_boundary(self):
        self.assertEqual(m.bernoulli(0, 1)['brier'], 1)
        self.assertEqual(m.bernoulli(1, 1)['brier'], 0)
        self.assertAlmostEqual(m.bernoulli(0, 1)['log_loss'], -math.log(1e-6))
        self.assertAlmostEqual(m.bernoulli(1, 0)['log_loss'], -math.log(1e-6), places=8)

    def test_invalid_probability(self):
        for p in [True, -0.01, 1.01, float('nan'), float('inf'), '0.5']:
            with self.subTest(p=p), self.assertRaises(ValueError):
                m.bernoulli(p, 1)
        with self.assertRaises(ValueError):
            m.bernoulli(.5, 2)

    def test_crps_quadratic_oracle(self):
        for x, y in [([0, 2], 1), ([0, 0, 4, 8], 4), ([-2, 0, 5], -1), ([3, 3], 3)]:
            with self.subTest(x=x, y=y):
                n = len(x)
                oracle = sum(abs(v-y) for v in x)/n - sum(abs(a-b) for a in x for b in x)/(2*n*n)
                self.assertAlmostEqual(m.crps(x, y), oracle)
                self.assertAlmostEqual(m.crps(x[::-1], y), oracle)

    def test_crps_invalid(self):
        for x, y in [([], 0), ([1], 0), ([1, float('nan')], 0), ([1, 2], float('inf'))]:
            with self.subTest(x=x, y=y), self.assertRaises(ValueError):
                m.crps(x, y)

    def test_error_summary(self):
        s = m.error_summary([(3, 1), (1, 2)])
        self.assertEqual(s['n'], 2)
        self.assertAlmostEqual(s['mae'], 1.5)
        self.assertAlmostEqual(s['bias'], .5)
        self.assertAlmostEqual(s['rmse'], math.sqrt(2.5))
        self.assertIsNone(m.error_summary([])['mae'])

    def test_calibration(self):
        bins = m.calibration([(0, 0), (.1, 1), (.19, 0), (1, 1)])
        self.assertEqual(sum(b['count'] for b in bins), 4)
        self.assertEqual(bins[0]['count'], 1)
        self.assertEqual(bins[1]['count'], 2)
        self.assertAlmostEqual(bins[1]['predicted_mean'], .145)
        self.assertAlmostEqual(bins[1]['observed_mean'], .5)
        self.assertEqual(bins[9]['count'], 1)
        self.assertIsNone(bins[2]['observed_mean'])

    def test_empirical_law(self):
        s = m.law_summary([0, 2, 5, 10], 5, 'synthetic')
        self.assertEqual(s['haul']['5']['p'], .5)
        self.assertEqual(s['haul']['5']['y'], 1)
        self.assertAlmostEqual(s['haul']['5']['brier'], .25)
        self.assertTrue(.5 <= s['randomized_pit'] <= .75)
        self.assertEqual(s, m.law_summary([0, 2, 5, 10], 5, 'synthetic'))

    def test_inference_gate(self):
        self.assertEqual(m.block_intervals([0.]*11, 120, locked=True)['status'], 'not_inferential')
        self.assertEqual(m.block_intervals([0.]*12, 119, locked=True)['status'], 'not_inferential')
        self.assertEqual(m.block_intervals([0.]*12, 120, locked=False)['status'], 'not_inferential')
        s = m.block_intervals([0.]*12, 120, locked=True)
        self.assertEqual(s['status'], 'final_descriptive_bootstrap')
        for b in s['blocks'].values():
            self.assertEqual(b['ci95'], [0., 0.])


if __name__ == '__main__':
    unittest.main()
