# CCKG-SSA

Python implementation of *Computation-Centric Knowledge Graph Modeling for
Space Situational Awareness*. The case study reconstructs historical
conjunction assessments, builds a property graph and traces GP updates across
object pairs. This is a historical research example. Do not use public TLEs
for operational conjunction screening.

## Run the case study

Use Python 3.12. In PyCharm, open the repository root, select a Python 3.12
interpreter and install the dependencies from `requirements.txt`. Run the
shared `CCKG-SSA` configuration or run `run_example.py` directly.
The example runs offline without a database after installation.

To run each step separately, use these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python prepare.py
python replay.py
python build_graph.py
python extract_subgraph.py --pair P3 --runs CA01 CA02 CA03 CA04
python analyze_changes.py
```

The example reproduces 32 historical assessments and two additional P3
runs. It builds a four-event graph with 38 nodes and 170 edges. It excludes
Space-Track assessment nodes and CDM records. Each step replaces its own
outputs. Rerun subsequent steps after changing inputs.

## Included data

GP and SATCAT data courtesy of U.S. Space Command (USSPACECOM), obtained
through [Space-Track.org](https://www.space-track.org/). Cite USSPACECOM
and Space-Track.org when using these data. See [Redistribution of Basic SSA
Information](https://www.space-track.org/documentation#/odr) and the
[user agreement](https://www.space-track.org/auth/createAccount).
The MIT license applies to the software only.

| File under `example/` | Contents |
|---|---|
| `gp_versions.csv` | 674 GP versions for nine objects, with GP identifiers, epochs and creation times |
| `used_tle.csv` | The 39 distinct TLE sets used in the 34 runs, keyed by GP_ID |
| `satcat_index.csv` | Four available SATCAT entries |
| `cases.csv` | Four local event labels, input order and approximate search centers in UTC |
| `historical_assessments.csv`, `additional_runs.csv` | Reference outputs for the offline example, including both input versions and GP identifiers |

The example uses each pair's first local SGP4 prediction of closest approach
rounded to the nearest minute as its search center. This reproduces the
input selection without distributing individual CDM times. The initial
prediction times therefore differ from those in the original replay.
All 34 input pairs match the study replay. The largest difference in
predicted TCA is below 0.1 ms and the largest distance difference is below
0.000001 km. The reference outputs are for comparison only.

## Reconstruct the study graph with your own CDM export

The original Space-Track `cdm_public` queries covered 5 September through
5 October 2026 UTC. We queried `CREATED` and `TCA` separately using the API
range `2026-09-05--2026-10-06`. The downloaded files have modification times
of 15:04:20 and 15:04:38 UTC on 5 October 2026, respectively. These times
approximate the download times. The snapshot predates the end of that day.

The two queries returned 2,962 and 2,855 rows. Their union contained 2,962
distinct messages after deduplication by `CDM_ID`. Message creation times
ranged from 5 September 12:03:47 to 5 October 12:29:58 UTC. TCAs ranged
from 5 September to 8 October 2026 because messages can precede the event.

Obtain your own authorized export. Combine the two query results into one
CSV with `CDM_ID`, `SAT_1_ID`, `SAT_2_ID` and `TCA`. Keep this file outside
the repository. Run the following commands and repeat the analysis above.

```sh
python prepare.py "../cdm.csv"
python replay.py
python build_graph.py
```

Preparation deduplicates by CDM_ID. The original snapshot yielded 873
objects, 465 pairs and 466 events. A later export may differ. The bundled
TLE subset supports the original four cases only. If the selected GP inputs
change, use your own complete exports in the directory layout below.

```sh
python prepare.py "../raw"
python replay.py "../raw"
python build_graph.py "../raw"
```

| File under the data directory | Required columns |
|---|---|
| `spacetrack_cdm_public_20260905_20261005/cdm_public_unique_cdm.csv` | CDM_ID, SAT_1_ID, SAT_2_ID, TCA. Include CREATED and MIN_RNG (m) for the enriched graph. |
| `gp_history_targeted/gp_history_all_targets.csv` | NORAD_CAT_ID, GP_ID, CREATION_DATE, EPOCH, TLE_LINE1, TLE_LINE2 |
| `satcat_data/satcat_five_objects.csv` | NORAD_CAT_ID, SATNAME, COUNTRY |

Use one row per CDM_ID from the union described above. Use the GP history for 1 September through 6 October 2026
for 7350, 9486, 21876, 25730, 25758, 37067, 41146, 54619 and 270144.
The SATCAT export covers the five objects in the case study, with four
available entries. The scripts expect these preselected exports. A new
download may differ from the study snapshot and change local version numbers.

The input order is P1 (25730, 54619), P2 (54619, 25758), P3 (25758, 41146)
and P4 (41146, 270144). The first and second objects use roles rA and rB.

## Preparation and replay

For CDM imports, a gap greater than 120 s between consecutive predicted TCAs for a pair
starts a new event. The reference TCA is the middle value in sorted order,
using the later middle value for even counts. For raw GP exports, the script groups identical
TLE pairs per object and uses the earliest creation time as the version's
availability time. It assigns version numbers in order of availability.

The first run uses the latest GP versions available 72 hours before the
reference TCA. Each subsequent update before that TCA triggers another run.
The five files in `data/` link CDM IDs to events, list SATCAT entries, map
versions to GP IDs and epochs, and identify both inputs for each run.
Use `case` and `run_id` together to identify a local run.

The replay uses SGP4 with WGS-72. It samples separation every 10 s within
six hours of the reference TCA on either side, starting no earlier than the
prediction time. It selects the local minimum nearest the reference TCA.
A golden-section search minimizes squared separation between neighboring
samples until the interval is at most 0.0001 s or 100 iterations have elapsed.

- `results/historical_assessments.csv` contains 32 historical runs in the
  study snapshot. Filter by P3 for the nine rows in Table 2.
- `results/additional_runs.csv` contains two P3 runs at the CA03 reference
  time. Starting with CA02, CA03_01 replaces only role rB and CA03_02
  replaces only role rA with the corresponding CA03 input.

**Numerical note.** For CA03_01 the earlier 0.01 s grid produced 1.669771 km
(1.670 km in Figure 4). The common golden-section search used here gives
1.668630 km (1.669 km). CA03_02 rounds to 16.194 km with either method.

## Graph structure

`build_graph.py` writes `nodes.jsonl`, `edges.jsonl` and `statistics.json`
in `graph/`. The graph uses GP identifiers, local results and any supplied CDM identifiers. To include TLEs, CDM creation times, predicted TCAs and public
miss distances converted to km, run `python build_graph.py "../raw"`.
This replaces the same files. Keep enriched exports local.

With the original CDM snapshot, the study graph has 2,763 nodes of nine types and 7,714 edges of 13 types.
Each node has a unique `_key` and a `node_type`. Each edge has a `relation`,
a source `_from` and a target `_to`.

| Source | Relation | Target |
|---|---|---|
| SpaceObject | Forms_Pair | ObjectPair |
| ObjectPair | Has_Event | ConjunctionEvent |
| SpaceObject | Has_GP, Has_SATCAT | DataResource |
| SpaceObject, ObjectPair, ConjunctionEvent | Has_Type | DomainType |
| DataResource | Has_Type | DataType |
| DataResource | Has_Source | DataSource |
| MethodResource | Applicable_To | DomainType |
| MethodResource | Has_Input_Type, Has_Output_Type | DataType |
| ObjectPair | Has_Assessment | ComputationNode |
| ComputationNode | Has_Method | MethodResource |
| ComputationNode | Has_Input, Has_Output | DataResource |

A computation node groups runs by pair and task. Each input or output edge
identifies the run by `run_id` and selects `records[record_id]` in the target
resource. Imported Space-Track assessments use CDM IDs. Local outputs store the event and run kind.

## Queries and local analysis

The last two commands in the first example use the JSONL files. To query
ArangoDB, start the server, import the graph and use the same commands with
`--arango`. Tested with ArangoDB Community 3.11.14.

```powershell
python import_arangodb.py
python extract_subgraph.py --arango --pair P3 --runs CA01 CA02 CA03 CA04
python analyze_changes.py --arango
```

The default server is http://127.0.0.1:8529. The scripts prompt for the root
password unless ARANGO_PASSWORD is set. ARANGO_URL, ARANGO_USER and
ARANGO_DB override the defaults. Import requires access to _system and
permission to create the database if missing. Use a dedicated database
(default `cckg_ssa`). The named graph `CCKG_SSA` uses collections `nodes` and
`edges`. Use a separate database for each dataset. Reimport replaces only documents with matching keys.

AQL retrieves graph documents. Python selects runs, traces dependencies
and compares results. This AQL query also retrieves the version and role of
object 41146 directly from the graph.

```aql
FOR c IN ["CA_P3", "CA_P4"]
  FOR v, e IN 1..1 OUTBOUND CONCAT("nodes/", c) GRAPH "CCKG_SSA"
    FILTER e.relation == "Has_Input" AND v._key == "GP_41146"
    SORT c, e.run_id
    RETURN [c, e.run_id, e.role, e.record_id, v.records[e.record_id].gp_id]
```

- `results/local_subgraph.json` contains the selected runs and upstream
  producers matched by resource and record ID. Resource attributes remain
  intact. The input and output edges identify the selected records.
  Omit `--runs` for all historical runs of a pair. Use `--event` to limit
  selection to an event. Append CA03_01 and CA03_02 to the four run IDs
  to include the additional assessments in Figure 4.
- `results/assessment_changes.csv` lists the 28 consecutive historical
  comparisons, grouped by computation node and event and ordered by
  reference time. The script subtracts the earlier distance from the later
  one before rounding. The default absolute threshold is 5 km.
- `results/shared_gp_updates.csv` lists version transitions shared across
  selected pairs. The study snapshot gives P3 CA02 to CA03 and P4 CA01 to
  CA02. Both use the V39 to V40 update of GP_41146 in different roles.
