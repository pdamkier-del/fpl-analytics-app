import numpy as np
import pytest

from fpl_only.forecast import choose_intervals, state_parameters
from fpl_v1_1_model.joint_simulator import MatchSimInput, PlayerSimInput, simulate_match


def test_normal_match_keeps_a_legal_xi_and_team_minutes():
    players=[dict(id=i,element_type=pos) for i,pos in enumerate([1]*2+[2]*8+[3]*9+[4]*6)]
    parameters={p["id"]:(.55,.18,79,18) for p in players}
    parameters[0]=(0,0,90,0)
    rng=np.random.default_rng(42)
    for _ in range(50):
        intervals=choose_intervals(rng,players,parameters,5)
        assert intervals["0"]==(90,90)
        assert sum(a==0 for a,b in intervals.values())==11
        assert sum(b-a for a,b in intervals.values())==990
        for minute in range(90):
            active=[p["element_type"] for p in players if
                    intervals[str(p["id"])][0]<=minute<intervals[str(p["id"])][1]]
            assert len(active)==11 and active.count(1)==1 and active.count(2)>=3


def test_next_round_injury_is_scoped_to_the_origin():
    p=dict(id=1,status="i",chance_of_playing_next_round=0)
    observed={8:{1:dict(starts=1,minutes=90)}}
    assert state_parameters(p,observed,.6,True)[:2]==(0,0)
    assert state_parameters(p,observed,.6,False)[0]>0


def test_existing_pm_accepts_exact_intervals_or_rejects_bad_roster():
    players=(PlayerSimInput("1","H","FWD",1.,0.,90.,0.),)
    fixture=MatchSimInput("H","A",0.,0.,players)
    rng=np.random.default_rng(42)
    result=simulate_match(fixture,rng,minute_intervals={"1":(45,90)})
    assert result["1"].minutes==45 and result["1"].started==0
    with pytest.raises(ValueError,match="exact roster"):
        simulate_match(fixture,rng,minute_intervals={})
