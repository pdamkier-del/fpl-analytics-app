import copy
import subprocess
import unittest
from experiment_batch import REQUEST, RESULT, attempts, digest, plan

REF, ORIGIN = 'a' * 64, 'b' * 64
FIXTURE = 'live-2026-27-fpl-121'


def make(changes=None):
    return plan(REF, ORIGIN, FIXTURE, [{'kind': 'ts', 'rho': .9}] if changes is None else changes)


class FakeRunner:
    """Test double, not a numerical FPL runner."""
    reference = {'id': REF, 'origin': ORIGIN}

    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail

    def run(self, request, *, timeout):
        self.calls.append((request, timeout))
        if self.fail:
            self.fail(request, len(self.calls))
        body = {'schema': RESULT, 'request': request, 'plan': {'synthetic': True}}
        return {**body, 'id': digest(body)}, {'mock': len(self.calls) > 1}


class BatchTests(unittest.TestCase):
    def test_reference_then_candidates(self):
        p = make([{'kind': 'ts', 'rho': .9}, {'kind': 'ts', 'rho': .6}])
        runner = FakeRunner()
        output = list(attempts(runner, p))
        self.assertEqual([r['status'] for r, _ in output], ['complete'] * 3)
        self.assertEqual([q['intervention']['kind'] for q, _ in runner.calls], ['reference', 'ts', 'ts'])
        self.assertEqual([r['run_id'] for r, _ in output], [v['id'] for _, v in output])
        self.assertTrue(all(q['schema'] == REQUEST and t == 360 for q, t in runner.calls))

    def test_stable_manifest_and_immutable_inputs(self):
        changes = [{'kind': 'ts', 'rho': .9}]
        a = make(changes)
        self.assertEqual(a, make([{'rho': .9, 'kind': 'ts'}]))
        changes[0]['rho'] = .6
        self.assertNotEqual(a['id'], make(changes)['id'])
        self.assertEqual(a['attempts'][1]['request']['intervention']['rho'], .9)

    def test_budget_and_families(self):
        for changes in ([], [{'kind': 'ts', 'rho': .9}] * 12,
                        [{'kind': 'ts', 'rho': .9}] * 2,
                        [{'kind': 'reference'}], [{'kind': 'unapproved'}],
                        [{'kind': 'ts'}, {'kind': 'mm'}]):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                make(changes)

    def test_rejections_and_timeout_recorded(self):
        def fail(req, i):
            if i == 2: raise ValueError('invalid configuration')
            if i == 3: raise subprocess.TimeoutExpired('worker', 1)
            if i == 4: raise RuntimeError('worker failure')
        p = make([{'kind': 'ts', 'rho': x} for x in (.8, .7, .5, .9)])
        output = list(attempts(FakeRunner(fail), p))
        self.assertEqual([r['status'] for r, _ in output], ['complete', 'rejected', 'timeout', 'failed', 'complete'])
        self.assertTrue(all(v is None for _, v in output[1:4]))

    def test_reference_failure_stops(self):
        def fail(req, i): raise RuntimeError('reference failed')
        runner = FakeRunner(fail)
        self.assertEqual(len(list(attempts(runner, make()))), 1)
        self.assertEqual(len(runner.calls), 1)

    def test_cancel_stops(self):
        def fail(req, i):
            if i == 2: raise KeyboardInterrupt()
        runner = FakeRunner(fail)
        output = list(attempts(runner, make([{'kind': 'ts', 'rho': .9}, {'kind': 'ts', 'rho': .6}])))
        self.assertEqual([r['status'] for r, _ in output], ['complete', 'cancelled'])

    def test_modified_manifest_and_wrong_reference_rejected(self):
        p = copy.deepcopy(make())
        p['attempts'][1]['request']['origin'] = 'c' * 64
        p['id'] = digest({k: v for k, v in p.items() if k != 'id'})
        with self.assertRaises(ValueError): list(attempts(FakeRunner(), p))
        runner = FakeRunner()
        runner.reference = {'id': 'c' * 64, 'origin': ORIGIN}
        with self.assertRaises(ValueError): list(attempts(runner, make()))
        self.assertFalse(runner.calls)

    def test_result_mismatch_rejected(self):
        runner = FakeRunner()
        runner.run = lambda q, timeout: ({'schema': RESULT, 'id': '0' * 64, 'request': q}, {})
        result = list(attempts(runner, make()))
        self.assertEqual(result[0][0]['status'], 'failed')
        self.assertIsNone(result[0][1])


if __name__ == '__main__': unittest.main()
