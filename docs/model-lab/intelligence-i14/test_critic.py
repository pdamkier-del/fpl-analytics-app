import dataclasses as dc
import unittest
from critic import Context, Player, Finding, critique, propose, paired_mc

C = Context('synthetic-A','state-1','forecast-1','scorer-1','toy',15,.9,100,200,210,True,True,True)
NOW = 120
H = tuple((i,99,90,True) for i in range(5))

def player(pid, pos='DEF', **kwargs):
    return Player(pid,pos,**kwargs)

def flags(out, inc, ctx=C, current=C, now=NOW):
    return critique(ctx,current,now,out,inc)

class CriticTests(unittest.TestCase):
    def test_stable_sale(self):
        a=player(1,fixtures=H,p_play=.95)
        f=flags([a],[player(2)])
        s=next(x for x in f if x.code=='STABLE_SALE')
        self.assertEqual((s.observed,s.forecast,s.request),((450,5),(.95,),('KEEP_PLAYER',1)))
    def test_history_missing(self):
        for h in (H[:4],H[:4]+(None,),H[:4]+(H[0],),H[:4]+((4,101,90,True),)):
            f=flags([player(1,fixtures=h,p_play=.95)],[player(2)])
            self.assertNotIn('STABLE_SALE',[x.code for x in f])
            self.assertIn('HISTORY_INCOMPLETE',[x.code for x in f])
    def test_pplay_unknown(self):
        self.assertNotIn('STABLE_SALE',[x.code for x in flags([player(1,fixtures=H)],[player(2)])])
    def test_defensive(self):
        f=flags([player(1),player(2,'GK')],[player(3),player(4,'GK')])
        self.assertIn(('OFFENSIVE_BUNDLE',),[x.request for x in f])
    def test_not_defensive_only(self):
        f=flags([player(1),player(2),player(3,'MID')],[player(4),player(5),player(6,'MID')])
        self.assertNotIn('DEFENSIVE_CLUSTER',[x.code for x in f])
    def test_role_mismatch(self):
        f=flags([player(1,fixtures=H,fixture_xm=54)],[player(2)])
        self.assertIn('FORECAST_ROLE_MISMATCH',[x.code for x in f])
    def test_missing_component(self):
        f=flags([player(1,components_missing=('BPS',))],[player(2)])
        self.assertEqual(next(x for x in f if x.code=='MISSING_COMPONENT').observed,('BPS',))
    def test_yellow_window(self):
        for v in (False,True):
            f=flags([player(1,yellows=4,yellow_limit=5,yellow_window_verified=v)],[player(2)])
            self.assertEqual('YELLOW_RISK' in [x.code for x in f],v)
    def test_invalid_moves(self):
        for out,inc in (([player(1)],[player(1)]),([player(1)],[player(2,'MID')]),([player(1)],[])):
            with self.assertRaises(ValueError): flags(out,inc)
    def test_context_blocks(self):
        for current,now in ((dc.replace(C,scope='B'),120),(dc.replace(C,state='s2'),120),
                            (dc.replace(C,gw=16),120),(dc.replace(C,season='other'),120),(C,200),(C,99)):
            self.assertEqual(flags([],[],current=current,now=now)[0].code,'STATE_UNVERIFIED')
        for key in ('verified','authorized','approved'):
            ctx=dc.replace(C,**{key:False})
            self.assertEqual(flags([],[],ctx=ctx,current=ctx)[0].code,'STATE_UNVERIFIED')
    def test_deadline_equality(self):
        ctx=dc.replace(C,expiry=250)
        self.assertEqual(flags([],[],ctx=ctx,current=ctx,now=210)[0].code,'STATE_UNVERIFIED')
    def many(self):
        return flags([player(i,fixtures=H,p_play=.9,fixture_xm=50) for i in range(1,5)],
                     [player(i) for i in range(5,9)])
    def test_request_order_dedup(self):
        f=self.many()
        req,pending=propose(C,C,NOW,f,remaining_seconds=100,per_request_seconds=15)
        self.assertEqual([x.constraint for x in req],[('KEEP_PLAYER',1),('OFFENSIVE_BUNDLE',),('KEEP_PLAYER',2)])
        self.assertEqual(pending,(('KEEP_PLAYER',3),('KEEP_PLAYER',4)))
        self.assertEqual(len({x.key for x in req}),3)
    def test_round_budget(self):
        req,pending=propose(C,C,NOW,self.many(),remaining_seconds=20,per_request_seconds=15)
        self.assertEqual(len(req),1)
        req2,_=propose(C,C,NOW,self.many(),previous=req,round_index=1,remaining_seconds=100,per_request_seconds=15)
        self.assertEqual(len(req2),2)
        self.assertFalse(propose(C,C,NOW,self.many(),previous=req+req2,round_index=2,remaining_seconds=100)[0])
    def test_previous_identity(self):
        req,_=propose(C,C,NOW,self.many(),remaining_seconds=100)
        c=dc.replace(C,scope='synthetic-B')
        self.assertEqual(propose(c,c,NOW,self.many(),previous=req,remaining_seconds=100),((),('IDENTITY_MISMATCH',)))
    def test_covered(self):
        req,_=propose(C,C,NOW,self.many(),remaining_seconds=100,per_request_seconds=15,covered=(('KEEP_PLAYER',1),))
        self.assertEqual(req[0].constraint,('KEEP_PLAYER',2))
        self.assertNotIn(('KEEP_PLAYER',1),[x.constraint for x in req])
    def test_blocked_and_unsupported_request(self):
        for f,reason in ((Finding('STATE_UNVERIFIED'), 'BLOCKED'),
                         (Finding('X',request=('RUN_CODE',)), 'UNSUPPORTED_REQUEST')):
            self.assertEqual(propose(C,C,NOW,(f,),remaining_seconds=100),((),(reason,)))
    def test_expiry_budget(self):
        self.assertFalse(propose(C,C,195,self.many(),remaining_seconds=100)[0])
    def test_mc(self):
        d=paired_mc([0]*4,[-1,0,1,2],range(4),range(4),True)
        self.assertEqual(d['status'],'MC_ONLY')
        self.assertAlmostEqual(d['mean'],.5)
        self.assertAlmostEqual(d['se'],(5/3)**.5/2)
        self.assertLess(d['ci'][0],0)
        self.assertGreater(d['ci'][1],0)
    def test_mc_unavailable(self):
        for b,a,ids,jds in (([0],[1],[1],[2]),([0,0],[1,1],[1,1],[1,1]),([0],[float('nan')],[1],[1])):
            self.assertEqual(paired_mc(b,a,ids,jds,True)['status'],'UNAVAILABLE')
    def test_mc_descriptive(self):
        self.assertEqual(paired_mc([0,0],[1,2],[1,2],[1,2],False)['status'],'DESCRIPTIVE')
        self.assertEqual(paired_mc([0],[1],[1],[1],True)['status'],'DESCRIPTIVE')

if __name__=='__main__': unittest.main()
