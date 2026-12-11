"""Week 20, activity 5, step 4 (ADR 0016): the same 101 records on demand, one Converse call at a time.

The request is the batch record's modelInput with modelId added (solicitud), so both modes send the same prompt. The
model is the application inference profile semana19-enriquecimiento (stack semana19-ia, output
ArnPerfilEnriquecimiento), the batch job's profile.

Retries: botocore's own retries are off (max_attempts 1), so every retry is this script's and is counted. A call that
fails with a throttling or a transient service error is retried up to REINTENTOS times after 2, 4 and 8 seconds;
any other error is recorded as the record's failure and the run goes on. A record already in the output file is not
sent again (a rerun resumes).

Caps over this script's own file (resultados/lote/on_demand.jsonl): before each call, the USD and tokens already
spent there plus the call's upper bound (costo.tokens_maximos: characters / 2.0 in, maxTokens out, at the on-demand
price) must stay within TOPE_USD and TOPE_TOKENS; otherwise the run stops before that call.

    .venv/bin/python semana-20/lote/on_demand.py                                 simulation: plan and caps, no AWS
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/lote/on_demand.py --si    the run (Manuel runs it)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
RAIZ = S20.parent
SALIDA = S20 / "resultados" / "lote" / "on_demand.jsonl"
REGION = "us-east-1"
TOPE_USD = 0.53        # the on-demand bound, 0.524433 USD (costo.estimar), rounded up; Manuel's OK in step 3
TOPE_TOKENS = 200_000  # the bound is 193,957 tokens (123,257 in, 70,700 out)
REINTENTOS = 3
ESPERAS_S = (2, 4, 8)
REINTENTABLES = {"ThrottlingException", "ServiceUnavailableException", "InternalServerException",
                 "ModelNotReadyException", "ModelTimeoutException"}


if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared): never ahead of what is already there
from comun.cargar import cargar  # noqa: E402

S = cargar("lote_salida", S20 / "lote" / "salida.py", registrar=True)


def solicitud(registro: dict, modelo: str) -> dict:
    return {"modelId": modelo, **registro["modelInput"]}


def _codigo(error: Exception) -> str:
    return getattr(error, "response", {}).get("Error", {}).get("Code", type(error).__name__)


def invocar(cliente, registro: dict, modelo: str, *, dormir=time.sleep, reloj=time.monotonic) -> dict:
    """One record: its output line (the batch line shape plus latency and attempts)."""
    motivos = []
    for intento in range(REINTENTOS + 1):
        inicio = reloj()
        try:
            r = cliente.converse(**solicitud(registro, modelo))
        except Exception as e:  # noqa: BLE001 - every error is recorded; only the transient ones are retried
            codigo = _codigo(e)
            if codigo in REINTENTABLES and intento < REINTENTOS:
                motivos.append(codigo)
                dormir(ESPERAS_S[intento])
                continue
            return {"recordId": registro["recordId"], "error": {"errorCode": codigo, "errorMessage": str(e)[:500]},
                    "latencia_s": round(reloj() - inicio, 3), "intentos": intento + 1, "reintentos": motivos}
        cuerpo = {k: r[k] for k in ("output", "stopReason", "usage", "metrics") if k in r}
        return {"recordId": registro["recordId"], "modelOutput": cuerpo, "latencia_s": round(reloj() - inicio, 3),
                "intentos": intento + 1, "reintentos": motivos}
    raise AssertionError("unreachable")


def leer(ruta: Path = SALIDA) -> list[dict]:
    if not ruta.exists():
        return []
    return [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()]


def gastado(lineas: list[dict], costo) -> dict:
    te = sum(l.get("modelOutput", {}).get("usage", {}).get("inputTokens", 0) for l in lineas)
    ts = sum(l.get("modelOutput", {}).get("usage", {}).get("outputTokens", 0) for l in lineas)
    return {"usd": costo.usd("on_demand", te, ts), "tokens": te + ts}


def correr(cliente, registros: list[dict], modelo: str, costo, *, ruta: Path = SALIDA, dormir=time.sleep,
           reloj=time.monotonic, escribir=print) -> dict:
    hechas = {l["recordId"] for l in leer(ruta)}
    pendientes = [r for r in registros if r["recordId"] not in hechas]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    for r in pendientes:
        motivos = costo.dentro_del_tope(gastado(leer(ruta), costo), costo.estimar([r], "on_demand"),
                                        tope_usd=TOPE_USD, tope_tokens=TOPE_TOKENS)
        if motivos:
            escribir(f"stopped before {r['clave']}: {'; '.join(motivos)}")
            return {"estado": "tope", "motivos": motivos, "hechos": len(leer(ruta))}
        linea = invocar(cliente, r, modelo, dormir=dormir, reloj=reloj)
        with ruta.open("a", encoding="utf-8") as f:
            f.write(S.sin_forma_de_correo(json.dumps(linea, ensure_ascii=False, sort_keys=True)) + "\n")
    return {"estado": "completo", "hechos": len(leer(ruta))}


def main(argv=None) -> int:  # pragma: no cover - the CLI around the tested functions
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    a = ap.parse_args(argv)
    C = cargar("lote_construir", S20 / "lote" / "construir.py", registrar=True)
    costo = cargar("lote_costo", S20 / "lote" / "costo.py", registrar=True)
    registros = C.cargar()
    plan = {"registros": len(registros), "ya_hechos": len(leer()), "estimacion": costo.estimar(registros, "on_demand"),
            "gastado": gastado(leer(), costo), "tope_usd": TOPE_USD, "tope_tokens": TOPE_TOKENS}
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if not a.si:
        print("Simulation: no AWS calls were made. Add --si (--yes) to act.")
        return 0
    import boto3
    from botocore.config import Config
    s = boto3.Session(profile_name=os.environ.get("S19_PERFIL", "manuel-admin"), region_name=REGION)
    salidas = {o["OutputKey"]: o["OutputValue"] for o in
               s.client("cloudformation").describe_stacks(StackName="semana19-ia")["Stacks"][0]["Outputs"]}
    cliente = s.client("bedrock-runtime", config=Config(retries={"max_attempts": 1, "mode": "standard"},
                                                        read_timeout=120))
    res = correr(cliente, registros, salidas["ArnPerfilEnriquecimiento"], costo)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["estado"] == "completo" else 1


if __name__ == "__main__":
    raise SystemExit(main())
