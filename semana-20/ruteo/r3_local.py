"""Week 20, activity 4, R3: a cascade of free models on Manuel's Mac, as an offline reference ($0 in AWS).

    semana-20/ruteo/base_local.sh                                       the local CI database (Docker, seed 42), $0
    .venv/bin/python semana-20/ruteo/r3_local.py                        simulation: week 13's recorded turns, $0
    OMNIROUTE_API_KEY=... .venv/bin/python semana-20/ruteo/r3_local.py --prueba   one call with a toy tool, no lab data
    OMNIROUTE_API_KEY=... .venv/bin/python semana-20/ruteo/r3_local.py --si       the run: the 20 tasks, free models
    .venv/bin/python semana-20/ruteo/r3_local.py --informe              the comparison, offline
    ... --combo auto/best-free                                          the same with OmniRoute's second free combo

The same 20 tasks (the 10 + 10 CI gold tasks) with the harness R0 used (week 17's `correr_subconjunto`: the guarded
agent, the real tools on the CI database, the week 13 verifier, the week 17 graders, the deployed per-task ceiling),
changing only the model: every call goes to OmniRoute's `free-mix` combo on this Mac (Manuel's decision, 2026-11-29),
a priority chain of six OpenRouter `:free` models, in its Anthropic-format endpoint. A second variant uses
`auto/best-free` (Manuel's OK, 2026-11-29): OmniRoute picks one candidate per call among those it tiers as free, so
it has no fixed list and no tier number. Cascada's LiteLLM proxy is
not used: its chain climbs to paid OpenRouter models, Claude among them, and Anthropic outside Bedrock is not allowed
without asking.

The $0 guard. OmniRoute's call log (~/.omniroute/call_logs) names the model that served each attempt and its charge.
After every call the script reads the call's entries: a call served by a model the combo does not allow (free-mix:
its six models; auto/best-free: an OpenRouter `:free` variant), a charge above 0 on any attempt, or no served entry
at all stops the run, and every later call is refused before it reaches OmniRoute.
The run also has caps in tokens
and in calls, over its own calls only, checked before every call.

The data leaves the Mac: the tasks' schema, SQL and synthetic rows (seed 42) go to OpenRouter's free providers. Manuel accepted it (2026-11-29). That is R3's point: the deployed product routes inside AWS.

The raw file (`resultados/ruteo/r3_local.json`) has ids, model names and numbers only: no prompt, SQL, answer or row.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, NamedTuple

S20 = Path(__file__).resolve().parents[1]
RAIZ = S20.parent
S17 = RAIZ / "semana-17"
SALIDA = S20 / "resultados" / "ruteo"
CRUDO_R0 = SALIDA / "r0_local.json"
REGISTRO = Path.home() / ".omniroute" / "call_logs"

URL = "http://127.0.0.1:20128/v1/messages"
COMBO = "free-mix"
# free-mix's models in its priority order (OmniRoute's `combos` table, strategy `priority`), as the call log names them.
# Manuel removed the models that may charge on 2026-11-29 (the combo's updated_at 20:12 UTC); before, it started with
# Gemini 3 Flash and Gemini 3.1 Flash Lite, which the log of 2026-11-27 and -28 shows answering 400 or 401.
MODELOS_COMBO = (
    "nvidia/nemotron-3.5-super-vl:free",
    "nvidia/nemotron-3.5-lightning:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    "google/gemma-4-26b-a4b-it:free",
    "google/gemma-4-31b-it:free",
)
# The models allowed to serve a call: all of them are OpenRouter `:free` variants. Any other model serving a call (the
# combo changed during the run, or OmniRoute fell outside it) stops the run.
GRATIS = tuple(m for m in MODELOS_COMBO if m.endswith(":free"))


class Combo(NamedTuple):
    """An OmniRoute combo the run may call: its name, its fixed models in priority order (None: OmniRoute picks one
    per call, and only an OpenRouter `:free` variant may serve), and the run's two files."""
    nombre: str
    modelos: tuple[str, ...] | None
    crudo: Path
    comparacion: Path

    def permite(self, modelo: str | None) -> bool:
        if self.modelos is not None:
            return modelo in self.modelos
        return bool(modelo) and modelo.endswith(":free")

    def nivel(self, modelo: str) -> int | None:
        return self.modelos.index(modelo) + 1 if self.modelos is not None else None


