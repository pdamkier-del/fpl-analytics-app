from dataclasses import dataclass
from types import SimpleNamespace as NS
import unittest
from ts_weight_adapter import plan_weighted


@dataclass(frozen=True)
class Config:
    weights: tuple = (1., .6, .36, .216, .1296, .07776)
    candidate_backend: str = 'fast_local'
    discount_transfer_costs: bool = False
    hit_uncertainty_buffer: float = 1.
    free_hit_gw: int | None = None


class Planner:
    def __init__(self):
        self.trace = []
    def _prepare_local_candidates(self, meta, origin, gws, weights, top):
        self.trace.append(('prepare', tuple(gws), tuple(weights)))
    def _fast_local_candidate_squads(self, state, meta, origin, gws, weights, *settings):
        self.trace.append(('generate', tuple(gws), tuple(weights)))
    def plan_transfer_path(self, state, meta, origin, gw, config):
        gws = tuple(origin.gw.unique())
        w = config.weights[:len(gws)]
        actions = []
        for i, g in enumerate(gws):
            self._prepare_local_candidates(meta, origin, gws[i:], w[i:], 18)
            self._fast_local_candidate_squads(state, meta, origin, gws[i:], w[i:], 5)
            actions.append(NS(gw=g, transfers=2, free_transfers_before=1,
                              free_transfers_after=1, official_hit_points=4,
                              uncertainty_penalty=1, projected_manager_score=40.))
        return NS(horizon_gws=gws, weights=w, path=actions,
                  objective=sum(x*40-5 for x in w))


class AdapterTests(unittest.TestCase):
    def run_case(self, gw=13, weights=None, planner=None, config=None, horizon=None):
        planner = Planner() if planner is None else planner
        horizon = tuple(range(gw, min(gw+6, 39))) if horizon is None else horizon
        origin = NS(gw=NS(unique=lambda: horizon))
        return plan_weighted(planner, None, None, origin, gw, config or Config(),
                             weights if weights is not None else tuple(.9**k for k in range(6)), horizon)

    def test_fixed_shortlist_and_objective(self):
        p = Planner()
        w = (1., .8, .7, .6, .5, .4)
        r = self.run_case(weights=w, planner=p)
        self.assertEqual(r.weights, w)
        self.assertAlmostEqual(r.objective, 40*sum(w)-30)
        for _, gws, weights in p.trace:
            self.assertEqual(weights, Config().weights[gws[0]-13:])

    def test_reference_and_candidate(self):
        for rho in (.6, .9):
            w = tuple(rho**k for k in range(6))
            self.assertEqual(self.run_case(weights=w).weights, w)

    def test_short_horizon(self):
        self.assertEqual(self.run_case(gw=37).horizon_gws, (37, 38))

    def test_invalid_inputs(self):
        for w in ([1., .6], [1., .6, .8, .4, .3, .2], [1., .6, float('nan'), .4, .3, .2],
                  [True, .6, .5, .4, .3, .2]):
            with self.assertRaises(ValueError): self.run_case(weights=w)
        for cfg in (Config(discount_transfer_costs=True), Config(free_hit_gw=13),
                    Config(hit_uncertainty_buffer=2.)):
            with self.assertRaises(ValueError): self.run_case(config=cfg)
        with self.assertRaises(ValueError): self.run_case(horizon=(13, 15, 16, 17, 18))

    def test_patch_restores_on_error(self):
        p = Planner()
        before = p._prepare_local_candidates
        def fail(*args): raise RuntimeError('worker failure')
        p.plan_transfer_path = fail
        with self.assertRaises(RuntimeError): self.run_case(planner=p)
        self.assertEqual(p._prepare_local_candidates, before)
        self.assertNotIn('_prepare_local_candidates', p.__dict__)
        self.assertNotIn('_fast_local_candidate_squads', p.__dict__)

    def test_invalid_result(self):
        for attr, value in [('objective', 123), ('weights', (1.,)), ('horizon_gws', (13,))]:
            p = Planner(); run = p.plan_transfer_path
            def bad(*args):
                r = run(*args); setattr(r, attr, value); return r
            p.plan_transfer_path = bad
            with self.assertRaises(ValueError): self.run_case(planner=p)

    def test_invalid_cost_and_ft(self):
        for attr in ('official_hit_points', 'uncertainty_penalty', 'free_transfers_after'):
            p = Planner(); run = p.plan_transfer_path
            def bad(*args):
                r = run(*args); setattr(r.path[0], attr, 9); return r
            p.plan_transfer_path = bad
            with self.assertRaises(ValueError): self.run_case(planner=p)


if __name__ == '__main__': unittest.main()
