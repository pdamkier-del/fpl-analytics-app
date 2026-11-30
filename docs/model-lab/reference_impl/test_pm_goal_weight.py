import math
import unittest
import numpy as np
from pm_goal_weight import goal_weights

MODEL = dict(columns=['np_last_xg','np_recent3_xg'],
             coef=[0.048255999583686746,0.006768952046550309],
             mean=[0.046271948608137194,0.04510900377281558],
             scale=[0.14658130924351098,0.11069358215050797])
ROWS = [dict(fixture_uuid='F1',player_uuid='A',nonpenalty_rate90=.3,np_last_xg=.8,np_recent3_xg=.5),
        dict(fixture_uuid='F1',player_uuid='B',nonpenalty_rate90=.5,np_last_xg=.1,np_recent3_xg=.2),
        dict(fixture_uuid='F1',player_uuid='C',nonpenalty_rate90=0.,np_last_xg=0.,np_recent3_xg=0.)]


def oracle(r, strength, model=MODEL):
    z = sum((r[k]-mu)/sd*b for k,mu,sd,b in zip(model['columns'],model['mean'],model['scale'],model['coef']))
    return max(r['nonpenalty_rate90'],1e-12)*math.exp(max(-4,min(4,strength*z)))


def archived(rows=ROWS,model=MODEL):
    return {(r['fixture_uuid'],r['player_uuid']):oracle(r,1,model) for r in rows}


class GoalWeights(unittest.TestCase):
    def test_reference_exact(self):
        old = archived()
        self.assertEqual(goal_weights(ROWS,MODEL,old),old)
        self.assertIsNot(goal_weights(ROWS,MODEL,old),old)

    def test_response_oracle(self):
        for a in (0,.5,1.5,2):
            out = goal_weights(ROWS,MODEL,archived(),a)
            for r in ROWS:
                self.assertAlmostEqual(out[r['fixture_uuid'],r['player_uuid']],oracle(r,a),places=14)

    def test_zero_strength(self):
        self.assertEqual(goal_weights(ROWS,MODEL,archived(),0),{('F1','A'):.3,('F1','B'):.5,('F1','C'):1e-12})

    def test_clipping(self):
        rows = [dict(ROWS[0],np_last_xg=100.)]
        out = goal_weights(rows,MODEL,archived(rows),2)
        self.assertAlmostEqual(out['F1','A'],.3*math.exp(4))

    def test_order_and_original_immutable(self):
        old=archived(); before=old.copy()
        self.assertEqual(goal_weights(ROWS,MODEL,old,.5),goal_weights(ROWS[::-1],MODEL,old,.5))
        self.assertEqual(old,before)

    def test_reference_mismatch(self):
        old=archived(); old['F1','A']*=1.01
        with self.assertRaises(ValueError): goal_weights(ROWS,MODEL,old,0)

    def test_bad_roster(self):
        for rows in ([],ROWS[:2],ROWS+[ROWS[0]]):
            with self.assertRaises(ValueError): goal_weights(rows,MODEL,archived())

    def test_bad_config(self):
        for a in (-1,3,True,float('nan'),float('inf')):
            with self.assertRaises(ValueError): goal_weights(ROWS,MODEL,archived(),a)
        for m in (dict(MODEL,scale=[0,1]),dict(MODEL,coef=[1]),dict(MODEL,columns=['np_recent3_xg','np_last_xg'])):
            with self.assertRaises(ValueError): goal_weights(ROWS,m,archived())

    def test_bad_rates(self):
        for field,v in [('nonpenalty_rate90',-1),('np_last_xg',float('nan')),('np_recent3_xg',-1)]:
            rows=[dict(ROWS[0],**{field:v}),*ROWS[1:]]
            with self.assertRaises(ValueError): goal_weights(rows,MODEL,archived())


if __name__=='__main__': unittest.main()
