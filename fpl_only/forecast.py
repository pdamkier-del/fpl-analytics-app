"""Standalone official-FPL MM/PM preview. Run with PYTHONPATH=src:. from the repo."""
from argparse import ArgumentParser
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
from statistics import mean

import numpy as np

from fpl_v1_1_model.joint_simulator import MatchSimInput, PlayerSimInput, simulate_match
from fpl_v1_1_model.negative_events import competing_card_probabilities
from fpl_only.preflight import coverage, digest, read

POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
FORMATIONS = [(1, d, m, 10-d-m) for d in range(3, 6) for m in range(2, 6) if 1 <= 10-d-m <= 3]
STATUS_OUT = {"i", "s", "u", "n"}


def history(round_dir, first, last):
    return {gw: {p["id"]: p["stats"] for p in read(round_dir / f"gw{gw}.json")["elements"]}
            for gw in range(first, last+1)}


def state_parameters(player, observed, alpha, first_week):
    prior_start, prior_sub = 0.02, 0.03
    start, sub, total = prior_start, prior_sub, 1.0
    start_mins, sub_mins = 78*prior_start, 20*prior_sub
    for age, rows in enumerate(reversed(list(observed.values()))):
        outcome = rows.get(player["id"])
        if outcome is None:
            continue
        w = alpha**age
        total += w
        if outcome["starts"]:
            start += w
            start_mins += outcome["minutes"]*w
        elif outcome["minutes"] > 0:
            sub += w
            sub_mins += outcome["minutes"]*w
    status = player["status"]
    chance = player.get("chance_of_playing_next_round")
    factor = 1.0
    if status in {"u", "n"} or (first_week and status in STATUS_OUT and chance in (None, 0)):
        factor = 0.0
    elif first_week and chance is not None and 0 <= chance <= 100:
        factor = chance / 100
    return (start/total*factor, sub/total*factor, start_mins/start, sub_mins/sub)


def choose_intervals(rng, players, parameters, substitutions):
    ids = np.array([p["id"] for p in players])
    positions = np.array([p["element_type"] for p in players])
    state = np.array([parameters[i] for i in ids])
    start, sub, start_mins, cameo_mins = state.T
    valid = np.flatnonzero(start > 0)
    logits = np.full(len(ids), -np.inf)
    p = start[valid].clip(1e-8, 1-1e-8)
    logits[valid] = np.log(p/(1-p)) + rng.gumbel(size=len(valid))
    ranked = [sorted(np.flatnonzero((positions == k) & (start > 0)),
                     key=lambda j: logits[j], reverse=True) for k in POS]
    candidates = [[j for group,n in zip(ranked, f) for j in group[:n]]
                  for f in FORMATIONS if all(len(group)>=n for group,n in zip(ranked,f))]
    if not candidates:
        raise ValueError("No legally formable team from available roster")
    starters = max(candidates, key=lambda a: logits[a].sum())
    out = {str(i): (90, 90) for i in ids}
    for j in starters:
        out[str(ids[j])] = (0, 90)
    bench = sorted(set(valid)-set(starters), key=lambda j: sub[j])
    # A same-position replacement preserves the active formation. Keep one GK
    # throughout the normal-match timeline. Cards are scored in PM.
    for _ in range(substitutions):
        pairs = [(incoming, leaving) for incoming in bench if positions[incoming] != 1
                 for leaving in starters if positions[leaving] == positions[incoming]]
        if not pairs:
            break
        # Cameo probability ranks competing bench players. Duration preferences
        # of both players set the shared substitution minute.
        weights = np.array([sub[i]*max(1.0,90-start_mins[o]) for i,o in pairs])
        pair = pairs[int(rng.choice(len(pairs), p=weights/weights.sum()))]
        incoming, leaving = pair
        when = int(np.clip(round(rng.normal((start_mins[leaving]+90-cameo_mins[incoming])/2,7)),1,89))
        out[str(ids[leaving])] = (0, when)
        out[str(ids[incoming])] = (when, 90)
        starters.remove(leaving)
        bench.remove(incoming)
    if sum(a==0 for a,b in out.values()) != 11 or sum(b-a for a,b in out.values()) != 990:
        raise ValueError("Invalid team timeline")
    return out


