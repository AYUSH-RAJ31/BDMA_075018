#!/usr/bin/env python3
"""Run every queries/*.js file in mongosh and save its JSON output.

Run:  python scripts/run_queries.py
Env:  MONGO_URI    (default mongodb://127.0.0.1:27017)
      MONGOSH_BIN  (default "mongosh"; set the full path if not on PATH)
"""

import os
import subprocess
import sys
from pathlib import Path

from env_utils import load_env

load_env()

ROOT = Path(__file__).resolve().parents[1]
QUERIES = ROOT / "queries"
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)

URI = os.environ.get("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGOSH = os.environ.get("MONGOSH_BIN", "mongosh")


def main():
    files = sorted(QUERIES.glob("*.js"))
    if not files:
        sys.exit(f"no .js files found in {QUERIES}")
    for path in files:
        proc = subprocess.run(
            [MONGOSH, URI, "--quiet", "--file", str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            print(f"FAILED: {path.name}")
            print(proc.stdout)
            print(proc.stderr)
            sys.exit(proc.returncode)
        target = OUTPUTS / f"{path.stem}.json"
        target.write_text(proc.stdout, encoding="utf-8")
        lines = proc.stdout.count("\n") + 1
        print(f"{path.name:28s} -> {target.relative_to(ROOT)} ({lines} lines)")
        if proc.stderr.strip():
            # mongosh prints connection warnings on stderr; surface them.
            print("  stderr:", proc.stderr.strip().splitlines()[0])


if __name__ == "__main__":
    main()
