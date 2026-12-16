"""Replay the historical assessments and the two P3 input substitutions."""
import csv
import sys
from pathlib import Path

import pandas as pd
from sgp4.api import Satrec, WGS72

from conjunction import closest_approach
from prepare import DATA, EXAMPLE, read


def additional_runs(history):
    p3 = {r["run_id"]: r for r in history if r["case"] == "P3"}
    before, after = p3["CA02"], p3["CA03"]
    for role, name in [("b", "CA03_01"), ("a", "CA03_02")]:
        run = dict(before, run_id=name, prediction_time=after["prediction_time"])
        for field in ("version_", "gp_id_"):
            run[field + role] = after[field + role]
        yield run


def main(root):
    records = read(root / "gp_history_targeted/gp_history_all_targets.csv" if root else EXAMPLE / "used_tle.csv")
    gp = {row["GP_ID"]: row for row in records}
    anchors = {r["event_id"]: pd.Timestamp(r["reference_tca"]) for r in read(DATA / "events.csv")}
    history = read(DATA / "run_inputs.csv")

    def satellite(gp_id):
        record = gp[gp_id]
        return Satrec.twoline2rv(record["TLE_LINE1"], record["TLE_LINE2"], WGS72)

    results = DATA.parent / "results"
    results.mkdir(exist_ok=True)
    fields = [*history[0], "predicted_tca", "miss_distance_km", "relative_speed_km_s"]
    for filename, runs in [("historical_assessments.csv", history),
                           ("additional_runs.csv", additional_runs(history))]:
        with (results / filename).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for run in runs:
                tca, distance, speed = closest_approach(
                    satellite(run["gp_id_a"]), satellite(run["gp_id_b"]),
                    anchors[run["event_id"]], pd.Timestamp(run["prediction_time"]))
                writer.writerow(dict(run, predicted_tca=tca, miss_distance_km=distance,
                                     relative_speed_km_s=speed))
                print(run["case"], run["run_id"], tca, f"{distance:.3f} km", f"{speed:.5f} km/s")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
