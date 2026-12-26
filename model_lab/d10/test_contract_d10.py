from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path

import pytest

from model_lab.d10 import contract as lab
from model_lab.engine.contracts import ContractError


def synthetic(root):
    epoch = datetime(2026, 8, 1, tzinfo=timezone.utc)
    def time(gw, hours=0):
        return (epoch + timedelta(weeks=gw, hours=hours)).isoformat()

    (root/"pl").mkdir()
    manifest = dict(season=lab.SEASON, kind="synthetic", origin=11, cutoff=time(11, -2),
                    attempts=[dict(cutoff=time(11, -2), complete=True)],
                    freeze=time(10, 48), sources={})

    def save(name, data, known):
        path = root/name
        path.write_text(json.dumps(data))
        manifest["sources"][name] = dict(season=lab.SEASON, known=known, sha256=lab.digest(path))

    players = [dict(id=team*100+i, element_type=pos, team=team, now_cost=50,
                    status="u" if i == 13 else "a", can_transact=True, web_name=str(i))
               for team in (1, 2) for i, pos in enumerate([1]+[2]*4+[3]*4+[4]*2+[3, 4, 1])]
    events, matches = [], []
    for gw in range(1, 17):
        past = gw < 11
        events.append(dict(id=gw, deadline_time=time(gw), is_next=gw == 11,
                           finished=past, data_checked=past))
        if gw > 12:
            continue
        matches.append(dict(id=gw, event=gw, team_h=1, team_a=2, started=past,
                            finished=past, finished_provisional=past, kickoff_time=time(gw, 2),
                            team_h_score=2 if past else None, team_a_score=1 if past else None))
        if past:
            rows = []
            for p in players:
                i = p["id"] % 100
                if i == 13:
                    continue
                stats = dict(starts=int(i < 11), minutes=60 if i == 5 else 30 if i == 11
                             else 90 if i < 11 else 0, expected_goals=.1, expected_assists=.1,
                             saves=1, yellow_cards=0, red_cards=0, own_goals=0,
                             defensive_contribution=2, assists=0)
                rows.append(dict(id=p["id"], stats=stats, explain=[dict(fixture=gw)]))
            save(f"pl/gw{gw}.json", dict(elements=rows), time(gw, 26))
    matches.append(dict(matches[10], id=50, kickoff_time=time(11, 74)))
    save("bootstrap.json", dict(elements=players, events=events), manifest["cutoff"])
    save("fixtures.json", matches, manifest["cutoff"])
    (root/"manifest.json").write_text(json.dumps(manifest))
    return manifest


def test_joint_parity(tmp_path):
    manifest = synthetic(tmp_path)
    if "D10_MINIMAL_MM" not in os.environ:
        pytest.skip("Set D10_MINIMAL_MM to the pinned PR91 module for integration parity")
    module = Path(os.environ["D10_MINIMAL_MM"])
    path = tmp_path/"fit.json"
    pin = lab.freeze_fit(tmp_path, module, path)
    result = lab.export(tmp_path, module, 8, fit_path=path, fit_pin=pin)
    assert lab.fingerprint(result) == lab.fingerprint(lab.export(tmp_path, module, 8, fit_path=path, fit_pin=pin))
    snapshot, fixtures, _, horizon, _ = lab.load_origin(tmp_path, manifest)
    original = lab.F.build(snapshot, fixtures, tmp_path/"pl", manifest["cutoff"], 11, horizon, 8, 10)
    assert original == result["weekly"]
    from fpl_only.plan import FplOnlyScorer
    ids = tuple(range(100,111)) + (200, 201, 205, 209)
    assert FplOnlyScorer(original).decision(11, ids) == FplOnlyScorer(result["weekly"]).decision(11, ids)
    label = dict(key=result["population"][0]["key"], team=1, final=True, unit="fixture",
                 minutes=0, starts=0, points=0)
    joined = lab.final_labels(result["population"], [label])
    assert len(joined["scored"]) == 1 and len(joined["missing"]) == 83
    for invalid in ([label, label], [dict(label, unit="week")], [dict(label, team=2)]):
        with pytest.raises(ContractError):
            lab.final_labels(result["population"], invalid)
    assert len(result["population"]) == 84
    assert all(r["F"] == "excluded" and r["minimal"] is None for r in result["population"]
               if r["key"][-1] % 100 == 13)
    assert result["minimal"]["forecasts"]["112"]["A"]["mean"] == 0
    for arm in "ABCD":
        assert result["minimal"]["forecasts"]["105"][arm]["mean"] == pytest.approx(60)
    for player in original["players"]:
        pid = str(player["id"])
        if pid.endswith("13"):
            continue
        for week in player["weeks"]:
            for j in range(8):
                draws = [result["scenarios"][f["fixture_id"]][j][pid] for f in week["fixtures"]]
                assert sum(b-a for a,b,_ in draws) == week["scenarios"]["minutes"][j]
                assert sum(score for _,_,score in draws) == week["scenarios"]["points"][j]


@pytest.mark.parametrize("case", ["season", "origin", "late", "hash", "duplicate", "missing",
                                  "aggregate", "future", "status", "failed", "target"])
