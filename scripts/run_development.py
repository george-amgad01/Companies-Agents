#!/usr/bin/env python3
"""Company Agent Platform — safe demo/development startup.

Run from the project root:

    py scripts\\run_development.py

It checks configuration, applies migrations, seeds DEMO_DATA idempotently,
starts Flask + Vite + the outbox worker, waits for health, and prints the demo
identities. It refuses to seed or enable demo identity headers in production.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
DEMO_DB = BACKEND / "data" / "demo_platform.db"


def find_python() -> str | None:
    for candidate in ("py", "python3", "python"):
        if shutil.which(candidate):
            return candidate
    return None


def venv_python() -> Path:
    scripts = BACKEND / ".venv" / ("Scripts" if sys.platform == "win32" else "bin")
    return scripts / ("python.exe" if sys.platform == "win32" else "python")


def demo_env() -> dict[str, str]:
    env = dict(os.environ)
    env.setdefault("AUTH_MODE", "development")
    if env["AUTH_MODE"].strip().lower() != "development":
        # Never seed demo data or dev identities into a production-like process.
        env["DEMO_SEED_ON_START"] = "0"
        return env
    DEMO_DB.parent.mkdir(parents=True, exist_ok=True)
    env.setdefault("DATABASE_URL", f"sqlite:///{DEMO_DB.as_posix()}")
    env["DEMO_SEED_ON_START"] = "1"
    # Use the deterministic demo engine for email samples unless the developer
    # explicitly supplied credentials and opted into live analysis.
    env.setdefault("EMAIL_AGENT_LLM_ENABLED", "false")
    return env


def wait_for_health(url: str, timeout: int = 45) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(1)
    return False


def main() -> int:
    python = find_python()
    if not python:
        print("Python not found. Install Python 3.11+ first.")
        return 1

    venv = BACKEND / ".venv"
    if not venv.exists():
        print("Creating virtual environment...")
        subprocess.run([python, "-m", "venv", str(venv)], check=True)

    py = str(venv_python())
    pip = str(venv_python().with_name("pip.exe" if sys.platform == "win32" else "pip"))
    env = demo_env()

    print("Installing backend dependencies (if needed)...")
    subprocess.run([pip, "install", "-r", "requirements.txt"], cwd=BACKEND, check=True, env=env)

    node_modules = FRONTEND / "node_modules"
    if not node_modules.exists():
        print("Installing frontend dependencies...")
        subprocess.run(["npm", "install"], cwd=FRONTEND, check=True, env=env)

    env_file = BACKEND / ".env"
    example = BACKEND / ".env.example"
    if not env_file.exists() and example.exists():
        env_file.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")

    if env["AUTH_MODE"].strip().lower() != "development":
        print("DEMO startup refused: AUTH_MODE must be development.")
        print("Use the production deployment procedure instead.")
        return 2

    print("Applying migrations...")
    subprocess.run([py, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True, env=env)

    print("Seeding DEMO_DATA (idempotent)...")
    seed = subprocess.run(
        [py, "seed_demo.py"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    print(seed.stdout.strip())
    if seed.returncode != 0:
        print("Seeding failed:", seed.stderr.strip())
        return 1

    print("Starting Flask backend on http://localhost:5000 ...")
    flask = str(venv_python().with_name("flask.exe" if sys.platform == "win32" else "flask"))
    backend_proc = subprocess.Popen(
        [flask, "--app", "app", "run", "--debug"], cwd=BACKEND, env=env
    )

    print("Starting outbox worker ...")
    worker_proc = subprocess.Popen(
        [py, "-m", "app.services.leave_outbox_worker"], cwd=BACKEND, env=env
    )

    print("Starting Vite frontend on http://localhost:5173 ...")
    frontend_proc = subprocess.Popen(["npm", "run", "dev"], cwd=FRONTEND, env=env)

    healthy = wait_for_health("http://localhost:5000/api/health")
    print("\nBackend health:", "OK" if healthy else "NOT READY (check terminal output)")

    identities = [
        "demo-employee (employee) — submit/view own leave requests",
        "demo-hr (hr_operator, hr_admin) — HR review, appeals, policies, autonomy",
        "demo-admin (platform_admin) — operational status/metrics only",
    ]
    print("\nDemo environment ready.")
    print("  Backend:  http://localhost:5000")
    print("  Frontend: http://localhost:5173/#/agents/vacation_requests")
    print("  Health:   http://localhost:5000/api/health")
    print("  Database:", env["DATABASE_URL"])
    print("  Identities (selectable in the Leave Management UI):")
    for item in identities:
        print("    -", item)
    print("\nPress Ctrl+C to stop all services.\n")

    try:
        backend_proc.wait()
    except KeyboardInterrupt:
        print("\nStopping services...")
        for proc in (frontend_proc, worker_proc, backend_proc):
            proc.terminate()
        for proc in (frontend_proc, worker_proc, backend_proc):
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        print("Stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
