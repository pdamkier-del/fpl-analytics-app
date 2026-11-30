import math
import unittest
from weight_expression import compile_weights


def c(v): return {'op': 'const', 'value': v}
def s(n): return {'op': 'symbol', 'name': n}
def f(op, *args): return {'op': op, 'args': list(args)}


class WeightExpressionTests(unittest.TestCase):
    def test_reference_weights(self):
        for rho in (.6, .9, 1):
            out = compile_weights(f('pow', s('rho'), s('k')), {'rho': rho})
            for a, b in zip(out['weights'], (rho**k for k in range(6))):
                self.assertAlmostEqual(a, b, places=14)

    def test_blend(self):
        term = lambda tau: f('exp', f('div', f('mul', c(-1), s('k')), s(tau)))
        tree = f('add', f('mul', s('a'), term('t1')), f('mul', f('sub', c(1), s('a')), term('t2')))
        out = compile_weights(tree, {'a': .4, 't1': 2, 't2': 12})
        for k, w in enumerate(out['weights']):
            self.assertAlmostEqual(w, .4*math.exp(-k/2)+.6*math.exp(-k/12), places=14)

    def test_canonical_identity(self):
        tree = f('pow', s('rho'), s('k'))
        a = compile_weights(tree, {'rho': .6})
        b = compile_weights({'args': tree['args'], 'op': 'pow'}, {'rho': .6})
        self.assertEqual(a, b)
        self.assertNotEqual(a['sha256'], compile_weights(tree, {'rho': .9})['sha256'])

    def test_invalid_weights(self):
        for rho in (-.1, 1.1):
            with self.assertRaises(ValueError):
                compile_weights(f('pow', s('rho'), s('k')), {'rho': rho})
        with self.assertRaises(ValueError): compile_weights(c(.5), {})

    def test_invalid_operations(self):
        for tree in (f('exec', c(1)), f('div', c(1), c(0)), f('log', c(0)), f('exp', c(1000)), f('pow', c(-1), c(.5)), f('add', c(1)), {'op': 'const', 'value': 1, 'extra': 0}):
            with self.subTest(tree=tree), self.assertRaises(ValueError): compile_weights(tree, {})

    def test_invalid_symbols(self):
        for tree, params in ((s('x'), {}), (c(1), {'unused': 2}), (s('k'), {'k': 1}), (s('x'), {'x': True}), (s('x'), {'x': float('nan')}), (s('x'), {'x': 10**400})):
            with self.subTest(tree=tree), self.assertRaises(ValueError): compile_weights(tree, params)

    def test_limits(self):
        tree = c(1)
        for _ in range(14): tree = f('mul', tree, c(1))
        with self.assertRaises(ValueError): compile_weights(tree, {})
        cyclic = {'op': 'exp', 'args': []}
        cyclic['args'].append(cyclic)
        with self.assertRaises(ValueError): compile_weights(cyclic, {})
        tree = c(1)
        for _ in range(6): tree = f('mul', tree, tree)
        with self.assertRaises(ValueError): compile_weights(tree, {})


if __name__ == '__main__': unittest.main()
