"""Rebuild the released study and paper from the archived data."""

import argparse
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download", action="store_true", help="Fetch GrapheneM if missing"
    )
    args = parser.parse_args()
    for step in [
        ["study.py"] + (["--download"] if args.download else []),
        ["examples.py"],
        ["figures.py"],
        ["-m", "pytest", "-q"],
        ["paper.py"],
    ]:
        subprocess.run(
            [sys.executable, *step], cwd=Path(__file__).resolve().parent, check=True
        )
