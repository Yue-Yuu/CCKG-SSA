"""Build the CCKG-SSA property graph from the case study tables."""
import json
import sys
from collections import Counter
from pathlib import Path

from prepare import DATA, read

GRAPH = DATA.parent / "graph"
RESULTS = DATA.parent / "results"


def build(root=None):
    nodes, edges = {}, []

    def node(key, kind, **attrs):
        nodes[key] = dict(_key=key, node_type=kind, **attrs)

    def edge(src, relation, dst, **attrs):
        # Preserve parallel edges for different runs and method roles.
        key = "__".join([src, relation, dst, attrs.get("run_id", ""), attrs.get("role", "")])
        edges.append(dict(_key=key, _from="nodes/" + src, _to="nodes/" + dst,
                          relation=relation, **attrs))

    def resource(key, data_type, public=True):
        node(key, "DataResource", records={})
        edge(key, "Has_Type", data_type)
        if public:
            edge(key, "Has_Source", "SpaceTrack")

    for kind in ("SpaceObject", "ObjectPair", "ConjunctionEvent"):
        node(kind, "DomainType")
    for kind in ("GPData", "SATCATData", "ConjunctionAssessmentData"):
        node(kind, "DataType")
    node("SpaceTrack", "DataSource", name="Space-Track")
    node("SGP4_CA", "MethodResource", name="SGP4 propagation and closest-approach search",
         gravity_model="WGS72", step_s=10, half_window_h=6, tolerance_s=1e-4, max_iterations=100)
    edge("SGP4_CA", "Applicable_To", "ObjectPair")
    for role in ("rA", "rB"):
        edge("SGP4_CA", "Has_Input_Type", "GPData", role=role)
    edge("SGP4_CA", "Has_Output_Type", "ConjunctionAssessmentData", role="result")

    event_pairs = {}
    for row in read(DATA / "events.csv"):
        a, b = row["object_a"], row["object_b"]
        pair = row["case"] or f"Pair_{a}_{b}"
        event = row["event_id"]
        event_pairs[event] = pair
        if pair not in nodes:
            node(pair, "ObjectPair", object_a=a, object_b=b)
            edge(pair, "Has_Type", "ObjectPair")
            for obj in (a, b):
                key = "SO_" + obj
                if key not in nodes:
                    node(key, "SpaceObject", object_id=obj)
                    edge(key, "Has_Type", "SpaceObject")
                edge(key, "Forms_Pair", pair)
            if int(row["cdm_count"]):
                node("ST_CA_" + pair, "ComputationNode", task="ST-CA")
                edge(pair, "Has_Assessment", "ST_CA_" + pair)
                resource("CDM_" + pair, "ConjunctionAssessmentData")
        node(event, "ConjunctionEvent", reference_tca=row["reference_tca"])
        edge(event, "Has_Type", "ConjunctionEvent")
        edge(pair, "Has_Event", event)

    gp, cdm = {}, {}
    if root:
        gp = {r["GP_ID"]: r for r in read(root / "gp_history_targeted/gp_history_all_targets.csv")}
        path = root / "spacetrack_cdm_public_20260905_20261005/cdm_public_unique_cdm.csv"
        cdm = {r["CDM_ID"]: r for r in read(path)}

    for row in read(DATA / "gp_versions.csv"):
        obj, version = row["object_id"], row["version"]
        if "SO_" + obj not in nodes:
            continue
        key = "GP_" + obj
        if key not in nodes:
            resource(key, "GPData")
            edge("SO_" + obj, "Has_GP", key)
        if root:
            raw = gp[row["gp_id"]]
            row.update(tle1=raw["TLE_LINE1"], tle2=raw["TLE_LINE2"])
        nodes[key]["records"][version] = row

    for row in read(DATA / "satcat_index.csv"):
        obj = row["object_id"]
        if "SO_" + obj not in nodes:
            continue
        key = "SATCAT_" + obj
        resource(key, "SATCATData")
        nodes[key]["records"][obj] = row
        edge("SO_" + obj, "Has_SATCAT", key)

    for row in read(DATA / "cdm_index.csv"):
        pair, cid = event_pairs[row["event_id"]], row["cdm_id"]
        if root:
            raw = cdm[cid]
            row.update(created=raw["CREATED"], predicted_tca=raw["TCA"],
                       miss_distance_km=float(raw["MIN_RNG"]) / 1000)
        nodes["CDM_" + pair]["records"][cid] = row
        edge("ST_CA_" + pair, "Has_Output", "CDM_" + pair, run_id=cid, record_id=cid)

    for kind, filename in [("historical", "historical_assessments.csv"),
                           ("additional", "additional_runs.csv")]:
        for row in read(RESULTS / filename):
            pair, run = row["case"], row["run_id"]
            task, output = "CA_" + pair, "Results_" + pair
            if task not in nodes:
                node(task, "ComputationNode", task="CA")
                edge(pair, "Has_Assessment", task)
                edge(task, "Has_Method", "SGP4_CA")
                resource(output, "ConjunctionAssessmentData", public=False)
            for side, role in [("a", "rA"), ("b", "rB")]:
                key = "GP_" + row["object_" + side]
                version = row["version_" + side]
                assert nodes[key]["records"][version]["gp_id"] == row["gp_id_" + side]
                edge(task, "Has_Input", key, run_id=run, role=role, record_id=version)
            nodes[output]["records"][run] = dict(
                event_id=row["event_id"], run_kind=kind, prediction_time=row["prediction_time"],
                predicted_tca=row["predicted_tca"], miss_distance_km=float(row["miss_distance_km"]),
                relative_speed_km_s=float(row["relative_speed_km_s"]))
            edge(task, "Has_Output", output, run_id=run, role="result", record_id=run)
    return list(nodes.values()), edges


if __name__ == "__main__":
    nodes, edges = build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    GRAPH.mkdir(exist_ok=True)
    stats = {}
    for name, docs, field in [("nodes", nodes, "node_type"), ("edges", edges, "relation")]:
        counts = Counter(doc[field] for doc in docs)
        stats[name] = dict(total=len(docs), types=counts)
        with (GRAPH / f"{name}.jsonl").open("w", encoding="utf-8") as f:
            for doc in docs:
                print(json.dumps(doc), file=f)
    report = json.dumps(stats, indent=2)
    (GRAPH / "statistics.json").write_text(report, encoding="utf-8")
    print(report)
