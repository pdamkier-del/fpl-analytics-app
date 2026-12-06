"""Capture only official FPL data into a new private working directory."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen


API = "https://fantasy.premierleague.com/api/"


def capture(directory, entry=None):
    if directory.exists():
        raise FileExistsError(directory)

    def download(root, route, name):
        with urlopen(API+route,timeout=35) as response:
            payload = response.read()
        observed = datetime.now(timezone.utc).isoformat()
        document = json.loads(payload)
        path = root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(payload)
        return document, dict(url=API+route,observed_at=observed,sha256=hashlib.sha256(payload).hexdigest())

    with TemporaryDirectory(dir=directory.parent) as temp:
        root = Path(temp)/"capture"
        root.mkdir(mode=0o700)
        boot, b = download(root,"bootstrap-static/","bootstrap.json")
        fixtures,f = download(root,"fixtures/","fixtures.json")
        origin = next(e for e in boot["events"] if e["is_next"])
        latest = next(e for e in boot["events"] if e["is_current"])
        rounds={f["event"] for f in fixtures if f["event"] is not None
                and f["event"]<origin["id"] and f["finished_provisional"]}
        requests=[(f"event/{g}/live/",f"pl/gw{g}.json") for g in sorted(rounds)]
        if entry is not None:
            prefix=f"entry/{entry}/"
            requests.extend([(prefix+f"event/{latest['id']}/picks/","picks.json"),
                             (prefix+"transfers/","transfers.json"),(prefix+"history/","history.json")])
        with ThreadPoolExecutor(max_workers=4) as pool:
            captures=list(pool.map(lambda item:download(root,*item),requests))
        check,t = download(root,"bootstrap-static/","bootstrap-validation.json")
        event = next(e for e in check["events"] if e["is_next"])
        if any(event[k] != origin[k] for k in ("id","deadline_time")):
            raise ValueError("Official forecast window changed during capture")
        if datetime.fromisoformat(t["observed_at"])>=datetime.fromisoformat(origin["deadline_time"]):
            raise ValueError("Capture crossed the deadline")
        forecast_fields=("id","team","element_type","now_cost","status","news","news_added",
                         "chance_of_playing_next_round","can_transact")
        def catalogue(data):
            return {p["id"]:tuple(p[k] for k in forecast_fields) for p in data["elements"]}
        if catalogue(boot)!=catalogue(check):
            raise ValueError("Official player availability or prices changed during capture")
        (root/"cutoff.txt").write_text(t["observed_at"]+"\n")
        receipt={"bootstrap.json":b,"fixtures.json":f,"bootstrap-validation.json":t,
                 **{name:r for (_,name),(_,r) in zip(requests,captures)}}
        (root/"capture.json").write_text(json.dumps(receipt,indent=2))
        root.rename(directory)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--entry",type=int)
    args = parser.parse_args()
    capture(args.out,args.entry)


if __name__=="__main__":
    main()