FREE_MIX = Combo(COMBO, GRATIS, SALIDA / "r3_local.json", SALIDA / "r3_comparacion.json")
BEST_FREE = Combo("auto/best-free", None, SALIDA / "r3_best_free.json", SALIDA / "r3_best_free_comparacion.json")
COMBOS = {c.nombre: c for c in (FREE_MIX, BEST_FREE)}
# Fields the loop's body has for Claude only (week 13's effort); the combo's models do not take them.
SOLO_CLAUDE = ("output_config",)
# Manuel's OK is asked for these caps. R0, on the same tasks, took 101 calls and 609,643 tokens; free models can take
# more steps, so both caps leave room. The dollar cap is 0, enforced by the guard above.
TOPE_TOKENS = 1_500_000
TOPE_LLAMADAS = 300
ESPERA_REGISTRO_S = 5.0
MOTIVO_TOPE = "tope de la corrida"


class TopeAlcanzado(RuntimeError):
    pass


class Detenida(RuntimeError):
    """The $0 guard stopped the run."""


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


R0 = _cargar("ruteo_r0_local_para_r3", S20 / "ruteo" / "r0_local.py")   # its budget, week 10's rule, week 17's rows


class Tope:
    """The run's caps in tokens and in calls, over this run's own calls. One writer: the calls go one at a time."""

    def __init__(self, tokens: int, llamadas: int):
        self.tokens, self.llamadas = tokens, llamadas
        self.tokens_gastados = 0
        self.llamadas_hechas = 0

    def revisar(self) -> None:
        if self.tokens_gastados >= self.tokens or self.llamadas_hechas >= self.llamadas:
            raise TopeAlcanzado(f"{MOTIVO_TOPE} ({self.tokens} tokens, {self.llamadas} calls)")

    def contar(self, uso: dict) -> None:
        self.tokens_gastados += uso.get("input_tokens", 0) + uso.get("output_tokens", 0)
        self.llamadas_hechas += 1


class Bitacora:
    """One segment per task the agent resolves, in order, with the calls made inside it. One writer."""

    def __init__(self):
        self.segmentos: list[dict] = []
        self.detenida: str | None = None

    def empezar(self, id_: str) -> None:
        self.segmentos.append({"id": id_, "llamadas": [], "segundos": None})

    def anotar(self, llamada: dict) -> None:
        if self.segmentos:
            self.segmentos[-1]["llamadas"].append(llamada)


@contextlib.contextmanager
def con_bitacora(clase, bitacora: Bitacora):
    """Wraps `clase.resolver` so each task opens its segment and records its wall time; restores it on exit."""
    original = clase.resolver

    def resolver(self, tarea, *a, **k):
        bitacora.empezar(tarea["id"])
        t0 = time.time()
        try:
            return original(self, tarea, *a, **k)
        finally:
            bitacora.segmentos[-1]["segundos"] = round(time.time() - t0, 2)

    clase.resolver = resolver
    try:
        yield bitacora
    finally:
        clase.resolver = original


# ---------------------------------------------------------------- OmniRoute's call log

def segundos_iso(texto: str) -> float:
    return datetime.fromisoformat(texto.replace("Z", "+00:00")).timestamp()


