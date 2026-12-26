"""D09 offline fixture export. Only local, attested, non-manager snapshots."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import subprocess
from types import FunctionType
import signal
import inspect
import resource

from fpl_only import forecast as F
from fpl_only.preflight import coverage, digest, read
from model_lab.engine.contracts import DRAWS, no_future_fields, require

SEASON = "2026-27"
F_SOURCE = "7830caee56a48940a5c92b2132be9edde9eaf611"
MM_SOURCE = "235593cd7ac62da28276919753f80004b6f89831"


def verify_sources():
    pins = {
        F.build: "1127fd39f3ea9ce999273b4ff17413c4c3af0b702a1939be7d29d591594510fc",
        coverage: "54721ff7965cb61e8283173bcb0b7e532d3dbcb00f0091d2cdd1c985dad78e4d",
        F.simulate_match: "9b19c902a9f2e76e3c3c7d1f2c1b1a550d2cdb679819b500aa7668a6fcefc2dc",
        F.competing_card_probabilities: "abcd757f9f35743289ea8b1c173a4ee3c7fe6196a7d1b9e9a68061b49b413436",
    }
    for fn, expected in pins.items():
        require(digest(Path(inspect.getfile(fn))) == expected, "Unpinned F source")


def utc(value):
    stamp = datetime.fromisoformat(value)
    require(stamp.utcoffset() == timedelta(0), "UTC required")
    return stamp


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def index(rows):
    result = {r["id"]: r for r in rows}
    require(len(result) == len(rows) and all(type(i) is int and i > 0 for i in result),
            "Duplicate or invalid ID")
    return result


def select_capture(deadline, attempts):
    eligible = [utc(a["cutoff"]) for a in attempts if a["complete"] is True
                and timedelta(minutes=15) <= deadline-utc(a["cutoff"]) <= timedelta(days=1)]
    require(eligible and len(set(eligible)) == len(eligible), "Missing or ambiguous origin")
    return max(eligible)


def timeline(players, intervals):
    require(set(intervals) == {str(p["id"]) for p in players}, "Roster mismatch")
    outgoing, incoming, starters = Counter(), Counter(), Counter()
    for p in players:
        a, b = intervals[str(p["id"])]
        pos = p["element_type"]
        require((a, b) == (90, 90) or 0 <= a < b <= 90, "Invalid interval")
        if a == 0:
            starters[pos] += 1
        if b < 90:
            outgoing[b, pos] += 1
        if 0 < a < 90:
            require(pos != 1 and b == 90, "Invalid substitute")
            incoming[a, pos] += 1
    require(tuple(starters[i] for i in F.POS) in F.FORMATIONS and
            outgoing == incoming and sum(incoming.values()) <= 5 and
            sum(b-a for a, b in intervals.values()) == 990, "Invalid team timeline")


def observe(targets, squads, draws, *args):
    """Isolate the observer in a copy of build's globals, without mutating F or RNG."""
    scenarios = defaultdict(list)
    calls = 0

    def simulate(match, rng, *, minute_intervals):
        nonlocal calls
        fixture = targets[calls // draws]
        calls += 1
        require((match.home_team, match.away_team) ==
                (str(fixture["team_h"]), str(fixture["team_a"])), "Fixture order")
        for team in (fixture["team_h"], fixture["team_a"]):
            players = squads[team]
            timeline(players, {str(p["id"]): minute_intervals[str(p["id"])] for p in players})
        results = F.simulate_match(match, rng, minute_intervals=minute_intervals)
        require(results.keys() == minute_intervals.keys(), "Missing PM score")
        draw = {}
        for pid, result in results.items():
            a, b = minute_intervals[pid]
            require(result.minutes == b-a and result.started == int(a == 0), "PM mismatch")
            draw[pid] = [a, b, result.points]
        scenarios[fixture["id"]].append(draw)
        return results

    build = FunctionType(F.build.__code__, dict(vars(F), simulate_match=simulate),
                         argdefs=F.build.__defaults__)
    weekly = build(*args, draws=draws, limit=args[4]-1)
    require(calls == draws*len(targets), "Incomplete draw stream")
    return weekly, scenarios


def final_labels(population, labels):
    """Separate outcome join. Omitted keys remain missing even in a DGW."""
    expected = {tuple(row["key"]): row["team"] for row in population}
    require(len(expected) == len(population), "Duplicate expected key")
    verified = {}
    for label in labels:
        key = tuple(label["key"])
        require(key in expected and key not in verified and label["team"] == expected[key]
                and label["final"] is True and label["unit"] == "fixture"
                and type(label["minutes"]) is int and 0 <= label["minutes"] <= 90
                and label["starts"] in (0, 1) and type(label["points"]) is int,
                "Unverified or duplicate fixture label")
        verified[key] = label
    return dict(sha256=fingerprint([verified[k] for k in sorted(verified)]),
                scored=sorted(verified), missing=sorted(expected.keys()-verified.keys()))


def load_origin(root, manifest):
    origin = manifest["origin"]
    require(type(origin) is int, "Invalid origin")
    cutoff = utc(manifest["cutoff"])
    require(manifest["season"] == SEASON and 2 <= origin <= 38 and
            manifest["kind"] in ("synthetic", "empirical"), "Unsupported identity")

    def source(name):
        meta = manifest["sources"][name]
        path = root / name
        known = utc(meta["known"])
        require(meta["season"] == SEASON and known <= cutoff and
                digest(path) == meta["sha256"], "Source identity, hash or availability")
        return read(path), known

    snapshot, status_time = source("bootstrap.json")
    fixtures, schedule_time = source("fixtures.json")
    require(status_time == schedule_time == cutoff, "Non-contemporaneous origin")
    no_future_fields(snapshot, cutoff)
    no_future_fields(fixtures, cutoff)
    events = index(snapshot["events"])
    players = index(snapshot["elements"])
    matches = index(fixtures)
    deadline = utc(events[origin]["deadline_time"])
    require([i for i, e in events.items() if e["is_next"]] == [origin] and
            datetime(2026, 7, 1).date() <= deadline.date() < datetime(2027, 7, 1).date() and
            cutoff == select_capture(deadline, manifest["attempts"]), "Wrong origin")
    require(utc(manifest["freeze"]) <= deadline-timedelta(days=1), "Late fit freeze")
    for p in players.values():
        require(p["element_type"] in F.POS and p["status"] in {"a","d","i","s","u","n"},
                "Invalid player/status or future field")
    horizon = range(origin, min(39, origin+6))
    targets = [f for f in fixtures if f["event"] in horizon]
    require(targets and all(utc(f["kickoff_time"]) > cutoff and not f["started"]
                            and not f["finished_provisional"] and not f["finished"]
                            and all(f.get(k) is None for k in ("team_h_score", "team_a_score"))
                            for f in targets), "Invalid target")
    rows = []
    for gw in range(1, origin):
        data, known = source(f"pl/gw{gw}.json")
        no_future_fields(data, known)
        require(known < cutoff, "Late history")
        teams = [f[k] for f in fixtures if f["event"] == gw for k in ("team_h", "team_a")]
        require(len(teams) == len(set(teams)), "DGW history unsupported")
        for pid, item in index(data["elements"]).items():
            require(len(item["explain"]) == 1, "Unknown or aggregate fixture label")
            fixture = matches[item["explain"][0]["fixture"]]
            kick = utc(fixture["kickoff_time"])
            require(fixture["event"] == gw and kick < known, "Wrong historical fixture")
            stats = item["stats"]
            rows.append(dict(kind=manifest["kind"], season=SEASON, player=str(pid),
                             fixture=str(fixture["id"]), gw=gw, kickoff=kick.timestamp()*1000,
                             cutoff=utc(events[gw]["deadline_time"]).timestamp()*1000,
                             known=known.timestamp()*1000, minutes=stats["minutes"],
                             started=stats["starts"]))
    checked = coverage(snapshot["events"], fixtures, root/"pl")
    require(sorted(r["gw"] for r in checked if r["final"]) == list(range(1, origin))
            and len(checked) == origin-1, "Incomplete final history")
    return snapshot, fixtures, targets, horizon, rows


def minimal(module, **payload):
    return json.loads(subprocess.run(
        ["node", "--disable-wasm-trap-handler", "--max-old-space-size=1100", Path(__file__).with_name("minimal.cjs"), module],
        input=json.dumps(payload, allow_nan=False), text=True,
        stdout=subprocess.PIPE, check=True, timeout=300
    ).stdout)


def freeze_fit(root, module, output):
    """One-time development step. The review pin lives outside each origin."""
    verify_sources()
    manifest = read(root/"manifest.json")
    *_, history = load_origin(root, manifest)
    freeze = utc(manifest["freeze"]).timestamp()*1000
    rows = [row for row in history if row["known"] < freeze]
    frozen = minimal(module, mode="freeze", rows=rows, freeze=freeze)
    artifact = dict(schema="fpl.model-lab.d10.fit/1", season=SEASON,
                    kind=manifest["kind"], freeze=manifest["freeze"], source=MM_SOURCE,
                    training=rows, training_sha256=fingerprint(rows),
                    frozen=frozen, calibration_sha256=fingerprint(frozen))
    encoded = json.dumps(artifact, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()
    with output.open("xb") as out:
        out.write(encoded)
    return hashlib.sha256(encoded).hexdigest()


def checked_fit(path, pin, manifest):
    encoded = path.read_bytes()
    require(hashlib.sha256(encoded).hexdigest() == pin, "Frozen fit pin mismatch")
    artifact = json.loads(encoded)
    require(artifact["schema"] == "fpl.model-lab.d10.fit/1" and artifact["source"] == MM_SOURCE
            and all(artifact[k] == manifest[k] for k in ("season", "kind", "freeze"))
            and artifact["training_sha256"] == fingerprint(artifact["training"])
            and artifact["calibration_sha256"] == fingerprint(artifact["frozen"])
            and all(row["known"] < utc(manifest["freeze"]).timestamp()*1000
                    for row in artifact["training"]), "Incompatible frozen fit")
    return artifact


def export(root, module, draws=DRAWS, *, fit_path, fit_pin):
    verify_sources()
    manifest = read(root/"manifest.json")
    require(draws == DRAWS or manifest["kind"] == "synthetic" and 0 < draws < DRAWS,
            "Reduced draws only for synthetic checks")
    snapshot, fixtures, targets, horizon, rows = load_origin(root, manifest)
    cutoff, origin = manifest["cutoff"], manifest["origin"]
    artifact = checked_fit(fit_path, fit_pin, manifest)
    frozen = artifact["frozen"]
    forecasts = minimal(module, mode="predict", rows=rows, frozen=frozen,
                        freeze=utc(manifest["freeze"]).timestamp()*1000,
                        cutoff=utc(cutoff).timestamp()*1000)
    mm = dict(fit=frozen["fit"], forecasts=forecasts, fit_sha256=fit_pin,
              training_sha256=artifact["training_sha256"],
              calibration_sha256=artifact["calibration_sha256"])
    squads = defaultdict(list)
    for p in snapshot["elements"]:
        if p["status"] not in {"u", "n"}:
            squads[p["team"]].append(p)
    for f in targets:
        require(f["team_h"] != f["team_a"] and squads[f["team_h"]] and squads[f["team_a"]],
                "Unknown target team")
    weekly, scenarios = observe(targets, squads, draws, snapshot, fixtures, root/"pl",
                                cutoff, origin, horizon)
    for name in ["bootstrap.json", "fixtures.json"] + [f"pl/gw{i}.json" for i in range(1, origin)]:
        require(digest(root/name) == manifest["sources"][name]["sha256"], "Input changed during build")
    require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss < 2*1024**2 and
            resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss < 2*1024**2, "RSS gate")
    population = []
    for fixture in targets:
        gw, fid = fixture["event"], fixture["id"]
        for p in snapshot["elements"]:
            if p["team"] not in (fixture["team_h"], fixture["team_a"]):
                continue
            pid = str(p["id"])
            key = [SEASON, origin, cutoff, gw, gw-origin, fid, p["id"]]
            population.append(dict(key=key, team=p["team"], status=p["status"],
                                   F="joint" if pid in scenarios[fid][0] else "excluded",
                                   minimal=pid if pid in mm["forecasts"] else None))
    return dict(schema="fpl.model-lab.d10/1", kind=manifest["kind"], manifest=fingerprint(manifest),
                sources=[F_SOURCE, MM_SOURCE], history=fingerprint(rows),
                population=population, keys=fingerprint(sorted(r["key"] for r in population)),
                weekly=weekly, scenarios=scenarios, minimal=mm)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("minimal", type=Path)
    parser.add_argument("output", type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--freeze-fit", action="store_true")
    modes.add_argument("--fit", nargs=2, metavar=("ARTIFACT", "REVIEWED_SHA256"))
    args = parser.parse_args()
    signal.alarm(1800)
    if args.freeze_fit:
        print(freeze_fit(args.root, args.minimal, args.output))
        raise SystemExit
    result = export(args.root, args.minimal, fit_path=Path(args.fit[0]), fit_pin=args.fit[1])
    encoded = json.dumps(result, allow_nan=False, separators=(",", ":")).encode()
    require(len(encoded) <= 250*1024**2, "Output size gate")
    with args.output.open("xb") as out:
        out.write(encoded)
