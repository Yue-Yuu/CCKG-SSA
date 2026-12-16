"""Run the four-event example using the current Python interpreter."""
from pathlib import Path
from subprocess import run
from sys import executable

if __name__ == "__main__":
    for command in (
        ["prepare.py"],
        ["replay.py"],
        ["build_graph.py"],
        ["extract_subgraph.py", "--pair", "P3", "--runs", "CA01", "CA02", "CA03", "CA04"],
        ["analyze_changes.py"],
    ):
        run([executable, *command], cwd=Path(__file__).resolve().parent, check=True)
