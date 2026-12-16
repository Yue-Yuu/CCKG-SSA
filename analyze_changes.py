"""Compare consecutive assessments and trace shared GP updates."""
import argparse
import csv
from collections import defaultdict
from itertools import pairwise

from build_graph import RESULTS
from extract_subgraph import assessments, load_graph
from prepare import utc


def compare(nodes, edges, threshold):
    inputs = defaultdict(dict)
    for e in edges:
        if e["relation"] == "Has_Input":
            inputs[e["_from"], e["run_id"]][e["role"]] = (e["_to"], e["record_id"])

    histories = defaultdict(list)
    for pair, run, result in assessments(nodes, edges):
        if result["run_kind"] == "historical":
            histories[pair, run[0], result["event_id"]].append((utc(result["prediction_time"]),
                                                               run, result["miss_distance_km"]))

    changes, updates = [], defaultdict(list)
    for (pair, task, event), history in sorted(histories.items()):
        for (_, before, d1), (_, after, d2) in pairwise(sorted(history)):
            delta = d2 - d1
            selected = abs(delta) >= threshold
            row = dict(pair=pair, event_id=event, previous_run=before[1], current_run=after[1],
                       previous_km=d1, current_km=d2, change_km=delta, selected=selected)
            for role in ("rA", "rB"):
                old, new = inputs[before][role], inputs[after][role]
                row[role + "_before"] = nodes[old[0]]["_key"] + "/" + old[1]
                row[role + "_after"] = nodes[new[0]]["_key"] + "/" + new[1]
                row[role + "_changed"] = old != new
                if selected and old != new:
                    updates[old, new].append((pair, event, before[1], after[1], role))
            changes.append(row)

    shared = []
    for (old, new), occurrences in sorted(updates.items()):
        if len({x[0] for x in occurrences}) < 2 or old[0] != new[0]:
            continue
        resource = nodes[old[0]]
        records = resource["records"]
        for pair, event, before, after, role in occurrences:
            shared.append(dict(resource=resource["_key"], old_version=old[1], new_version=new[1],
                               old_gp_id=records[old[1]]["gp_id"], new_gp_id=records[new[1]]["gp_id"],
                               pair=pair, event_id=event, previous_run=before, current_run=after, role=role))
    return changes, shared


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arango", action="store_true")
    parser.add_argument("--threshold", type=float, default=5.0, help="Absolute change in km")
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)
    changes, shared = compare(*load_graph(args.arango), args.threshold)
    for filename, rows, fields in [
        ("assessment_changes.csv", changes, changes[0].keys()),
        ("shared_gp_updates.csv", shared, "resource old_version new_version old_gp_id new_gp_id "
         "pair event_id previous_run current_run role".split())]:
        with (RESULTS / filename).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
    print(len(changes), "comparisons,", sum(r["selected"] for r in changes), "selected")
    for r in changes:
        if r["selected"]:
            print(r["pair"], r["previous_run"], "->", r["current_run"], f'{r["change_km"]:+.3f} km')
    for r in shared:
        print(r["resource"], r["old_version"], "->", r["new_version"], r["pair"], r["role"])


if __name__ == "__main__":
    main()
