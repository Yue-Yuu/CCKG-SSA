"""Select runs, trace upstream data references and export a local graph."""
import argparse
import json
from collections import defaultdict

from build_graph import GRAPH, RESULTS


def load_graph(arango=False):
    if arango:
        import os
        from getpass import getpass
        from arango import ArangoClient

        client = ArangoClient(hosts=os.getenv("ARANGO_URL", "http://127.0.0.1:8529"))
        password = os.getenv("ARANGO_PASSWORD")
        db = client.db(os.getenv("ARANGO_DB", "cckg_ssa"), username=os.getenv("ARANGO_USER", "root"),
                       password=getpass("ArangoDB password: ") if password is None else password)
        nodes = db.aql.execute('FOR v IN nodes RETURN UNSET(v, "_id", "_rev")')
        edges = db.aql.execute('FOR e IN edges RETURN UNSET(e, "_id", "_rev")')
    else:
        def rows(name):
            with (GRAPH / name).open(encoding="utf-8") as f:
                yield from map(json.loads, f)
        nodes, edges = rows("nodes.jsonl"), rows("edges.jsonl")
    return {"nodes/" + v["_key"]: v for v in nodes}, list(edges)


def assessments(nodes, edges):
    """Resolve output records through the pair and its CA node."""
    pairs = {e["_to"]: nodes[e["_from"]]["_key"] for e in edges
             if e["relation"] == "Has_Assessment"}
    for e in edges:
        c = e["_from"]
        if e["relation"] == "Has_Output" and nodes[c].get("task") == "CA":
            result = nodes[e["_to"]]["records"][e["record_id"]]
            yield pairs[c], (c, e["run_id"]), result


def extract(nodes, edges, selected):
    runs = set(selected)
    if not runs:
        raise ValueError("No matching runs")

    # Match both the resource and the record/version, regardless of role.
    producers, inputs = defaultdict(set), defaultdict(list)
    for e in edges:
        if e["relation"] in ("Has_Input", "Has_Output"):
            run = (e["_from"], e["run_id"])
            ref = (e["_to"], e["record_id"])
            if e["relation"] == "Has_Output":
                producers[ref].add(run)
            else:
                inputs[run].append(ref)
    pending = list(runs)
    while pending:
        for ref in inputs[pending.pop()]:
            for upstream in producers[ref] - runs:
                runs.add(upstream)
                pending.append(upstream)

    tasks = {c for c, j in runs}
    keep = set(tasks)
    local = []
    for e in edges:
        a, b, rel = e["_from"], e["_to"], e["relation"]
        if ((rel in ("Has_Input", "Has_Output") and (a, e["run_id"]) in runs)
                or (rel == "Has_Method" and a in tasks)
                or (rel == "Has_Assessment" and b in tasks)):
            local.append(e)
            keep.update((a, b))
            if rel == "Has_Output":
                event = nodes[b]["records"][e["record_id"]].get("event_id")
                if event:
                    keep.add("nodes/" + event)

    keep.update(e["_from"] for e in edges if e["relation"] == "Forms_Pair" and e["_to"] in keep)
    keep.update(e["_to"] for e in edges if e["relation"] == "Has_Type" and e["_from"] in keep)
    context = {"Forms_Pair", "Has_Event", "Has_GP", "Has_Type", "Applicable_To",
               "Has_Input_Type", "Has_Output_Type"}
    local.extend(e for e in edges if e["relation"] in context
                 and e["_from"] in keep and e["_to"] in keep)
    return {"runs": sorted(runs), "nodes": [nodes[k] for k in sorted(keep)],
            "edges": sorted(local, key=lambda e: e["_key"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arango", action="store_true")
    parser.add_argument("--pair", default="P3")
    parser.add_argument("--event")
    parser.add_argument("--runs", nargs="+", help="Explicit run IDs, or all historical runs if omitted")
    args = parser.parse_args()
    nodes, edges = load_graph(args.arango)
    selected = [run for pair, run, r in assessments(nodes, edges)
                if pair == args.pair and (not args.event or r["event_id"] == args.event)
                and (run[1] in args.runs if args.runs else r["run_kind"] == "historical")]
    if args.runs and set(args.runs) != {j for c, j in selected}:
        parser.error("A requested run was not found for this pair and event")
    graph = extract(nodes, edges, selected)
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / "local_subgraph.json"
    path.write_text(json.dumps(graph, indent=2, sort_keys=True), encoding="utf-8")
    print(len(selected), "selected,", len(graph["runs"]), "including upstream runs")
    print(len(graph["nodes"]), "nodes,", len(graph["edges"]), "edges saved to", path)


if __name__ == "__main__":
    main()
