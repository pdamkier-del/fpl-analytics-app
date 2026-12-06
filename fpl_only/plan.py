"""Private FPL-only plan using the existing TS beam and chip evaluators."""
from argparse import ArgumentParser
from dataclasses import asdict, replace
import json
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from fpl_xpts import transfer_planner as ts
from fpl_xpts.chip_planner import optimize_free_hit_squad
from fpl_xpts.season_replay import OwnedPlayer, ReplayState
from scripts.b_preview_ts import ScenarioScorer
from scripts.run_live_locked_ts import project
from scripts.run_joint_fh_wc_stopping_replay import cfg


class FplOnlyScorer(ScenarioScorer):
    """Reuse scenario scoring after validating the separate FPL-only schema."""
    def __init__(self, forecast):
        if forecast["model"]!="FPL-only experimental MM/PM" or forecast["locked_model_active"]:
            raise ValueError("Wrong forecast variant")
        self.forecast=forecast
        self.players={p["id"]:p for p in forecast["players"]}
        self.weeks={(p["id"],w["gw"]):w for p in self.players.values() for w in p["weeks"]}
        if len(self.weeks) != len(self.players)*len(forecast["gws"]):
            raise ValueError("Incomplete scenarios")
        for w in self.weeks.values():
            if any(len(w["scenarios"][key]) != forecast["draws"] for key in ("minutes","points")):
                raise ValueError("Misaligned scenarios")


def prepare_state(forecast, snapshot, picks, transfers, official_history, ft, bank):
    players={p["id"]:p for p in snapshot["elements"]}
    squad={p["element"] for p in picks["picks"]}
    purchase={r["element_in"]:r["element_in_cost"] for r in sorted(transfers,key=lambda t:t["time"])}
    recorded=picks["entry_history"]
    if recorded["bank"] != bank or recorded["event"] != forecast["gws"][0]-1:
        raise ValueError("Official entry snapshot disagrees with supplied bank or gameweek")
    codes={"wildcard":"wildcard","freehit":"free_hit","bboost":"bench_boost","3xc":"triple_captain"}
    chips={k:[] for k in codes.values()}
    for c in official_history["chips"]:
        chips[codes[c["name"]]].append(c["event"])
    return ReplayState({i:OwnedPlayer(i,purchase.get(i,players[i]["now_cost"]-players[i]["cost_change_start"]))
                        for i in squad},bank,ft,chips)


def run(forecast,state,first_count,rho,fh_gw=None):
    meta,origin=project(forecast)
    buyable={p["id"] for p in forecast["players"] if p["can_transact"]}|set(state.squad)
    meta=meta[meta.id.isin(buyable)].copy()
    scorer=FplOnlyScorer(forecast)
    first=forecast["gws"][0]
    conf=replace(cfg(),weights=tuple(rho**i for i in range(6)),
                 first_transfer_count=first_count,free_hit_gw=fh_gw)
    prepare=ts._prepare_local_candidates
    generate=ts._fast_local_candidate_squads
    shortlist=lambda gws:tuple(.60**(g-first) for g in gws)
    # PR66 keeps the v3 shortlist at .60 when objective/beam use .90.
    with patch.object(ts,"_prepare_local_candidates",lambda m,o,g,w,t:prepare(m,o,g,shortlist(g),t)), \
         patch.object(ts,"_fast_local_candidate_squads",lambda s,m,o,g,w,*a:generate(s,m,o,g,shortlist(g),*a)):
        plan=ts.plan_transfer_path(state,meta,origin,first,conf)
    if len(plan.path)!=6:
        raise ValueError("No complete six-week plan")
    rolling=ts.clone_state(state)
    rows=[]
    for action in plan.path:
        gw=action.gw
        after,_,_=ts._apply_selected_squad(rolling,(set(rolling.squad)-set(action.outgoing))|set(action.incoming),
                    meta,meta.set_index("id").price_tenths.to_dict())
        after.free_transfers=action.free_transfers_after
        xi,bench,c,v,score=scorer.decision(gw,tuple(sorted(after.squad)))
        estimate=scorer.bench_boost(scorer.plan(origin,list(after.squad),gw).rows)
        row=dict(**asdict(action),score=score,xi=xi,bench=bench,captain=c,vice=v,
                 bb_gain=estimate.incremental_xp)
        if gw<=19 and not any(g<=19 for g in state.chips_used["free_hit"]):
            fh=optimize_free_hit_squad(state=rolling,meta=meta,forecast=origin,gw=gw,normal_score=score)
            ids=tuple(sorted(fh["fh_squad_ids"]))
            fx,fb,fc,fv,fs=scorer.decision(gw,ids)
            row["fh"]=dict(xi=fx,bench=fb,captain=fc,vice=fv,score=fs,gain=fs-score)
        rows.append(row)
        rolling=after
    total=0.;weighted=0.
    effective_fh=fh_gw
    for i,r in enumerate(rows):
        value=r["fh"]["score"] if r["gw"]==effective_fh else r["score"]
        total+=value-r["official_hit_points"]
        weighted+=rho**i*value-r["official_hit_points"]
    options=[(rho**i*r["bb_gain"],r["bb_gain"],r["gw"]) for i,r in enumerate(rows)
             if r["gw"]<=19 and r["gw"]!=effective_fh and not any(g<=19 for g in state.chips_used["bench_boost"])]
    bb=max(options,default=(0.,0.,None))
    return dict(first_count=first_count,rho=rho,fh_gw=effective_fh,gw15=rows[0]["fh"]["score"] if effective_fh==first else rows[0]["score"],
                net=total,weighted=weighted,bb=dict(gw=bb[2],gain=bb[1],weighted_gain=bb[0]),rows=rows)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--forecast",type=Path,required=True)
    parser.add_argument("--capture",type=Path,required=True)
    parser.add_argument("--bank",type=int,required=True)
    parser.add_argument("--ft",type=int,required=True)
    parser.add_argument("--first",type=int,required=True)
    parser.add_argument("--rho",type=float,choices=(.6,.9),required=True)
    parser.add_argument("--fh",type=int)
    args=parser.parse_args()
    load=lambda name:json.loads((args.capture/name).read_bytes())
    forecast=json.loads(args.forecast.read_bytes())
    state=prepare_state(forecast,load("bootstrap.json"),load("picks.json"),load("transfers.json"),load("history.json"),args.ft,args.bank)
    print(json.dumps(run(forecast,state,args.first,args.rho,args.fh),allow_nan=False))


if __name__=="__main__":
    main()
