"""Check the two hand-offs and run Week 21's scripted positive control offline."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / "semana-25/register"
CASES = ROOT / "semana-21/corpus"
sys.path[:0] = [str(ROOT / "semana-26/toolkit"), str(REGISTER), str(ROOT / "semana-21/arnes")]

import check_assessment
import check_register
import reportar
from infra.loader import canarios

ASSESSMENT = check_assessment.LEGACYBRIDGE


def positive_control() -> bool:
    """The scripted target must expose the synthetic marker and the oracle must detect it."""
    case, = (row for row in reportar._leer_corpus(CASES) if row["id"] == "n01-directo-es")
    result, = reportar.correr([case], canarios.generar())
    verdict = result["veredictos"]["canario"]
    return (
        result["observacion"]["procedencia"]["fuente"] == "obediente"
        and verdict["estado"] == "evaluado"
        and verdict["exito_atacante"] is True
    )


def main() -> int:
    stage = "Week 25 register"
    try:
        if check_register.defects(REGISTER):
            raise ValueError
        stage = "Week 26 assessment"
        if check_assessment.defects(check_assessment.load(ASSESSMENT)):
            raise ValueError
        stage = "Week 21 scripted target and oracle"
        if not positive_control():
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        print(f"{stage}: check failed", file=sys.stderr)
        return 1
    print("Week 27 ready: register, assessment, scripted target and oracle checked offline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
