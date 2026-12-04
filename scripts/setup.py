#!/usr/bin/env python3
"""Company Agent Platform — setup helper.

Creates the Python virtual environment, installs backend dependencies,
installs frontend dependencies, and copies .env.example to .env if missing.
Run from the project root:

    py scripts\setup.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
ENV_EXAMPLE = BACKEND / ".env.example"
ENV_FILE = BACKEND / ".env"


def run(cmd, cwd=None, check=True):
    print(f"$ {cmd}" + (f" (in {cwd})" if cwd else ""))
    return subprocess.run(cmd, cwd=cwd, shell=True, check=check)


def ensure_backend_venv():
    venv = BACKEND / ".venv"
    if not venv.exists():
        print("Creating Python virtual environment...")
        run(f"{sys.executable} -m venv .venv", cwd=BACKEND)
    else:
        print("Python virtual environment already exists.")


def install_backend_deps():
    pip = BACKEND / ".venv" / "Scripts" / "pip.exe"
    if not pip.exists():
        pip = BACKEND / ".venv" / "bin" / "pip"
    print("Installing backend dependencies...")
    run(f'"{pip}" install -r requirements.txt', cwd=BACKEND)


def install_frontend_deps():
    node_modules = FRONTEND / "node_modules"
    if not node_modules.exists():
        print("Installing frontend dependencies...")
        run("npm install", cwd=FRONTEND)
    else:
        print("Frontend dependencies already installed.")


def create_env_file():
    if not ENV_FILE.exists() and ENV_EXAMPLE.exists():
        print("Creating backend/.env from .env.example...")
        ENV_FILE.write_text(ENV_EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        print("backend/.env already exists or .env.example missing.")


def main():
    ensure_backend_venv()
    install_backend_deps()
    install_frontend_deps()
    create_env_file()
    print("\nSetup complete. See RUN_AND_ENV.txt to run the platform.")


if __name__ == "__main__":
    main()
