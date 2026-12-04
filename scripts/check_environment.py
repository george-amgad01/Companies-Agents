#!/usr/bin/env python3
"""Company Agent Platform — environment check.

Verifies Python, Node.js, npm, and required files are present before setup.
Run from the project root:

    py scripts\check_environment.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def check(cmd, label):
    path = shutil.which(cmd)
    ok = path is not None
    print(f"{'OK ' if ok else 'MISS'} {label}: {path or 'not found'}")
    return ok


def check_file(path, label):
    ok = path.exists()
    print(f"{'OK ' if ok else 'MISS'} {label}: {path}")
    return ok


def main():
    print("Company Agent Platform — environment check\n")
    results = []
    results.append(check("py", "Python launcher (Windows)") or check("python3", "Python 3") or check("python", "Python"))
    results.append(check("node", "Node.js"))
    results.append(check("npm", "npm"))
    results.append(check_file(BACKEND / "requirements.txt", "backend/requirements.txt"))
    results.append(check_file(FRONTEND / "package.json", "frontend/package.json"))
    results.append(check_file(ROOT / "docker-compose.yml", "docker-compose.yml"))
    print()
    if all(results):
        print("Environment check passed.")
        return 0
    print("Environment check FAILED — install missing tools before setup.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
