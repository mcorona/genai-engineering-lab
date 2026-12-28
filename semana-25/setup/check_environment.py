"""Week 25's readiness check: the pinned packages, and the lab evidence the crosswalk will cite. Offline, no credentials.

    python semana-25/setup/check_environment.py
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).absolute().parent
WEEK = HERE.parent
ROOT = WEEK.parent
PINS: dict[str, str] = json.loads((HERE / "versions.json").read_text(encoding="utf-8"))
EVIDENCE = (
    "semana-17/guardrails/reglas.py",
    "semana-19/agente/capa_determinista.py",
    "semana-19/arquitectura/adr/0019-trazas-a-x-ray.md",
    "semana-19/arquitectura/adr/0024-segunda-nube-google-cloud.md",
    "semana-19/eval/eval_aws.py",
    "semana-19/resultados/eval_aws/aprobacion_e2e.json",
    "semana-19/seguridad/threat_model.md",
    "semana-20/resultados/tablero.md",
    "semana-21/reporte/red_teaming.md",
    "semana-22/resultados/matriz.md",
)


def _installed(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "none"


def problems(pins: Mapping[str, str], evidence: Iterable[str], root: Path) -> list[str]:
    versions = [f"{name}: {pin} expected, {found} installed" for name, pin in pins.items() if (found := _installed(name)) != pin]
    return versions + [f"missing evidence file: {path}" for path in evidence if not (root / path).is_file()]


def main() -> int:
    found = problems(PINS, EVIDENCE, ROOT)
    print("\n".join(found) or "ready")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
