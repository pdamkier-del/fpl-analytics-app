"""Chronological pilot reproduction and frozen-origin validation."""
from argparse import ArgumentParser
import json
from pathlib import Path
import numpy as np
from fpl_only.forecast import build, history
from fpl_only.preflight import digest, read
from scripts.build_own_forecast import calculate


def empirical(actual, players, h, target, alpha):
    ids=set.intersection(set(players),set(actual[target]),*(set(actual[gw]) for gw in range(h-4,h+1)))
    weights=alpha**np.arange(5)
    errors=[abs(np.average([actual[gw][i]["minutes"] for gw in range(h,h-5,-1)],weights=weights)
                -actual[target][i]["minutes"]) for i in ids]
    return dict(n=len(ids),mae=float(np.mean(errors)))


def legacy(boot, fixtures, target, cutoff):
    players=[dict(p,price=p["now_cost"]/10,position=p["element_type"]) for p in boot["elements"] if 1<=p["element_type"]<=4]
    games=[dict(id=f["id"],gw=f["event"],finished=f["finished"],
                home=f["team_h"],away=f["team_a"],difficulty_home=f["team_h_difficulty"],
                difficulty_away=f["team_a_difficulty"]) for f in fixtures]
    pred=calculate(dict(players=players,next_gw=target,fetched_at=cutoff),dict(fixtures=games))
    return {p["id"]:p["weeks"][0]["xmins"] for p in pred["players"] if p["weeks"][0]["gw"]==target}


def model_scores(boot, fixtures, round_dir, cutoff, origin, target, actual):
    h=origin-1
    pred=build(boot,fixtures,round_dir,cutoff,origin,[target],120,h)
    old=legacy(boot,fixtures,target,cutoff)
    values=[(p["weeks"][0],actual[target][p["id"]],old[p["id"]]) for p in pred["players"]
            if p["id"] in actual[target] and p["id"] in old and p["weeks"][0]["fixtures"]]
    err=np.asarray([s["xmins"]-a["minutes"] for s,a,_ in values])
    e2=np.asarray([s["xpts"]-a["total_points"] for s,a,_ in values])
    capture_80=lambda draws,x: np.quantile(draws,.1)<=x<=np.quantile(draws,.9)
    rest={"at_most_96h":[],"over_96h":[]}
    for (s,a,_),e in zip(values,err):
        gap=s["fixtures"][0]["pl_rest_hours"]
        if gap is not None:
            rest["at_most_96h" if gap<=96 else "over_96h"].append(abs(e))
    return dict(n=len(values),minute_mae=float(abs(err).mean()),minute_rmse=float(np.sqrt((err**2).mean())),
        legacy_app_minute_mae=float(np.mean([abs(v-a["minutes"]) for _,a,v in values])),
        start_brier=float(np.mean([(s["p_start"]-a["starts"])**2 for s,a,_ in values])),
        cameo_brier=float(np.mean([(s["p_cameo"]-int(a["minutes"]>0 and not a["starts"]))**2 for s,a,_ in values])),
        absent_brier=float(np.mean([(s["p_absent"]-int(a["minutes"]==0))**2 for s,a,_ in values])),
        minute_80_coverage=float(np.mean([capture_80(s["scenarios"]["minutes"],a["minutes"]) for s,a,_ in values])),
        pm_mae=float(abs(e2).mean()),pm_rmse=float(np.sqrt((e2**2).mean())),
        point_80_coverage=float(np.mean([capture_80(s["scenarios"]["points"],a["total_points"]) for s,a,_ in values])),
        pl_rest={k:dict(n=len(v),mae=float(np.mean(v)) if v else None) for k,v in rest.items()})


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--round-dir",type=Path,required=True)
    parser.add_argument("--advanced-mm",type=Path,required=True)
    parser.add_argument("--advanced-manifest",type=Path,required=True)
    parser.add_argument("--case",action="append",nargs=4,required=True,metavar=("TARGET","BOOTSTRAP","FIXTURES","MANIFEST"))
    args=parser.parse_args()
    actual=history(args.round_dir,1,14)
    if digest(args.advanced_mm)!=read(args.advanced_manifest)["files"]["mm.json.gz"]:
        raise ValueError("Advanced MM checksum differs from original manifest")
    advanced={p["fpl_element"]:p["xmins"] for p in read(args.advanced_mm)["players"] if p["gw"]==14}
    common=set.intersection(set(advanced),set(actual[14]),*(set(actual[i]) for i in range(7,14)))
    out=dict(pilot={gw:{alpha:empirical(actual,actual[gw],gw-1,gw,alpha) for alpha in (.4,.6,.8)}
                    for gw in (12,13,14)},
             paired_gw14=dict(n=len(common),advanced_mae=float(np.mean([abs(advanced[i]-actual[14][i]["minutes"]) for i in common])),
                              fpl_only={h:empirical(actual,common,h,14,.60) for h in (11,12,13)}),cases=[])
    for target,boot,fixtures,manifest in args.case:
        m=read(Path(manifest))
        for p,k in [(boot,"official-bootstrap.json.gz"),(fixtures,"official-fixtures.json.gz")]:
            assert digest(Path(p))==m["files"][k]
        origin=m["origin_gw"]
        target=int(target)
        results=model_scores(read(Path(boot)),read(Path(fixtures)),args.round_dir,m["data_cutoff"],origin,target,actual)
        out["cases"].append(dict(origin=origin,target=target,cutoff=m["data_cutoff"],**results))
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
