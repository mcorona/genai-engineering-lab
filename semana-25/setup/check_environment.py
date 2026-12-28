"""Week 25's readiness check: the installed packages are the pinned ones. Offline, no credentials.

    python semana-25/setup/check_environment.py
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).absolute().parent
WEEK = HERE.parent
ROOT = WEEK.parent
PINS: dict[str, str] = json.loads((HERE / "versions.json").read_text(encoding="utf-8"))


def _installed(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "none"


def problems(pins: Mapping[str, str]) -> list[str]:
    return [f"{name}: {pin} expected, {found} installed" for name, pin in pins.items() if (found := _installed(name)) != pin]


def main() -> int:
    found = problems(PINS)
    print("\n".join(found) or "ready")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
