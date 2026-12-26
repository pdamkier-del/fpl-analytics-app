"""Offline D10 parity against PR91 Data Laboratory's five published RMSE rows."""
import json
from pathlib import Path
import resource
import runpy
import signal
import subprocess
import sys
import tempfile

from model_lab.d10.contract import MM_SOURCE, minimal, require

EXPECTED = {
    "2022-23": (26505, 12020, "26.05 24.57 23.62 23.94"),
    "2023-24": (29725, 12777, "23.25 22.16 21.66 21.88"),
    "2024-25": (27283, 11590, "25.70 24.28 23.13 23.18"),
    "2025-26": (29747, 12346, "24.43 23.74 22.61 22.60"),
    "2026-27": (7506, 2949, "24.80 23.77 23.42 23.92"),
}


def check(module, season, rows):
    # Proxy-time development data are isolated from official-ID origin exports.
    freeze = max(r["known"] for r in rows) + 1
    frozen = minimal(module, mode="freeze", rows=rows, freeze=freeze)
    fit = frozen["fit"]
    rmse = " ".join(format(fit["results"][arm]["rmse"], ".2f") for arm in "ABCD")
    require((len(rows), fit["test"], rmse) == EXPECTED[season], "PR91 cohort mismatch")
    print(season, len(rows), fit["test"], rmse, flush=True)


if __name__ == "__main__":
    signal.alarm(1800)
    module = Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp)/"core.sqlite"
        runpy.run_path("scripts/restore_core_checkpoint.py")["restore"](db)
        source = subprocess.check_output(["git", "show", MM_SOURCE+":model_lab/data_lab/export.py"])
        script = Path(tmp)/"export.py"
        script.write_bytes(source)
        pr91 = runpy.run_path(str(script))
        cohorts = list(pr91["core_datasets"](db, {}, {}))
        cohorts.append(pr91["live_dataset"](Path("app/model-lab/archive")))
        require({s for s, _ in cohorts} == EXPECTED.keys(), "Missing cohort")
        for season, rows in cohorts:
            check(module, season, rows)
        print("Peak KiB parent/child", *(resource.getrusage(w).ru_maxrss for w in
                                         (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)))
