# CCKG-SSA

Code and example data for the paper *Computation-Centric Knowledge Graph Modeling for Space Situational Awareness*.

## Installation

Python 3.12

```bash
pip install -r requirements.txt
```

## Usage

Run the complete example:

```bash
python run_example.py
```

Or run each step separately:

```bash
python prepare.py
python replay.py
python build_graph.py
python extract_subgraph.py --pair P3 --runs CA01 CA02 CA03 CA04
python analyze_changes.py
```

To import the graph into ArangoDB:

```bash
python import_arangodb.py
```

## Data

The `example/` directory contains GP version identifiers, TLEs, SATCAT data, and the results of 32 historical assessments and two additional computations.

GP and SATCAT data were obtained from USSPACECOM through [Space-Track.org](https://www.space-track.org/).

The CDM data were downloaded on 5 October 2026 from the `cdm_public` class. Both `CREATED` and `TCA` queries covered 5 September to 5 October 2026 (UTC). Duplicate records were removed using `CDM_ID`.

CDM records are not included in this repository. To reconstruct the full graph, obtain the CDM data from Space-Track and run:

```bash
python prepare.py path/to/cdm.csv
python replay.py
python build_graph.py
```

The CSV file should include `CDM_ID`, `SAT_1_ID`, `SAT_2_ID`, and `TCA`.

## License

The source code is released under the MIT License.
Space-Track data are subject to the [Space-Track User Agreement](https://www.space-track.org/auth/createAccount).
