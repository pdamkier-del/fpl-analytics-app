"""Audit captured public FPL data before considering a PL-only fallback.

This program emits coverage and benchmark evidence. It does not emit MM or PM inputs.
"""
import argparse
from collections import Counter
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def benchmark(snapshot):
    players = [p for p in snapshot["elements"] if p.get("form") is not None
               and p.get("ep_next") is not None]
    scopes = {
        "all_numeric": players,
        "available": [p for p in players if p["status"] == "a"],
        "available_positive_form": [p for p in players if p["status"] == "a"
                                    and Decimal(str(p["form"])) > 0],
    }
    return {
        label: {
            "rows": len(rows),
            "equal": sum(Decimal(str(p["form"])) == Decimal(str(p["ep_next"])) for p in rows),
        }
        for label, rows in scopes.items()
    }


def coverage(events, fixtures, round_dir):
    weeks = []
    for event in events:
        gw = event["id"]
        matches = {f["id"]: f for f in fixtures if f["event"] == gw}
        if not (event["finished"] or any(f["finished_provisional"] for f in matches.values())):
            continue
        path = round_dir / f"gw{gw}.json"
        if not path.is_file():
            raise ValueError(f"Missing official GW{gw} snapshot")
        starts = Counter()
        keys = set()
        for row in read(path)["elements"]:
            explanations = row["explain"]
            stats = row["stats"]
            if len(explanations) != 1:
                if stats["minutes"] or stats["starts"]:
                    raise ValueError(f"GW{gw} active aggregate requires fixture-level minutes and starts")
                continue
            fixture = explanations[0]["fixture"]
            key = row["id"], fixture
            if fixture not in matches or key in keys:
                raise ValueError(f"Invalid GW{gw} player-fixture association")
            keys.add(key)
            starts[fixture] += stats["starts"]
        if set(starts) != set(matches) or any(n != 22 for n in starts.values()):
            raise ValueError(f"GW{gw} lacks complete starting lineups in the official data")
        final = event["finished"] and event["data_checked"] and all(f["finished"] for f in matches.values())
        weeks.append({"gw": gw, "fixture_count": len(matches), "player_fixture_count": len(keys),
                      "final": final, "labels_sha256": digest(path)})
    return weeks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--round-dir", type=Path, required=True)
    parser.add_argument("--archive", action="append", nargs=3, metavar=("NAME", "BOOTSTRAP", "MANIFEST"), default=[])
    args = parser.parse_args()
    snapshot = read(args.bootstrap)
    fixtures = read(args.fixtures)
    benchmarks = {"current": {"sha256": digest(args.bootstrap), **benchmark(snapshot)}}
    for name, file, manifest in args.archive:
        path = Path(file)
        expected = read(Path(manifest))["files"]["official-bootstrap.json.gz"]
        if digest(path) != expected:
            raise ValueError(f"Frozen bootstrap checksum mismatch: {name}")
        benchmarks[name] = {"sha256": expected, **benchmark(read(path))}
    upcoming = next(e["id"] for e in snapshot["events"] if e["is_next"])
    weeks = coverage(snapshot["events"], fixtures, args.round_dir)
    print(json.dumps({
        "scope": "Official PL source audit only",
        "fixtures_sha256": digest(args.fixtures),
        "rounds": weeks,
        "upcoming_fixtures": {
            gw: sum(f["event"] == gw for f in fixtures)
            for gw in range(upcoming, upcoming + 6)
        },
        "benchmark": benchmarks,
        "outside_pl_player_load": "unknown",
        "provider_ratings": "unavailable",
        "formations_and_tactical_positions": "unavailable",
        "production_model_executed": False,
    }, indent=2))


if __name__ == "__main__":
    main()
