"""Audit the frozen TS shared-draw scorer against a finite enumeration."""
import argparse
from collections import Counter
from itertools import combinations, permutations, product
from math import isclose
from pathlib import Path
from unittest.mock import patch

from model_lab.engine.archive import Original, RuntimePaths, read
from model_lab.engine.contracts import DRAWS, canonical, require


LIMITS = {1:(1,1),2:(3,5),3:(2,5),4:(1,3)}


def verify(paths):
    archive = Original(paths)
    forecast = archive.forecast
    from model_lab.ts.adapter import bind
    bind(paths.manager)
    import b_preview_ts as runtime

    gw = forecast['gws'][0]
    weeks = {p['id']:p['weeks'][0] for p in forecast['players']}
    ordered = sorted(forecast['players'],key=lambda row:(-weeks[row['id']]['xpts'],row['id']))
    clubs = Counter()
    squad = {position:[] for position in LIMITS}
    for capacity,position in zip((2,5,5,3),LIMITS,strict=True):
        for row in ordered:
            if row['position']==position and clubs[row['team_id']]<3:
                squad[position].append(row['id'])
                clubs[row['team_id']] += 1
                if len(squad[position])==capacity:
                    break
        require(len(squad[position])==capacity,'Probe could not nominate a legal synthetic 15')
    position_of = {pid:pos for pos,ids in squad.items() for pid in ids}
    position_bounds = [range(low,high+1) for low,high in LIMITS.values()]

    def legal(ids):
        counts = Counter(position_of[pid] for pid in ids)
        return all(low<=counts[pos]<=high for pos,(low,high) in LIMITS.items())

    observed = {}
    score_base = runtime.autosub_points
    fill = runtime.np.fill_diagonal

    def autosub(*args):
        observed['base'] = score_base(*args)
        return observed['base']

    def diagonal(matrix,value):
        fill(matrix,value)
        observed['captain_matrix'] = matrix.copy()

    with patch.object(runtime,'autosub_points',autosub),patch.object(runtime.np,'fill_diagonal',diagonal):
        xi,bench,captain,vice,score = runtime.ScenarioScorer(forecast).decision(gw,tuple(sorted(position_of)))
    require(legal(xi) and set(xi).isdisjoint(bench) and set(xi+bench)==set(position_of), 'Incorrect XI, roles or bench')
    require(all(isclose(weeks[pid]['xpts'],sum(weeks[pid]['scenarios']['points'])/DRAWS) for pid in position_of),
            'Input means do not match the joint points')
    # Enumerate every feasible XI with the supplied squad and use the same
    # points-only objective for nominations before the scenario score.
    best_xi = max(sum(weeks[pid]['xpts'] for block in xi_by_pos for pid in block)
                  for sizes in product(*position_bounds) if sum(sizes)==11
                  for xi_by_pos in product(*(combinations(squad[pos],n) for pos,n in zip(LIMITS,sizes,strict=True))))
    require(isclose(sum(weeks[pid]['xpts'] for pid in xi),best_xi) and
            tuple(bench[:-1]) == tuple(sorted(bench[:-1],key=lambda pid:(-weeks[pid]['xpts'],pid))) and
            position_of[bench[-1]]==1, 'Incorrect nomination objective or bench order')

    minutes = {pid: weeks[pid]['scenarios']['minutes'] for pid in position_of}
    points = {pid: weeks[pid]['scenarios']['points'] for pid in position_of}
    goalkeeper = next(pid for pid in xi if position_of[pid]==1)
    field = [pid for pid in xi if position_of[pid]!=1]
    base = []
    cases = Counter()
    for draw in range(DRAWS):
        bench_keeper = bench[-1]
        keeper_sub = not minutes[goalkeeper][draw] and minutes[bench_keeper][draw]>0
        absent = [pid for pid in field if not minutes[pid][draw]]
        eligible = [pid for pid in bench[:-1] if minutes[pid][draw]>0]
        for count in range(min(len(absent),len(eligible)),-1,-1):
            valid = [sub for sub in combinations(eligible,count)
                     if any(legal(tuple(set(xi)-set(removed)) + sub) for removed in combinations(absent,count))]
            if valid:
                replaced = valid[0]
                cases['outfield_subs'] += len(replaced)
                cases['reserve_keeper'] += keeper_sub
                base.append(sum(points[pid][draw] for pid in (*xi,*replaced)) +
                            (points[bench_keeper][draw] if keeper_sub else 0))
                break
    require(list(observed['base'])==base and len(base)==DRAWS and cases['outfield_subs']>0,
            'Brute-force substitutions differ')

    captain_means = {(c,v):sum(points[c][i] if minutes[c][i]>0 else points[v][i] for i in range(DRAWS))/DRAWS
                     for c,v in permutations(xi,2)}
    matrix = observed['captain_matrix']
    for i,c in enumerate(xi):
        for j,v in enumerate(xi):
            require(matrix[i,j] == float('-inf') if i==j else isclose(matrix[i,j],captain_means[c,v]),
                    'Incorrect captain/vice matrix entry')
    require((captain,vice)==max(captain_means,key=captain_means.get) and
            isclose(score,sum(base)/DRAWS+captain_means[captain,vice]), 'Wrong upstream or final manager score')
    return {'draws':DRAWS,'captain_pairs':len(captain_means),'candidate_nominations':'all legal XI subsets of one synthetic squad',
            'outfield_replacements':cases['outfield_subs'],'reserve_keeper_replacements':cases['reserve_keeper']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--paths',required=True,type=Path)
    args = parser.parse_args()
    print(canonical(verify(RuntimePaths.from_document(read(args.paths)))).decode())


if __name__ == '__main__':
    main()
