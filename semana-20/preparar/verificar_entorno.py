"""Week 20, preparation: readiness check that costs $0 and prints no secret.

    uv run --group semana20 python semana-20/preparar/verificar_entorno.py --ci
    uv run --group semana20 python semana-20/preparar/verificar_entorno.py --operador semana19-lectura --python-cdk <python with aws-cdk-lib>

Checks:
- the pins of the semana20 group, installed;
- the week 19 baseline (`semana-19/resultados/eval_aws_detalle.jsonl`): present, one JSON object per line, with the
  fields week 20 reads (activity 1 recomputes its figures);
- the week 19 hand-off the plan builds on: `modelo.invocar`, the quote model, the model config, the span exporter;
- the CI paths: `semana-20/**` in the required `regresion` check, and `eval-semana-20` without AWS;
- Mac only: the week 19 stacks synthesize (lab and prod, COMPUTO=1) with the tags proyecto, perfil and componente,
  and the profiles have an active session (STS, account masked as <account>).

The status of the cost allocation tags is not read here: `ce:ListCostAllocationTags` is a Cost Explorer API call, and
every Cost Explorer call needs Manuel's OK. Manuel reads it in the Billing console when he activates `componente`.

The readiness checks of weeks 21 and 22 reuse these (`comprobar`, `informar` and, in week 21, `argumentos`) with their
own pins, hand-off table and week; week 22 also replaces the Mac checks with its second cloud's.

It writes nothing outside stdout and a temporary folder, and exits with 1 if a required check fails.
"""
from __future__ import annotations

import argparse
import importlib.metadata as md
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import Callable

AQUI = Path(__file__).resolve().parent
S20 = AQUI.parent
RAIZ = S20.parent
S19 = RAIZ / "semana-19"
if str(S19) not in sys.path:
    sys.path.append(str(S19))   # last, for comun (shared): never ahead of what is already there
from comun.cargar import cargar  # noqa: E402

V = json.loads((AQUI / "versiones.json").read_text(encoding="utf-8"))
FECHA = date.today().isoformat()
LINEA_BASE = S19 / "resultados" / "eval_aws_detalle.jsonl"
CAMPOS_LINEA_BASE = ("id", "idioma", "fase", "exito", "estado", "latencia_s", "pasos", "tokens_entrada",
                     "tokens_salida", "tokens_cache_lectura", "tokens_cache_escritura", "costo_usd", "trayectoria_ok")
TRASPASO = {
    "modelo.invocar": (S19 / "agente" / "modelo.py", r"^def invocar\("),
    "modelo de cotización": (S19 / "costos" / "modelo.py", None),
    "MODELO_ID en ia/config.py": (S19 / "ia" / "config.py", r"^MODELO_ID = "),
    "exportador de spans": (S19 / "agente" / "exportador.py", None),
    "etiquetas de las pilas": (S19 / "infra" / "cdk" / "app.py", r"^def etiquetas\("),
}
PILAS = ("semana19-control", "semana19-base", "semana19-datos", "semana19-ia", "semana19-computo", "semana19-gateway",
         "semana19-agentes-comparacion", "semana19-eval")


def _semana19():
    """Week 19's readiness module, for its STS helper (it masks the account)."""
    return cargar("verificar_entorno_s19", S19 / "preparar" / "verificar_entorno.py")


def paquetes_python(pines: dict | None = None) -> dict:
    """Each pin against the installed version; another week's check passes its own pins."""
    salida = {}
    for paquete, esperado in (V["python"] if pines is None else pines).items():
        try:
            version = md.version(paquete.split("[", 1)[0])   # extras (pyjwt[crypto]) name their dist without them
        except md.PackageNotFoundError:
            version = None
        salida[paquete] = {"esperado": esperado, "instalado": version, "ok": version == esperado}
    return salida


def linea_base(ruta: Path = LINEA_BASE) -> dict:
    if not ruta.exists():
        return {"ok": False, "motivo": "no existe"}
    filas, malas = [], []
    for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        if not linea.strip():
            continue
        try:
            fila = json.loads(linea)
        except json.JSONDecodeError:
            malas.append(n)
            continue
        if not isinstance(fila, dict) or any(c not in fila for c in CAMPOS_LINEA_BASE):
            malas.append(n)
        filas.append(fila)
    return {"ok": bool(filas) and not malas, "filas": len(filas), "lineas_malas": malas,
            "con_costo": sum(1 for f in filas if f.get("costo_usd"))}


def traspaso(tabla: dict | None = None) -> dict:
    """Each hand-off file exists and, when its entry gives a pattern, holds it; another week passes its own table."""
    salida = {}
    for nombre, (ruta, patron) in (TRASPASO if tabla is None else tabla).items():
        ok = ruta.exists() and (patron is None or re.search(patron, ruta.read_text(encoding="utf-8"), re.M) is not None)
        salida[nombre] = ok
    return salida


def rutas_ci(semana: int = 20) -> dict:
    """The week's folder in the paths of the required `regresion` check, and its eval workflow without AWS."""
    regresion = (RAIZ / ".github" / "workflows" / "evals-semana-06.yml").read_text(encoding="utf-8")
    flujo = RAIZ / ".github" / "workflows" / f"eval-semana-{semana}.yml"
    return {
        f"semana-{semana} en regresion": f'"semana-{semana}/**"' in regresion.split("jobs:")[0],
        f"eval-semana-{semana}.yml existe": flujo.exists(),
        f"eval-semana-{semana} sin AWS": flujo.exists() and not re.search(
            r"aws-actions|AWS_|aws configure|aws sts|aws login|boto3\.client", flujo.read_text(encoding="utf-8")),
    }


