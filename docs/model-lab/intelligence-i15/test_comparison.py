import dataclasses as dc
import unittest
from comparison import Identity, Plan, compare, bb_marginal, reconcile, COMPONENTS, Player, Move, financing_pairs

I = Identity('toy','s','f','c','r','synthetic',15,.9,2)
P = Plan(I,(1,2),((10,20),(10,20)),(0,0),2,1)


class Comparisons(unittest.TestCase):
    def test_signed_delta(self):
        a=dc.replace(P,gross=((11,21),(12,22)),first_count=1,ft_next=2)
        r=compare(P,a,True)
        self.assertAlmostEqual(r['delta']['N'],3)
        self.assertAlmostEqual(r['delta']['J'],2.8)
        self.assertTrue(r['ft_option'])
        self.assertEqual(r['ft_delta'],1)
    def test_cost_not_discounted(self):
        a=dc.replace(P,paid=(0,1))
        self.assertEqual(compare(P,a)['delta'],{'N':-4,'W':-4,'J':-5})
    def test_close_ft(self):
        a=dc.replace(P,first_count=1,ft_next=2,gross=((9,20),(10,20)))
        r=compare(P,a,True)
        self.assertEqual(r['delta']['J'],-.5)
        self.assertTrue(r['close_transfer'])
        self.assertTrue(r['ft_option'])
    def test_chip_tie(self):
        r=compare(P,dc.replace(P,bb=0),True)
        self.assertTrue(r['chip_near_tie'])
        self.assertFalse(r['ft_option'])
    def test_fh_state(self):
        fh=dc.replace(P,fh=0,first_count=0,ft_next=2)
        fh.vectors()
        for a in (dc.replace(fh,ft_next=3),dc.replace(fh,first_count=1),dc.replace(fh,bb=0)):
            with self.assertRaises(ValueError): a.vectors()
    def test_context_and_draws(self):
        for a in (dc.replace(P,identity=dc.replace(I,scope='other')),dc.replace(P,identity=dc.replace(I,rho=.6)),dc.replace(P,draw_ids=(2,1)),dc.replace(P,gross=((10,20),),paid=(0,))):
            with self.assertRaises(ValueError): compare(P,a)
    def test_invalid_plan(self):
        for a in (dc.replace(P,draw_ids=(1,1)),dc.replace(P,gross=((float('nan'),20),(10,20))),dc.replace(P,paid=(1,0)),dc.replace(P,ft_next=2),dc.replace(P,bb=2),dc.replace(P,first_count=-1)):
            with self.assertRaises(ValueError): a.vectors()
    def test_mc_only(self):
        p=dc.replace(P,draw_ids=(1,2,3,4),gross=((0,0,0,0),),paid=(0,))
        a=dc.replace(p,gross=((-1,0,1,2),))
        r=compare(p,a,True)
        self.assertEqual(r['delta']['J'],.5)
        self.assertAlmostEqual(r['mc_interval'][1],.5+1.96*(5/3)**.5/2)
        self.assertIsNone(compare(p,a)['mc_interval'])
    def test_single_draw(self):
        p=dc.replace(P,draw_ids=(1,),gross=((1,),(2,)))
        self.assertEqual(compare(p,p,True)['uncertainty'],'DESCRIPTIVE')
    def test_bb(self):
        self.assertEqual(bb_marginal((6,2),(6,0),(1,2),(1,2)),1)
        self.assertEqual(bb_marginal((-2,-2),(0,0),(1,2),(1,2)),-2)
        with self.assertRaises(ValueError): bb_marginal((1,),(0,),(1,),(2,))
    def test_ledger(self):
        ledger=dict.fromkeys(COMPONENTS,0); ledger['appearance']=2; ledger['deductions']=-1
        self.assertEqual(reconcile(1,ledger)['status'],'RECONCILED')
        self.assertEqual(reconcile(2,ledger)['status'],'MISMATCH')
        del ledger['bonus']
        self.assertEqual(reconcile(2,ledger),{'status':'PARTIAL','known_sum':1,'unexplained_residual':1,'missing':('bonus',)})
    def test_invalid_ledger(self):
        for ledger in ({'bonus':float('nan')},{'invented':1}):
            with self.assertRaises(ValueError): reconcile(1,ledger)


def roster():
    pos=['GK']*2+['DEF']*5+['MID']*5+['FWD']*3
    return [Player(i+1,p,str(i//3),50) for i,p in enumerate(pos)]


class Financing(unittest.TestCase):
    def moves(self):
        return [Move(3,Player(30,'DEF','x',40),-1),Move(8,Player(31,'MID','y',60),4)]
    def test_negative_leg(self):
        r=financing_pairs(roster(),self.moves(),0,2)
        self.assertEqual(r,({'pair':((3,30),(8,31)),'bank_after':0,'proxy_gain':3,'proxy_J':3},))
        self.assertEqual(financing_pairs(roster(),self.moves(),0,1)[0]['proxy_J'],-2)
    def test_club_limit(self):
        m=self.moves(); m[1]=Move(8,Player(31,'MID','0',60),4)
        # Sale of player 3 opens a slot in club 0.
        self.assertEqual(len(financing_pairs(roster(),m,0,2)),1)
        m[1]=Move(8,Player(31,'MID','3',60),4)
        self.assertFalse(financing_pairs(roster(),m,0,2))
    def test_insufficient_finance(self):
        m=self.moves(); m[1]=Move(8,Player(31,'MID','y',61),4)
        self.assertFalse(financing_pairs(roster(),m,0,2))
    def test_already_affordable(self):
        self.assertFalse(financing_pairs(roster(),self.moves(),10,2))
    def test_bad_inputs(self):
        for b,f in ((-1,2),(0,6),(0,True)):
            with self.assertRaises(ValueError): financing_pairs(roster(),self.moves(),b,f)
        for m in ([Move(3,Player(31,'MID','y',60),4)],self.moves()*2):
            with self.assertRaises(ValueError): financing_pairs(roster(),m,0,2)
    def test_ties(self):
        m=self.moves()+[Move(8,Player(29,'MID','y',60),4)]
        r=financing_pairs(roster(),m,0,2)
        self.assertEqual([x['pair'][1][1] for x in r],[29,31])

if __name__=='__main__': unittest.main()