def leer_registro(directorio: Path, desde: float, combo: str = COMBO) -> list[dict]:
    """The combo's attempts logged after `desde`, oldest first: the model, the status, the time, the charge. Only the
    summary and the usage's charge are read, never a body's messages."""
    dia = datetime.fromtimestamp(desde, timezone.utc).strftime("%Y-%m-%d") if desde > 0 else ""
    entradas = []
    for carpeta in sorted(p for p in directorio.glob("*") if p.is_dir() and p.name >= dia):
        for archivo in carpeta.glob("*.json"):
            try:
                d = json.loads(archivo.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            s = d.get("summary") or {}
            if s.get("comboName") != combo or not s.get("timestamp") or segundos_iso(s["timestamp"]) <= desde:
                continue
            uso = (d.get("responseBody") or {}).get("usage") if isinstance(d.get("responseBody"), dict) else None
            entradas.append((segundos_iso(s["timestamp"]), {"modelo": s.get("model"), "status": s.get("status"),
                                                           "ms": s.get("duration"),
                                                           "usd": uso.get("cost_usd") if isinstance(uso, dict) else None}))
    return [e for _, e in sorted(entradas, key=lambda x: x[0])]


def _revisar_gratis(entradas: list[dict], combo: Combo) -> tuple[dict, int] | str:
    """The served attempt and the failed ones before it, or why the call may have been charged."""
    cobradas = [e for e in entradas if (e["usd"] or 0) > 0]
    if cobradas:
        return f"charge on {cobradas[0]['modelo']}: {cobradas[0]['usd']} USD"
    servidas = [e for e in entradas if e["status"] == 200]
    if not servidas:
        return "no served attempt in OmniRoute's log: model and charge unknown"
    if not combo.permite(servidas[-1]["modelo"]):
        return f"served by {servidas[-1]['modelo']}, not a free model of {combo.nombre}"
    return servidas[-1], len(entradas) - 1


# ---------------------------------------------------------------- the loop's api

def api_omniroute(post: Callable[[dict], dict], *, leer: Callable[[float], list[dict]], tope: Tope,
                  bitacora: Bitacora, espera_s: float = ESPERA_REGISTRO_S,
                  combo: Combo = FREE_MIX) -> Callable[[dict], dict]:
    """The loop's `api=`: its Messages body to the combo, behind the caps and the $0 guard. `post` sends the request
    (or a fake in tests); `leer` reads the call log after a time (or a fake)."""
    def llamar(cuerpo: dict) -> dict:
        if bitacora.detenida:
            raise Detenida(bitacora.detenida)
        tope.revisar()
        req = {k: v for k, v in cuerpo.items() if k not in SOLO_CLAUDE}
        req["model"] = combo.nombre
        t0 = time.time()
        error = None
        try:
            resp = post(req)
        except Exception as e:      # the combo's attempts are logged even when all of them fail
            resp, error = None, e
        ms = round((time.time() - t0) * 1000, 1)
        revision = _revisar_gratis(_esperar(leer, t0, espera_s, servida=error is None), combo)
        if error is not None:
            if isinstance(revision, str) and revision.startswith("charge"):
                bitacora.detenida = revision
                raise Detenida(revision) from error
            raise error
        if isinstance(revision, str):
            bitacora.detenida = revision
            raise Detenida(revision)
        servida, fallidos = revision
        uso = resp.get("usage", {})
        tope.contar(uso)
        bitacora.anotar({"modelo": servida["modelo"], "nivel": combo.nivel(servida["modelo"]),
                         "fallidos": fallidos, "ms": ms, "entrada": uso.get("input_tokens", 0),
                         "salida": uso.get("output_tokens", 0)})
        return resp
    return llamar


def _esperar(leer, desde: float, espera_s: float, *, servida: bool) -> list[dict]:
    """The log is written after the answer: wait for the served attempt, at most `espera_s`."""
    limite = time.time() + espera_s
    while True:
        entradas = leer(desde - 0.05)
        if not servida or any(e["status"] == 200 for e in entradas) or time.time() >= limite:
            return entradas
        time.sleep(0.25)


# nosemgrep: insecure-request-object -- plain http only to 127.0.0.1 (a local test service)
def post_omniroute(clave: str, url: str = URL, timeout: float = 300) -> Callable[[dict], dict]:
    def post(req: dict) -> dict:
        peticion = urllib.request.Request(url, data=json.dumps(req).encode("utf-8"), method="POST", headers={
            "content-type": "application/json", "anthropic-version": "2023-06-01", "x-api-key": clave,
            "authorization": f"Bearer {clave}"})
        try:
            # nosemgrep: dynamic-urllib-use-detected -- URL from this repo's configuration: a module constant, an env var, a CLI flag or our own stack's outputs
            with urllib.request.urlopen(peticion, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"omniroute {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from None
    return post


# ---------------------------------------------------------------- the run

def faltantes(entorno, si: bool) -> list[str]:
    if entorno.get("ANTHROPIC_API_KEY"):
        return ["ANTHROPIC_API_KEY (unset it: R3 uses no Anthropic key)"]
    return [v for v in (["OMNIROUTE_API_KEY"] if si else []) + ["PG_ADMIN_DSN"] if not entorno.get(v)]


def crudo(sub: dict, *, tope: Tope, bitacora: Bitacora, modo: str, segundos: float, combo: Combo = FREE_MIX) -> dict:
    return {"fecha": time.strftime("%Y-%m-%d"), "combo": combo.nombre,
            "modelos_combo": list(combo.modelos) if combo.modelos is not None else None, "modo": modo,
            "tope_tokens": tope.tokens, "tope_llamadas": tope.llamadas, "tokens": tope.tokens_gastados,
            "llamadas": tope.llamadas_hechas, "detenida": bitacora.detenida, "segundos": segundos,
            "filas": [{k: v for k, v in f.items() if k in R0.CAMPOS_FILA} for f in sub["filas"]],
            "segmentos": bitacora.segmentos, "presupuesto": sub["presupuesto"],
            "omisiones_del_esquema": sub["omisiones_del_esquema"]}


def correr(si: bool, tope: Tope, combo: Combo = FREE_MIX, entorno=os.environ) -> dict:
    ec = _cargar("eval_ci_s17_r3", S17 / "ci" / "eval_ci.py")      # puts semana-17 on sys.path
    from guardrails.agente import AgenteGuardado
    bitacora = Bitacora()
    api = None
    if si:
        api = api_omniroute(post_omniroute(entorno["OMNIROUTE_API_KEY"]),
                            leer=lambda d: leer_registro(REGISTRO, d, combo.nombre), tope=tope, bitacora=bitacora,
                            combo=combo)
    t0 = time.time()
    with con_bitacora(AgenteGuardado, bitacora):
        sub = ec.correr_subconjunto(not si, None, modelo=R0.MODELO_PRESUPUESTO, politica=R0.politica(), api=api)
    return crudo(sub, tope=tope, bitacora=bitacora, modo="modelos gratis" if si else "simulacion",
                 segundos=round(time.time() - t0, 1), combo=combo)


PRUEBA = {"model": "x", "max_tokens": 300,
          "messages": [{"role": "user", "content": "Use the tool sumar to add 2 and 3."}],
          "tools": [{"name": "sumar", "description": "Adds two integers.",
                     "input_schema": {"type": "object", "properties": {"a": {"type": "integer"},
                                                                       "b": {"type": "integer"}},
                                      "required": ["a", "b"]}}]}


def prueba(clave: str, combo: Combo = FREE_MIX) -> dict:
    """One call with a toy tool and no lab data: the endpoint, the tool-use shape, the log and the guard work."""
    bitacora = Bitacora()
    bitacora.empezar("prueba")
    api = api_omniroute(post_omniroute(clave), leer=lambda d: leer_registro(REGISTRO, d, combo.nombre),
                        tope=Tope(tokens=5_000, llamadas=1), bitacora=bitacora, combo=combo)
    resp = api(PRUEBA)
    return {"stop_reason": resp.get("stop_reason"), "bloques": [b.get("type") for b in resp.get("content", [])],
            "herramienta": [b.get("input") for b in resp.get("content", []) if b.get("type") == "tool_use"],
            "llamada": bitacora.segmentos[0]["llamadas"][0]}


# ---------------------------------------------------------------- the report (offline, its own process)

def _por_grupo(exitos: dict[str, bool]) -> dict[str, list[str]]:
    grupos = {g: [i for i in exitos if g == "total" or i.endswith(f"-{g}")] for g in ("es", "en", "total")}
    return {g: ids for g, ids in grupos.items() if ids}


def comparar(filas: list[dict], segmentos: list[dict], *, r0: dict[str, dict], s17: dict[str, bool]) -> dict:
    """Success, silently-wrong tasks, the tier reached, the calls per model and the latency, against R0 (the same
    harness on Haiku 4.5) and week 17. The segments past the tasks belong to the harness's budget case."""
    if len(segmentos) < len(filas) or [s["id"] for s in segmentos[:len(filas)]] != [f["id"] for f in filas]:
        raise ValueError("the segments do not match the tasks, in order")
    tareas = dict(zip((f["id"] for f in filas), segmentos))
    r3 = {f["id"]: bool(f["exito"]) for f in filas}
    grupos = _por_grupo(r3)
    regla = R0._regla()

    def contra(base: dict[str, bool]) -> dict:
        return {g: regla(sum(r3[i] for i in ids) / len(ids), sum(base[i] for i in ids) / len(ids), len(ids))
                for g, ids in grupos.items()}

    r0_exito = {i: bool(r0[i]["exito"]) for i in r3 if i in r0}
    llamadas = [ll for s in tareas.values() for ll in s["llamadas"]]
    segundos = [s["segundos"] for s in tareas.values() if s["segundos"] is not None]
    return {
        "exito": {g: f"{sum(r3[i] for i in ids)}/{len(ids)}" for g, ids in grupos.items()},
        "regla_semana10": {"vs_r0": contra(r0_exito) if len(r0_exito) == len(r3) else None,
                           "vs_semana17": contra(s17) if all(i in s17 for i in r3) else None},
        "silenciosamente_equivocadas": {
            "r3": R0.silenciosamente_equivocadas({f["id"]: f for f in filas}),
            "r0": R0.silenciosamente_equivocadas({i: f for i, f in r0.items() if i in r3})},
        "cambios_vs_r0": {"gana": sorted(i for i in r3 if r3[i] and not r0_exito.get(i, True)),
                          "pierde": sorted(i for i in r3 if not r3[i] and r0_exito.get(i, False))},
        "llamadas_por_modelo": dict(sorted(Counter(ll["modelo"] for ll in llamadas).items())),
        "intentos_fallidos": sum(ll["fallidos"] for ll in llamadas),
        "latencia_s_mediana": statistics.median(segundos) if segundos else None,
        "no_corridas": sorted(f["id"] for f in filas if f["estado"] == "error" and MOTIVO_TOPE in str(f.get("motivo"))),
        "por_tarea": {i: {"r3": r3[i], "r0": r0_exito.get(i), "semana17": s17.get(i),
                          "nivel_final": s["llamadas"][-1]["nivel"] if s["llamadas"] else None,
                          "modelo_final": s["llamadas"][-1]["modelo"] if s["llamadas"] else None,
                          "llamadas": len(s["llamadas"]), "segundos": s["segundos"]} for i, s in tareas.items()},
    }


def informe(combo: Combo = FREE_MIX) -> dict:
    c = json.loads(combo.crudo.read_text(encoding="utf-8"))
    r0 = {f["id"]: f for f in json.loads(CRUDO_R0.read_text(encoding="utf-8"))["filas"]}
    inf = comparar(c["filas"], c["segmentos"], r0=r0, s17=R0.semana17())
    inf["corrida"] = {k: c[k] for k in ("fecha", "combo", "tokens", "llamadas", "detenida", "segundos")}
    combo.comparacion.write_text(json.dumps(inf, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return inf


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--si", "--yes", action="store_true", help="the real run: free models through OmniRoute")
    ap.add_argument("--prueba", "--probe", action="store_true", help="one call with a toy tool, no lab data")
    ap.add_argument("--informe", "--report", action="store_true", help="the comparison, offline")
    ap.add_argument("--combo", choices=sorted(COMBOS), default=COMBO, help="the OmniRoute combo (default free-mix)")
    ap.add_argument("--tope-tokens", "--max-tokens", type=int, default=TOPE_TOKENS, metavar="MAX_TOKENS")
    ap.add_argument("--tope-llamadas", "--max-calls", type=int, default=TOPE_LLAMADAS, metavar="MAX_CALLS")
    a = ap.parse_args(argv)
    combo = COMBOS[a.combo]
    if a.informe:
        inf = informe(combo)
        print(json.dumps({k: inf[k] for k in ("exito", "silenciosamente_equivocadas", "cambios_vs_r0",
                                              "llamadas_por_modelo", "latencia_s_mediana", "corrida")},
                         ensure_ascii=False, indent=1))
        return 0
    falta = faltantes(os.environ, a.si or a.prueba)
    if a.prueba:
        falta = [f for f in falta if f != "PG_ADMIN_DSN"]
    if falta:
        print(f"[r3] missing or refused in the environment: {', '.join(falta)}", file=sys.stderr)
        return 2
    if a.prueba:
        print(json.dumps(prueba(os.environ["OMNIROUTE_API_KEY"], combo), ensure_ascii=False, indent=1))
        return 0
    if a.si and combo.crudo.exists():
        print(f"[r3] {combo.crudo} exists: move it aside before another attempt", file=sys.stderr)
        return 2
    tope = Tope(tokens=a.tope_tokens, llamadas=a.tope_llamadas)
    print(f"[r3] 20 tasks · OmniRoute {combo.nombre} · {'FREE models, data leaves the Mac' if a.si else 'simulation, $0'} · "
          f"run cap {tope.tokens} tokens / {tope.llamadas} calls · $0 guard on OmniRoute's log", flush=True)
    salida = correr(a.si, tope, combo)
    exitos = sum(f["exito"] for f in salida["filas"])
    print(f"[r3] {exitos}/{len(salida['filas'])} · {salida['tokens']} tokens · {salida['llamadas']} calls · "
          f"stopped: {salida['detenida']}")
    if a.si:
        SALIDA.mkdir(parents=True, exist_ok=True)
        combo.crudo.write_text(json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"[r3] {combo.crudo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
