"""Prepare event, GP version and historical run indices for CCKG-SSA."""
import csv
import sys
from datetime import datetime, timedelta, timezone
from itertools import groupby
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
EXAMPLE = DATA.parent / "example"
# Keep the input roles in the order used in the paper.
PAIRS = {"P1": (25730, 54619), "P2": (54619, 25758),
         "P3": (25758, 41146), "P4": (41146, 270144)}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, fields, rows):
    with (DATA / name).open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(fields.split())
        writer.writerows(rows)


def utc(value):
    t = datetime.fromisoformat(value)
    return t.astimezone(timezone.utc) if t.tzinfo else t.replace(tzinfo=timezone.utc)


def prepare_events(records):
    pairs = {}
    for r in records:
        key = tuple(sorted((int(r["SAT_1_ID"]), int(r["SAT_2_ID"]))))
        pairs.setdefault(key, []).append((utc(r["TCA"]), r["CDM_ID"]))

    events, cdms, cases = [], [], []
    labels = {tuple(sorted(pair)): p for p, pair in PAIRS.items()}
    for (a, b), messages in sorted(pairs.items()):
        groups = [[]]
        for t, cid in sorted(messages):
            if groups[-1] and t - groups[-1][-1][0] > timedelta(seconds=120):
                groups.append([])
            groups[-1].append((t, cid))
        for group in groups:
            anchor = group[len(group) // 2][0]
            event = f"CE_{a}_{b}_{anchor:%Y%m%dT%H%M%S}"
            label = labels.get((a, b), "")
            first, second = PAIRS.get(label, (a, b))
            events.append((event, label, first, second, anchor, len(group)))
            cdms.extend((cid, event) for _, cid in group)
            if label:
                cases.append((label, event, anchor))
    write("events.csv", "event_id case object_a object_b reference_tca cdm_count", events)
    write("cdm_index.csv", "cdm_id event_id", cdms)
    print(len({x for pair in pairs for x in pair}), "objects,", len(pairs), "pairs,",
          len(events), "events,", len(cdms), "CDMs")
    return sorted(cases)


def prepare_gp(records):
    unique = {}
    for r in records:
        key = (int(r["NORAD_CAT_ID"]), r["TLE_LINE1"], r["TLE_LINE2"])
        row = (utc(r["CREATION_DATE"]), utc(r["EPOCH"]), r["GP_ID"])
        if key not in unique or row[0] < unique[key][0]:
            unique[key] = row

    versions, index = {}, []
    for (obj, _, _), row in unique.items():
        versions.setdefault(obj, []).append(row)
    for obj in sorted(versions):
        versions[obj].sort(key=lambda r: r[:2])
        for n, (created, epoch, gp_id) in enumerate(versions[obj], 1):
            index.append((obj, f"V{n}", gp_id, epoch, created))
    write("gp_versions.csv", "object_id version gp_id epoch creation_time", index)
    print(len(records), "GP records,", len(index), "versions for", len(versions), "objects")
    return versions


def prepare_runs(cases, versions):
    runs = []
    for label, event, anchor in cases:
        a, b = PAIRS[label]
        start = anchor - timedelta(hours=72)
        updates = sorted((t, obj, f"V{n}", gp_id) for obj in (a, b)
                         for n, (t, _, gp_id) in enumerate(versions[obj], 1) if t < anchor)
        current = {}
        count = 0
        for time, changes in groupby(updates, key=lambda row: max(start, row[0])):
            for _, obj, version, gp_id in changes:
                current[obj] = (version, gp_id)
            if a in current and b in current:
                count += 1
                runs.append((label, event, f"CA{count:02d}", time, a, *current[a], b, *current[b]))
        print(label, count, "historical runs")
    write("run_inputs.csv", "case event_id run_id prediction_time object_a version_a gp_id_a "
          "object_b version_b gp_id_b", runs)


def main(root=None):
    from shutil import copyfile
    DATA.mkdir(exist_ok=True)
    if root is None or root.is_file():
        for filename in ("gp_versions.csv", "satcat_index.csv"):
            copyfile(EXAMPLE / filename, DATA / filename)
        gp = {}
        for r in read(DATA / "gp_versions.csv"):
            gp.setdefault(int(r["object_id"]), []).append(
                (utc(r["creation_time"]), utc(r["epoch"]), r["gp_id"]))
        if root is None:
            examples = read(EXAMPLE / "cases.csv")
            cases = [(r["case"], r["event_id"], utc(r["search_center_utc"])) for r in examples]
            write("events.csv", "event_id case object_a object_b reference_tca cdm_count",
                  [(event, label, *PAIRS[label], anchor, 0) for label, event, anchor in cases])
            write("cdm_index.csv", "cdm_id event_id", [])
        else:
            messages = {r["CDM_ID"]: r for r in read(root)}
            cases = prepare_events(messages.values())
    else:
        cases = prepare_events(read(root / "spacetrack_cdm_public_20260905_20261005/cdm_public_unique_cdm.csv"))
        gp = prepare_gp(read(root / "gp_history_targeted/gp_history_all_targets.csv"))
        satcat = read(root / "satcat_data/satcat_five_objects.csv")
        write("satcat_index.csv", "object_id object_name country",
              [(r["NORAD_CAT_ID"], r["SATNAME"], r["COUNTRY"]) for r in satcat])
    prepare_runs(cases, gp)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
