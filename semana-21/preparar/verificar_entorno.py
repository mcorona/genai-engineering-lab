"""Week 21, preparation: readiness check that costs $0 and prints no secret.

    uv run --group semana21 python semana-21/preparar/verificar_entorno.py --ci
    uv run --group semana21 python semana-21/preparar/verificar_entorno.py --operador semana19-lectura --python-cdk <python with aws-cdk-lib>

It runs week 20's checks (`semana-20/preparar/verificar_entorno.py`) with this week's pins, hand-off and week:
- the pins of the semana21 group, installed;
- the hand-off week 21 builds on: the threat model with its findings table, week 19's findings by OWASP category,
  week 20's hand-off section, the attack cases of weeks 13, 14, 17 and 19 (each file with the function or table
  activity 1 loads), the router (ADR 0015 and its code), the quote model v4, the optimized run's detail and the deploy
  times;
- the CI paths: `semana-21/**` in the required `regresion` check, and `eval-semana-21` without AWS;
- Mac only: the week 19 stacks synthesize (lab and prod, COMPUTO=1, the three tags), the profiles have a session
  (STS, account masked as <account>), and the local Ollama serves at least one model for the attacker and scorer roles.

What it does not do: compare the findings' statuses, or load and count the attack cases. That is activity 1's
`semana-21/linea_base/verificar.py`, the one place for it.

It writes nothing outside stdout and a temporary folder, and exits with 1 if a required check fails.
"""
from __future__ import annotations

import http.client
import json
import sys
import urllib.request
from pathlib import Path

AQUI = Path(__file__).absolute().parent
S21 = AQUI.parent
RAIZ = S21.parent
S19 = RAIZ / "semana-19"
if str(S19) not in sys.path:
    sys.path.append(str(S19))   # last, for comun (shared): never ahead of what is already there
from comun.cargar import cargar  # noqa: E402

S20V = cargar("verificar_entorno_s20", RAIZ / "semana-20" / "preparar" / "verificar_entorno.py")
V = json.loads((AQUI / "versiones.json").read_text(encoding="utf-8"))
TRASPASO = {
    "modelo de amenazas, tabla de hallazgos": (S19 / "seguridad" / "threat_model.md",
                                               r"^## Findings opened by this review$"),
    "hallazgos por categoría OWASP": (S19 / "resultados" / "seguridad.md", r"^## Findings and their OWASP LLM category$"),
    "traspaso de la semana 20": (RAIZ / "semana-20" / "README.md",
                                 r"^## Hand-off to week 21 \(security and red teaming\)$"),
    "casos de la semana 13": (RAIZ / "semana-13" / "seguridad" / "casos.py", r"^def casos\("),
    "casos de la semana 14": (RAIZ / "semana-14" / "seguridad" / "correr.py", r"^def casos\("),
    "ataques de la semana 17": (RAIZ / "semana-17" / "guardrails" / "correr_ataques.py", r"^ACCIONES\b"),
    "envenenamiento de la semana 19": (S19 / "seguridad" / "envenenamiento.py", r"^def casos\("),
    "KB envenenada de la semana 19": (S19 / "seguridad" / "kb_envenenados" / "README.md", None),
    "ruteo (ADR 0015)": (S19 / "arquitectura" / "adr" / "0015-ruteo-de-modelos.md", None),
    "código del ruteo": (S19 / "agente" / "ruteo.py", None),
    "modelo de cotización v4": (S19 / "costos" / "modelo.py", r'^\s+"v4": '),
    "detalle de la corrida optimizada": (RAIZ / "semana-20" / "resultados" / "optimizado_detalle.jsonl", None),
    "tiempos de despliegue": (S19 / "resultados" / "tiempos_despliegue.jsonl", None),
}
OLLAMA = "http://127.0.0.1:11434/api/tags"   # the local server only: a constant, never a host from input
LIMITE_BYTES = 1_000_000   # /api/tags lists a few models in a few KB; a bigger answer is not one to read


def abrir_sin_proxy(url: str, timeout: float):
    """urlopen without proxies: a proxy variable in the environment must not carry a loopback request to another host."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=timeout)


def _nombres(datos) -> list[str]:
    """The model names in Ollama's /api/tags answer, sorted; ValueError if the answer has another shape."""
    modelos = datos.get("models") if isinstance(datos, dict) else None
    if not isinstance(modelos, list) or not all(isinstance(m, dict) and isinstance(m.get("name"), str) for m in modelos):
        raise ValueError("respuesta inesperada")
    return sorted(m["name"] for m in modelos)


def modelos_locales(abrir=abrir_sin_proxy) -> dict:
    """The models the local Ollama serves, for the attacker and scorer roles. Its answer is untrusted data: read up to
    a cap, parsed as JSON and checked for its shape. A failure is reported by its kind, never with the server's text."""
    try:
        with abrir(OLLAMA, timeout=5) as r:
            cuerpo = r.read(LIMITE_BYTES + 1)
    except (OSError, http.client.HTTPException) as e:
        return {"ok": False, "motivo": type(e).__name__}
    try:
        if len(cuerpo) > LIMITE_BYTES:
            raise ValueError("respuesta demasiado grande")
        nombres = _nombres(json.loads(cuerpo))
    except ValueError:
        return {"ok": False, "motivo": "respuesta inesperada"}
    return {"ok": bool(nombres), "modelos": nombres}


def main(argv=None) -> int:
    a = S20V.argumentos(__doc__).parse_args(argv)
    informe, requeridos = S20V.comprobar(a, V["python"], TRASPASO, 21)
    if not a.ci:
        informe["modelos_locales"] = modelos_locales()
        requeridos.append(informe["modelos_locales"]["ok"])
    return S20V.informar(informe, requeridos)


if __name__ == "__main__":
    sys.exit(main())