def test_reject(tmp_path, case):
    m = synthetic(tmp_path)
    if case == "season":
        m["season"] = "2025-26"
    elif case == "origin":
        m["origin"] = 10
    elif case == "late":
        m["sources"]["pl/gw1.json"]["known"] = m["cutoff"]
    elif case == "hash":
        m["sources"]["fixtures.json"]["sha256"] = "bad"
    elif case == "failed":
        m["attempts"][0]["complete"] = False
    else:
        name = ("bootstrap.json" if case in ("future", "status") else
                "fixtures.json" if case == "target" else "pl/gw1.json")
        path = tmp_path/name
        data = lab.read(path)
        if case == "target":
            data[-1]["team_h_score"] = 0
        else:
            rows = data["elements"]
            if case == "duplicate":
                rows.append(rows[0])
            if case == "missing":
                rows[-1]["explain"] = []
            if case == "aggregate":
                rows[-1]["explain"] *= 2
            if case == "future":
                rows[0]["actual_points"] = 1
            if case == "status":
                rows[0]["observed_at"] = "2027-01-01T00:00:00Z"
        path.write_text(json.dumps(data))
        m["sources"][name]["sha256"] = lab.digest(path)
    with pytest.raises(ContractError):
        lab.load_origin(tmp_path, m)


def test_timeline():
    team = [dict(id=i, element_type=pos) for i,pos in enumerate([1]+[2]*4+[3]*4+[4]*2+[1])]
    intervals = {str(i): (0,90) for i in range(11)}
    intervals.update({"0": (0,40), "11": (40,90)})
    with pytest.raises(ContractError):
        lab.timeline(team, intervals)


def test_frozen_across_revisions_and_origins(tmp_path):
    if "D10_MINIMAL_MM" not in os.environ:
        pytest.skip("Set D10_MINIMAL_MM for PR91 integration")
    module = Path(os.environ["D10_MINIMAL_MM"])
    manifest = synthetic(tmp_path)
    path = tmp_path/"fit.json"
    pin = lab.freeze_fit(tmp_path, module, path)
    with pytest.raises(FileExistsError):
        lab.freeze_fit(tmp_path, module, path)

    def predict():
        (tmp_path/"manifest.json").write_text(json.dumps(manifest))
        return lab.export(tmp_path, module, 8, fit_path=path, fit_pin=pin)["minimal"]

    first = predict()
    assert first["fit"]["selected"] == 260
    late = (lab.utc(manifest["freeze"]) + timedelta(hours=1)).isoformat()
    manifest["sources"]["pl/gw10.json"]["known"] = late
    assert first == predict()

    def save(name, data, known):
        file = tmp_path/name
        file.write_text(json.dumps(data))
        manifest["sources"][name] = dict(season=lab.SEASON, known=known, sha256=lab.digest(file))

    # A correction available after freeze may change history at prediction time.
    history = lab.read(tmp_path/"pl/gw10.json")
    history["elements"][5]["stats"]["minutes"] = 45
    save("pl/gw10.json", history, late)
    corrected = predict()
    assert corrected["forecasts"]["105"]["A"]["mean"] == 45

    # Advance one origin, with the second fixture postponed out of GW11.
    boot = lab.read(tmp_path/"bootstrap.json")
    boot["events"][10].update(is_next=False, finished=True, data_checked=True)
    boot["events"][11]["is_next"] = True
    cutoff = (lab.utc(manifest["cutoff"]) + timedelta(weeks=1)).isoformat()
    manifest.update(origin=12, cutoff=cutoff, attempts=[dict(cutoff=cutoff, complete=True)])
    save("bootstrap.json", boot, cutoff)
    fixtures = lab.read(tmp_path/"fixtures.json")
    fixtures[-1]["event"] = None
    fixtures[10].update(started=True, finished=True, finished_provisional=True,
                        team_h_score=1, team_a_score=2)
    save("fixtures.json", fixtures, cutoff)
    history["elements"][5]["stats"]["minutes"] = 75
    for row in history["elements"]:
        row["explain"][0]["fixture"] = 11
    save("pl/gw11.json", history, (lab.utc(cutoff)-timedelta(days=2)).isoformat())
    later = predict()
    assert later["forecasts"]["105"]["A"]["mean"] == 75
    for result in (corrected, later):
        for key in ("fit", "fit_sha256", "training_sha256", "calibration_sha256"):
            assert result[key] == first[key]
        for arm in "ABCD":
            probs = result["forecasts"]["105"][arm]["p"]
            assert set(probs) == {"start", "play", "sixty"}
            assert all(0 <= p <= 1 for p in probs.values())
    artifact = lab.read(path)
    replay = lab.minimal(module, mode="freeze", rows=artifact["training"],
                         freeze=lab.utc(manifest["freeze"]).timestamp()*1000)
    assert replay == artifact["frozen"]
    # Replay each PR91 synthetic test cutoff from its known history. Compare
    # target probabilities with the native evaluator's aggregate Brier scores.
    rows = artifact["training"]
    fit = replay["fit"]
    losses = {(a, e): [] for a in "ABCD" for e in ("start", "play", "sixty")}
    for cutoff in sorted({r["cutoff"] for r in rows if r["cutoff"] >= fit["ranges"][3][0]}):
        preds = lab.minimal(module, mode="predict", rows=[r for r in rows if r["known"] < cutoff],
                            frozen=replay, freeze=cutoff, cutoff=cutoff)
        for row in rows:
            if row["cutoff"] != cutoff:
                continue
            truth = dict(start=row["started"], play=row["minutes"] > 0, sixty=row["minutes"] >= 60)
            for (arm, event), values in losses.items():
                values.append((preds[row["player"]][arm]["p"][event] - truth[event])**2)
    for (arm, event), values in losses.items():
        expected = fit["results"][arm]["events"][event]
        assert len(values) == expected["n"]
        assert sum(values)/len(values) == pytest.approx(expected["brier"], abs=1e-14)
    artifact["frozen"]["fit"]["results"]["B"]["shrink"] = 1
    path.write_text(json.dumps(artifact))
    with pytest.raises(ContractError, match="pin mismatch"):
        predict()
