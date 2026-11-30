import unittest
from dataclasses import replace
from math_contracts import infer_unit, unit, ONE, Port, Operator, validate_graph


def c(v): return {'op': 'const', 'value': v}
def s(n): return {'op': 'symbol', 'name': n}
def f(op, *args): return {'op': op, 'args': list(args)}


class Units(unittest.TestCase):
    def test_rate_times_exposure(self):
        tree = f('mul', s('rate'), s('mins'))
        self.assertEqual(infer_unit(tree, {'rate': {'goal': 1, 'physical_minute': -1},
                                         'mins': {'physical_minute': 1}}), unit({'goal': 1}))

    def test_dimensionless_exp(self):
        self.assertEqual(infer_unit(f('exp', f('div', s('t'), s('tau'))),
                                   {'t': {'gw': 1}, 'tau': {'gw': 1}}), ONE)

    def test_add_and_sub(self):
        for op in ('add', 'sub'):
            self.assertEqual(infer_unit(f(op, s('a'), s('b')), {'a': {'fpl_point': 1}, 'b': {'fpl_point': 1}}),
                             unit({'fpl_point': 1}))
            with self.assertRaises(ValueError):
                infer_unit(f(op, s('a'), s('b')), {'a': {'physical_minute': 1}, 'b': {'official_minute': 1}})

    def test_power(self):
        self.assertEqual(infer_unit(f('pow', s('x'), c(2)), {'x': {'fpl_point': 1}}), unit({'fpl_point': 2}))
        for exponent in (c(.5), s('k')):
            with self.assertRaises(ValueError):
                infer_unit(f('pow', s('x'), exponent), {'x': {'fpl_point': 1}, 'k': {}})

    def test_reject_dimensioned_transcendental(self):
        for op in ('exp', 'log'):
            with self.assertRaises(ValueError): infer_unit(f(op, s('t')), {'t': {'gw': 1}})

    def test_invalid_units_symbols_and_ops(self):
        for tree, symbols in [(s('x'), {}), (s('x'), {'x': {'unknown': 1}}),
                              (s('x'), {'x': {'goal': True}}), (f('exec', c(1)), {}),
                              (c(True), {}), (c(float('inf')), {}), (c(10**400), {}),
                              (f('mul', c(1)), {})]:
            with self.subTest(tree=tree), self.assertRaises(ValueError): infer_unit(tree, symbols)

    def test_limits(self):
        tree = c(1)
        for _ in range(14): tree = f('mul', tree, c(1))
        with self.assertRaises(ValueError): infer_unit(tree, {})
        cyclic = f('exp', c(1)); cyclic['args'][0] = cyclic
        with self.assertRaises(ValueError): infer_unit(cyclic, {})


class Graph(unittest.TestCase):
    def setUp(self):
        self.p = Port('samples', 'physical_minute', 'integer', ('player','draw'),
                      ('origin','fixture','player'), 'physical', 'shared400')
        self.ports = {'sample': self.p, 'label': self.p}
        self.ops = {'pass@1': Operator((('x','sample'),), 'sample', 'forecast'),
                    'score@1': Operator((('x','sample'),), 'sample', 'evaluation')}
        self.ext = {'raw': ('sample','forecast'), 'actual': ('label','evaluation')}

    def check(self, nodes): return validate_graph(nodes, self.ext, self.ops, self.ports)
    def node(self, source, op='pass@1'): return {'operator': op, 'inputs': {'x': source}}

    def test_order_and_evaluation(self):
        self.assertEqual(self.check({'b': self.node('a'), 'c': self.node('b','score@1'), 'a': self.node('raw')}), ('a','b','c'))

    def test_cycle(self):
        for nodes in ({'a': self.node('a')}, {'a': self.node('b'), 'b': self.node('a')}):
            with self.assertRaisesRegex(ValueError, 'cycle'): self.check(nodes)

    def test_unknown_missing_duplicate(self):
        for nodes in ({'a': self.node('missing')}, {'a': self.node('raw','pass@2')},
                      {'raw': self.node('raw')}, {'a': {'operator':'pass@1','inputs':{}}}):
            with self.assertRaises(ValueError): self.check(nodes)

    def test_semantic_port_mismatch(self):
        for change in ({'unit':'official_minute'}, {'axes':('draw','player')}, {'identity':('player',)},
                       {'clock':'official'}, {'scenario':'independent400'}, {'dtype':'real'}, {'kind':'mean'}):
            self.ports['other'] = replace(self.p, **change)
            self.ext['other'] = ('other','forecast')
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'Incompatible'):
                self.check({'a': self.node('other')})

    def test_outcome_leakage(self):
        for nodes in ({'a': self.node('actual')}, {'a': self.node('raw','score@1'), 'b': self.node('a')}):
            with self.assertRaisesRegex(ValueError, 'Evaluation label'): self.check(nodes)


if __name__ == '__main__': unittest.main()
