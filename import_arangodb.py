"""Import the two JSONL files into a dedicated ArangoDB database."""
import json
import os
from getpass import getpass

from arango import ArangoClient

from build_graph import GRAPH


def main():
    client = ArangoClient(hosts=os.getenv("ARANGO_URL", "http://127.0.0.1:8529"))
    user = os.getenv("ARANGO_USER", "root")
    password = os.getenv("ARANGO_PASSWORD")
    if password is None:
        password = getpass("ArangoDB password: ")
    name = os.getenv("ARANGO_DB", "cckg_ssa")
    system = client.db("_system", username=user, password=password)
    if not system.has_database(name):
        system.create_database(name)
    db = client.db(name, username=user, password=password)
    if not db.has_graph("CCKG_SSA"):
        db.create_graph("CCKG_SSA", edge_definitions=[{
            "edge_collection": "edges", "from_vertex_collections": ["nodes"],
            "to_vertex_collections": ["nodes"]}])

    for collection in ("nodes", "edges"):
        with (GRAPH / f"{collection}.jsonl").open(encoding="utf-8") as f:
            docs = [json.loads(line) for line in f]
        result = db.collection(collection).import_bulk(docs, on_duplicate="replace")
        if result["errors"]:
            raise RuntimeError(result["details"])
        count = db.collection(collection).count()
        print(collection, count)
        if count != len(docs):
            raise ValueError("Unexpected count. Use a dedicated database for this dataset.")


if __name__ == "__main__":
    main()