def sintesis(python_cdk: str) -> dict:
    """The week 19 stacks synthesize in lab and prod, each with its three tags. No AWS call: CDK only reads files."""
    subprocess.run([python_cdk, str(S19 / "infra" / "paquete_agente.py"), "--sin-dependencias"], check=True,
                   capture_output=True, text=True, timeout=300)
    salida = {}
    for perfil in ("lab", "prod"):
        carpeta = Path(tempfile.mkdtemp(prefix=f"s20-synth-{perfil}-"))
        entorno = {**os.environ, "PERFIL": perfil, "CDK_OUTDIR": str(carpeta), "COMPUTO": "1",
                   "S19_SIN_DEPENDENCIAS": "1", "JSII_SILENCE_WARNING_UNTESTED_NODE_VERSION": "1"}
        r = subprocess.run([python_cdk, str(S19 / "infra" / "cdk" / "app.py")], env=entorno, capture_output=True,
                           text=True, timeout=600)
        if r.returncode:
            salida[perfil] = {"ok": False, "motivo": r.stderr.strip().splitlines()[-1][:200] if r.stderr else "rc"}
            continue
        artefactos = json.loads((carpeta / "manifest.json").read_text(encoding="utf-8"))["artifacts"]
        etiquetas = {k: a["properties"].get("tags") for k, a in artefactos.items()
                     if a.get("type") == "aws:cloudformation:stack"}
        bien = {k: t == {"proyecto": "semana19", "perfil": perfil, "componente": k.removeprefix("semana19-")}
                for k, t in etiquetas.items()}
        salida[perfil] = {"ok": set(etiquetas) == set(PILAS) and all(bien.values()), "pilas": len(etiquetas),
                          "sin_etiquetas": sorted(k for k, ok in bien.items() if not ok)}
    return salida


def argumentos(doc: str) -> argparse.ArgumentParser:
    """The flags of the readiness check, described by the first paragraph of the script's docstring; week 21's check
    takes the same ones."""
    ap = argparse.ArgumentParser(description=doc.split("\n\n")[0])
    ap.add_argument("--ci", action="store_true", help="CI mode: no AWS, no CDK")
    ap.add_argument("--operador", "--operator", help="read-only profile for the session (for example semana19-lectura)", metavar="OPERATOR")
    ap.add_argument("--admin", help="admin profile: only Manuel runs it")
    ap.add_argument("--python-cdk", help="the python with aws-cdk-lib to synthesize (Mac mode)")
    return ap


def mac(a: argparse.Namespace) -> tuple[dict, list[bool]]:
    """Mac mode: the week 19 stacks synthesize (with --python-cdk), and each profile passed has a session (STS,
    account masked). The operator's session is required; week 19's STS helper is loaded only when a profile is passed.
    Returns the report's entries and the result of each required check."""
    if a.python_cdk:
        pilas = sintesis(a.python_cdk)
        sintetizan = all(p["ok"] for p in pilas.values())
    else:
        pilas, sintetizan = {"ok": None, "motivo": "pasar --python-cdk"}, False
    sts = _semana19() if a.operador or a.admin else None
    sesiones = [{"rol": "operador", **sts.sesion(a.operador)} if a.operador
                else {"rol": "operador", "sesion": None, "motivo": "pasar --operador"}]
    if a.admin:
        sesiones.append({"rol": "admin", **sts.sesion(a.admin)})
    return ({"sintesis_semana19": pilas, "sesiones": sesiones},
            [sintetizan, all(s.get("sesion") is True for s in sesiones)])


def comprobar(a: argparse.Namespace, pines: dict | None = None, tabla: dict | None = None,
              semana: int = 20, local: Callable[[argparse.Namespace], tuple[dict, list[bool]]] = mac,
              ) -> tuple[dict, list[bool]]:
    """The checks every week's readiness check shares: the pins, the hand-off files, the CI paths and, outside CI,
    the week's `local` checks (by default the synthesis and the AWS sessions; week 22 passes its second cloud's). Each
    week passes its own pins, hand-off table and week. Returns the report and the result of each required check."""
    informe = {"fecha": FECHA, "modo": "ci" if a.ci else "mac", "python": platform.python_version(),
               "paquetes_python": paquetes_python(pines), "traspaso": traspaso(tabla), "rutas_ci": rutas_ci(semana)}
    requeridos = [all(p["ok"] for p in informe["paquetes_python"].values()), all(informe["traspaso"].values()),
                  all(informe["rutas_ci"].values())]
    if not a.ci:
        entradas, resultados = local(a)
        informe.update(entradas)
        requeridos += resultados
    return informe, requeridos


def informar(informe: dict, requeridos: list[bool]) -> int:
    """Prints the report with its verdict, `ok`; the exit code is 1 if a required check failed."""
    informe["ok"] = all(requeridos)
    print(json.dumps(informe, indent=2, ensure_ascii=False))
    return 0 if informe["ok"] else 1


def main(argv=None) -> int:
    a = argumentos(__doc__).parse_args(argv)
    informe, requeridos = comprobar(a)
    informe["linea_base_semana19"] = linea_base()
    requeridos.append(informe["linea_base_semana19"]["ok"])
    return informar(informe, requeridos)


if __name__ == "__main__":
    sys.exit(main())
