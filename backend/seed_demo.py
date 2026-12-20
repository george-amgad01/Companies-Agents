#!/usr/bin/env python3
"""Seed development/demo data into the configured database.

Run from D:\\Agent\\backend:

    python seed_demo.py                 # seed durable data (idempotent)
    python seed_demo.py --reset         # remove only DEMO_DATA-owned rows
    python seed_demo.py --include-memory  # also seed Agent 03's in-memory store

Refuses to run when AUTH_MODE=production.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="delete only demo-owned rows")
    parser.add_argument(
        "--include-memory",
        action="store_true",
        help="also seed Agent 03's in-memory store (only affects this process)",
    )
    args = parser.parse_args()

    from app.config.settings import get_settings
    from app.core.exceptions import CompanyAgentError
    from app.demo.seed import demo_identities, reset_demo_data, seed_all_demo_data

    if get_settings().auth.mode.strip().lower() == "production":
        print("REFUSED: demo seeding is disabled in production (AUTH_MODE=production).")
        return 2
    try:
        if args.reset:
            result = reset_demo_data()
        else:
            result = seed_all_demo_data(include_in_memory=args.include_memory)
        print(json.dumps(result, indent=2, default=str))
        print("\nAvailable demo identities (AUTH_MODE=development, X-Dev-* headers):")
        for identity in demo_identities():
            print(
                f"  {identity['id']}: actor={identity['actor']} "
                f"employee={identity['employee_id']} roles={','.join(identity['roles'])}"
            )
        return 0
    except CompanyAgentError as exc:
        print(f"REFUSED: {exc.message}")
        return 2
    except Exception as exc:
        print(f"FAILED: {exc.__class__.__name__}: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
