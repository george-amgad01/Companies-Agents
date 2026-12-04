#!/usr/bin/env python3
"""Company Agent Platform — development runner.

Starts the Flask backend and Vite frontend for local development.
Run from the project root:

    py scripts\run_development.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def find_python():
    for cand in ["py", "python3", "python"]:
        path = __import__("shutil").which(cand)
        if path:
            return cand
    return None


def find_pip(venv_bin):
    pip = venv_bin / "pip.exe"
    if pip.exists():
        return str(pip)
    pip = venv_bin / "pip"
    if pip.exists():
        return str(pip)
    return "pip"


def main():
    python = find_python()
    if not python:
        print("Python not found. Install Python 3.11+ first.")
        return 1

    venv = BACKEND / ".venv"
    venv_bin = venv / "Scripts" if sys.platform == "win32" else venv / "bin"
    if not venv.exists():
        print("Creating virtual environment...")
        subprocess.run([python, "-m", "venv", str(venv)], check=True)

    pip = find_pip(venv_bin)
    print("Installing backend dependencies...")
    subprocess.run([pip, "install", "-r", "requirements.txt"], cwd=BACKEND, check=True)

    node_modules = FRONTEND / "node_modules"
    if not node_modules.exists():
        print("Installing frontend dependencies...")
        subprocess.run(["npm", "install"], cwd=FRONTEND, check=True)

    env_file = BACKEND / ".env"
    env_example = BACKEND / ".env.example"
    if not env_file.exists() and env_example.exists():
        env_file.write_text(env_example.read_text(encoding="utf-8"), encoding="utf-8")

    flask = venv_bin / ("flask.exe" if sys.platform == "win32" else "flask")

    print("Starting Flask backend on http://localhost:5000 ...")
    backend_proc = subprocess.Popen(
        [str(flask), "--app", "app", "run", "--debug"],
        cwd=BACKEND,
        env={**os.environ, "PYTHONPATH": str(BACKEND)},
    )

    print("Starting Vite frontend on http://localhost:5173 ...")
    frontend_proc = subprocess.Popen(["npm", "run", "dev"], cwd=FRONTEND)

    print("\nPlatform running.")
    print("  Backend:  http://localhost:5000")
    print("  Frontend: http://localhost:5173")
    print("  Health:   http://localhost:5000/api/health")
    print("\nPress Ctrl+C to stop both services.\n")

    try:
        backend_proc.wait()
        frontend_proc.wait()
    except KeyboardInterrupt:
        print("\nStopping services...")
        backend_proc.terminate()
        frontend_proc.terminate()
        backend_proc.wait()
        frontend_proc.wait()
        print("Stopped.")


if __name__ == "__main__":
    sys.exit(main())