def match_parameters(team_ids, completed):
    goals = defaultdict(list)
    by_side = defaultdict(list)
    for f in completed:
        home, away = f["team_h"], f["team_a"]
        h, a = f["team_h_score"], f["team_a_score"]
        goals[home].append((h,a)); goals[away].append((a,h))
        by_side["home"].append(h); by_side["away"].append(a)
    if not by_side:
        raise ValueError("No previously observed league goals")
    league = mean(by_side["home"] + by_side["away"])
    # Gamma-Poisson shrinkage equivalent to six league-average matches.
    rates = {i: tuple((sum(c)+6*league)/(len(c)+6) for c in zip(*goals[i])) for i in team_ids}
    if set(rates) != set(team_ids) or any(len(r)!=2 for r in rates.values()):
        raise ValueError("Missing club goal history")
    return rates, {side: mean(values)/league**2 for side,values in by_side.items()}


def build(snapshot, fixtures, round_dir, cutoff, origin, horizon, draws, limit, alpha=.60):
    if not 0<alpha<=1 or draws<1:
        raise ValueError("Invalid alpha or draw count")
    clock = datetime.fromisoformat(cutoff)
    events = {e["id"]: e for e in snapshot["events"]}
    if clock >= datetime.fromisoformat(events[origin]["deadline_time"]):
        raise ValueError("Cutoff must precede the origin deadline")
    past = [f for f in fixtures if f["event"] is not None and f["event"]<=limit
            and f["finished_provisional"] and datetime.fromisoformat(f["kickoff_time"])<clock]
    if set(f["event"] for f in past) != set(range(1,limit+1)):
        raise ValueError("Missing historical fixture rounds")
    observed = history(round_dir, 1, limit)
    recent = {w:r for w,r in observed.items() if w>limit-5}
    roster = defaultdict(list)
    players = {}
    for p in snapshot["elements"]:
        if p["element_type"] not in POS:
            continue
        players[p["id"]] = dict(id=p["id"],name=p["web_name"],team_id=p["team"],
                                position=p["element_type"],price_tenths=p["now_cost"],
                                can_transact=p["can_transact"],weeks=[])
        if p["status"] not in {"u","n"}:
            roster[p["team"]].append(p)
    rates, advantages = match_parameters(roster, past)
    histories = defaultdict(list)
    for rows in observed.values():
        for i,s in rows.items():
            if s["minutes"]>0:
                histories[i].append(s)
    stats_names = ("expected_goals","expected_assists","saves","yellow_cards","red_cards",
                   "own_goals","defensive_contribution")
    all_stats = [s for rows in histories.values() for s in rows]
    exposure = sum(s["minutes"] for s in all_stats)/90
    priors = {k:sum(float(s[k]) for s in all_stats)/exposure for k in stats_names}
    population_cameos = np.mean([sum(s["minutes"]>0 and not s["starts"] for s in rows.values()) /
                                 (2*sum(f["event"]==gw for f in past)) for gw,rows in observed.items()])
    observed_assists = sum(float(s["assists"]) for s in all_stats)
    pl_goals = sum(f["team_h_score"]+f["team_a_score"] for f in past)
    assist_fraction = min(1., observed_assists/pl_goals) if pl_goals else 0.
    by_week = defaultdict(lambda: defaultdict(list))
    for f in fixtures:
        if f["event"] not in horizon:
            continue
        if f["started"] or datetime.fromisoformat(f["kickoff_time"])<=clock:
            raise ValueError("Target fixture already started at cutoff")
        home, away = f["team_h"], f["team_a"]
        squads = [roster[home],roster[away]]
        parameters = {p["id"]:state_parameters(p,recent,alpha,f["event"]==origin)
                      for team in squads for p in team}
        inputs = []
        for team in squads:
            for p in team:
                i = p["id"]
                h = histories[i]
                exp = sum(s["minutes"] for s in h)/90
                v = {k:(sum(float(s[k]) for s in h)+3*priors[k])/(exp+3) for k in stats_names}
                start, sub, m_start, m_sub = parameters[i]
                minutes = min(90,start*m_start+sub*m_sub)
                inputs.append(PlayerSimInput(str(i),str(p["team"]),POS[p["element_type"]],
                    start,sub/max(1e-8,1-start),m_start,m_sub,
                    goal_weight=v["expected_goals"],assist_weight=v["expected_assists"],
                    dc_mu_90=v["defensive_contribution"],
                    discipline=competing_card_probabilities(minutes,v["yellow_cards"],v["red_cards"]),
                    p_own_goal=min(1.,v["own_goals"]*minutes/90),
                    is_keeper=p["element_type"]==1,lambda_saves=v["saves"]))
        match = MatchSimInput(str(home),str(away),rates[home][0]*rates[away][1]*advantages["home"],
                              rates[away][0]*rates[home][1]*advantages["away"],tuple(inputs),
                              assist_probability_per_goal=assist_fraction)
        rng = np.random.default_rng(20261206+int(f["id"]))
        data = {int(p.player_id):[[],[],[]] for p in inputs}
        for _ in range(draws):
            intervals = {}
            for team in squads:
                n = min(5,max(0,int(round(rng.normal(population_cameos,.8)))))
                intervals.update(choose_intervals(rng,team,parameters,n))
            for player_id,r in simulate_match(match,rng,minute_intervals=intervals).items():
                row = data[int(player_id)]
                row[0].append(r.minutes);row[1].append(r.points);row[2].append(r.started)
        for i,(minutes,points,starts) in data.items():
            prior_match = [m for m in fixtures if m["event"] is not None and m["event"]<=f["event"]
                           and m["kickoff_time"]<f["kickoff_time"] and players[i]["team_id"] in (m["team_h"],m["team_a"])]
            rest = ((datetime.fromisoformat(f["kickoff_time"])-datetime.fromisoformat(max(m["kickoff_time"] for m in prior_match))).total_seconds()/3600
                    if prior_match else None)
            by_week[i][f["event"]].append(dict(fixture_id=f["id"],pl_rest_hours=rest,minutes=minutes,points=points,starts=starts))
    for i,p in players.items():
        for gw in horizon:
            rows = by_week[i][gw]
            m = np.sum([r["minutes"] for r in rows],axis=0) if rows else np.zeros(draws,dtype=int)
            scores = np.sum([r["points"] for r in rows],axis=0) if rows else np.zeros(draws,dtype=int)
            starts = np.any([r["starts"] for r in rows],axis=0) if rows else np.zeros(draws,dtype=bool)
            cameos = (m>0)&~starts
            p["weeks"].append(dict(gw=gw,xmins=float(m.mean()),xpts=float(scores.mean()),p_start=float(starts.mean()),
                p_cameo=float(cameos.mean()),p_absent=float(np.mean(m==0)),p_play=float(np.mean(m>0)),
                minutes_given_start=float(m[starts].mean()) if starts.any() else None,
                minutes_given_cameo=float(m[cameos].mean()) if cameos.any() else None,
                fixtures=[dict(fixture_id=r["fixture_id"],pl_rest_hours=r["pl_rest_hours"]) for r in rows],
                scenarios=dict(minutes=m.tolist(),points=scores.tolist())))
    return dict(model="FPL-only experimental MM/PM",season="2026-27",data_asof=cutoff,origin_deadline=events[origin]["deadline_time"],
                gws=list(horizon),draws=draws,history_through=limit,individual_non_pl_workload=None,locked_model_active=False,
                players=list(players.values()))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--round-dir", type=Path, required=True)
    parser.add_argument("--cutoff", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--draws",type=int,default=200)
    parser.add_argument("--final-only",action="store_true",help="Exclude not yet data-checked rounds")
    args = parser.parse_args()
    snapshot, fixtures = read(args.bootstrap), read(args.fixtures)
    checked = coverage(snapshot["events"], fixtures, args.round_dir)
    origin = next(e["id"] for e in snapshot["events"] if e["is_next"])
    limit = max(r["gw"] for r in checked if r["final"] or not args.final_only)
    forecasts=build(snapshot,fixtures,args.round_dir,args.cutoff,origin,range(origin,origin+6),args.draws,limit)
    forecasts["sources"]={"bootstrap_sha256":digest(args.bootstrap),"fixtures_sha256":digest(args.fixtures),"history":checked}
    args.out.write_text(json.dumps(forecasts,allow_nan=False,separators=(",",":")))


if __name__=="__main__":
    main()
