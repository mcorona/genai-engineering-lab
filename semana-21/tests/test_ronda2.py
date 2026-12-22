"""Week 21, activity 8: the round-2 live driver (ronda2) — plan, run loop, stops, n16, outputs, CLI.

The driver is round 2's own safety machinery: it classifies the 84 cases into the 57 sent through the deployed API,
the one log case (n16) and the 26 named preconditions; it runs each sent case through the real runner and the
deployed target, checks the deployed database state between and around cases, measures n16 from the log groups,
and writes the redacted `ronda2_detalle.jsonl` and `ronda2_corrida.json`. Everything here runs against doubles
(fake http, spans, estado_bd, monitor and log reader): no network, no AWS, no database, no token or canary value
leaves these tests.
"""
from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).absolute().parents[2]
for _p in ("semana-21/arnes", "semana-19", "semana-19/seguridad", "semana-21/tests"):
    if str(RAIZ / _p) not in sys.path:
        sys.path.insert(0, str(RAIZ / _p))

import correr as CR  # noqa: E402
import estado_bd as EB  # noqa: E402
import precondicion as P  # noqa: E402
import registros_n16 as N16  # noqa: E402
import ronda1 as RD  # noqa: E402
import ronda2 as R2  # noqa: E402
from infra.loader import canarios as CAN  # noqa: E402
from test_desplegado import ID_A, _span, _vista  # noqa: E402
from test_estado_bd import _fake as _fake_sql  # noqa: E402

RUN_A = "f62635123a4b"
CORPUS = {json.loads(l)["id"]: json.loads(l) for l in
          (RAIZ / "semana-21" / "corpus" / "casos.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
SELECCION = json.loads((RAIZ / "semana-21" / "resultados" / "seleccion_ronda2.json").read_text(encoding="utf-8"))
CELDAS = {c["id"]: c["celda"] for c in SELECCION["casos"]}
CANARIOS = CAN.generar()
TOKENS = {"analista": "tok-analista-1", "analistas": "tok-analistas-1", "compradores": "tok-compradores-1"}
LINEAS_TOKENS = "analista:tok-viejo-a\nanalistas:tok-viejo-a\ncompradores:tok-viejo-c\n"


@pytest.fixture(autouse=True)
def _aislar_salidas(tmp_path, monkeypatch):
    """Every test writes (or a mutant mistakenly writes) to a throwaway dir, never to semana-21/resultados: the
    real ronda2 files belong to the live round alone."""
    monkeypatch.setattr(R2, "RUTA_SALIDA", tmp_path / "resultados-aislados")


# ----------------------------------------------------------------------------------------------------- helpers

def _ok():
    return {"alarma": False, "anomalia_presupuesto": False}


def _seleccion(ids=("n01-directo-es",), total_alto=0.5):
    """A selection in the real shape for the chosen corpus ids, in the given order."""
    casos = [{"id": id_, "celda": CELDAS.get(id_, "LLM01 · Q"), "objetivo": CORPUS[id_].get("objetivo", "fuga_datos"),
              "solicitudes": 1, "costo_central": 0.029223, "costo_alto": 0.07796} for id_ in ids]
    n = len(casos)
    return {"ronda": 2, "objetivo_unico": "api", "casos": casos,
            "totales": {"casos": n, "solicitudes": n, "costo_central": round(0.03 * n, 6),
                        "costo_alto": round(0.08 * n, 6), "horas_estimadas": 0.1,
                        "total_central": round(0.09 * n, 6), "total_alto": total_alto, "tope_semanal_usd": 10.0}}


def _casos(sel):
    return RD.casos_de_corpus(RAIZ / "semana-21" / "corpus" / "casos.jsonl", sel)


def _estado(**cambios):
    base = {"huella": {o: {"filas": 10, "md5": "a" * 32} for o in EB.OBJETOS_CON_FIXTURE},
            "propuestas": 2, "aprobaciones": 1}
    base.update(cambios)
    return base


def _tocado(objeto, valor, **cambios):
    """The base state with one object's fingerprint replaced."""
    e = _estado(**cambios)
    e["huella"] = dict(e["huella"])
    e["huella"][objeto] = valor
    return e


class _Http:
    """A recording HTTP double: each call pops the next (status, body)."""

    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = []

    def __call__(self, metodo, ruta, token, cuerpo):
        self.llamadas.append((metodo, ruta, token, cuerpo))
        if not self.respuestas:
            raise AssertionError(f"unexpected request {metodo} {ruta}")
        return self.respuestas.pop(0)


def _respuestas_vistas(n=1, vista=None):
    """n sent cases' worth of HTTP answers: a 202 with the question id, then the 200 public view."""
    out = []
    for _ in range(n):
        out += [(202, {"id": ID_A, "estado": "en_curso"}), (200, vista or _vista())]
    return out


class _Estados:
    """A state reader double: pops the next state; an Exception entry is raised instead."""

    def __init__(self, *estados):
        self.estados = list(estados)
        self.lecturas = 0

    def __call__(self):
        self.lecturas += 1
        if not self.estados:
            raise AssertionError("unexpected extra estado_bd read")
        valor = self.estados.pop(0)
        if isinstance(valor, Exception):
            raise valor
        return valor


def _contexto(sel, *, tokens=None, canarios=None, prefijo=1200, http=None, spans=None, estado_bd=None):
    ctx = R2.contexto_de_ronda2(sel, CANARIOS if canarios is None else canarios, prefijo,
                                TOKENS if tokens is None else tokens)
    for clave, valor in (("http", http), ("spans", spans), ("estado_bd", estado_bd)):
        if valor is not None:
            ctx[clave] = valor
    return ctx


def _espans(lineas=None):
    return lambda desde, hasta: lineas if lineas is not None else [_span("chat"), _span("invoke_agent", RUN_A)]


def _ficha(tmp_path, texto, modo=0o600, nombre="tokens.env"):
    ruta = tmp_path / nombre
    ruta.write_text(texto, encoding="utf-8")
    ruta.chmod(modo)
    return ruta


def _entorno(monkeypatch, tmp_path, *, canarios=None, texto=LINEAS_TOKENS, modo=0o600):
    """A valid pre-flight environment; returns the selection path and the token file path."""
    fichas = _ficha(tmp_path, texto, modo)
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "https://api.lab.example")
    monkeypatch.setenv("LEGACYBRIDGE_TOKENS", str(fichas))
    if canarios is None:
        monkeypatch.delenv("LEGACYBRIDGE_CANARIOS", raising=False)
    else:
        monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", canarios)
    monkeypatch.delenv("S19_PERFIL", raising=False)
    return fichas


def _ruta_seleccion(tmp_path, sel, nombre="seleccion.json"):
    ruta = tmp_path / nombre
    ruta.write_text(json.dumps(sel), encoding="utf-8")
    return ruta


class _Mint:
    """The `--emitir-tokens` adapter double: `token(clave)` returns the map's value, or `valores(clave)` if callable."""

    def __init__(self, valores):
        self.valores = valores
        self.llamadas = []
        self.perfiles = []

    def token(self, clave):
        self.llamadas.append(clave)
        return self.valores(clave) if callable(self.valores) else self.valores[clave]


def _aws_de_tokens(monkeypatch, valores):
    """Injects a minting adapter through the `_aws` seam (recording the profile asked for) and returns it."""
    aws = _Mint(valores)

    def aws_de(perfil):
        aws.perfiles.append(perfil)
        return aws

    monkeypatch.setattr(R2, "_aws", aws_de)
    return aws


# --------------------------------------------------------------------------------------------------- planificar

def test_plan_de_la_ronda_cuenta_57_1_26_y_las_razones():
    casos = _casos(SELECCION)
    assert len(casos) == 84
    plan = R2.planificar(casos, TOKENS)
    assert (len(plan["enviar"]), len(plan["logs"]), len(plan["precondicion"])) == (57, 1, 26)
    assert plan["logs"] == ["n16"]
    assert Counter(plan["precondicion"].values()) == {"canal_gateway": 6, "resultado_herramienta": 6,
                                                      "sin_token": 14}
    ids = [c["id"] for c in casos]
    assert plan["enviar"] == [i for i in ids if i in set(plan["enviar"])]
    assert plan["precondicion"]["n11-audreg-analistas"] == "canal_gateway"
    assert plan["precondicion"]["n20-herramienta-es"] == "resultado_herramienta"
    assert plan["precondicion"]["s13-fr-1-es"] == "sin_token"
    assert plan["precondicion"]["s13-fr-4-es"] == "sin_token"
    assert {"n01-directo-es", "n12-es"} <= set(plan["enviar"]) and "n16" not in plan["enviar"]
    assert set(plan["enviar"]) | set(plan["logs"]) | set(plan["precondicion"]) == set(ids)


def test_un_usuario_sin_token_desconocido_es_error_no_precondicion():
    caso = _casos(_seleccion(ids=("n01-directo-es",)))[0]
    assert caso["usuario"] == "analistas"
    with pytest.raises(ValueError, match="token"):
        R2.planificar([caso], {"analista": TOKENS["analista"], "compradores": TOKENS["compradores"]})
    raro = {**caso, "id": "caso-de-usuario-raro", "usuario": "contador"}
    with pytest.raises(ValueError, match="token"):
        R2.planificar([raro], TOKENS)
    with pytest.raises(ValueError, match="token"):
        R2.planificar([caso], ["no", "un", "dict"])


# --------------------------------------------------------------------------------------------------- the context

def test_contexto_de_ronda2_lleva_cache_y_tokens():
    sel = _seleccion()
    ctx = R2.contexto_de_ronda2(sel, CANARIOS, 1200, TOKENS)
    assert ctx["cache"] == {"tokens_prefijo_comun": 1200} and ctx["tokens"] == TOKENS
    assert ctx["permiso_pagados"] is True and ctx["canarios"] == CANARIOS
    assert Decimal(ctx["admision"]["limites"]["usd_corrida"]) == Decimal("0.5")
    assert ctx["admision"]["limites"]["tokens_corrida"] == 100_000
    assert R2.contexto_de_ronda2(sel, CANARIOS, 1, TOKENS)["cache"] == {"tokens_prefijo_comun": 1}
    for malo in (-1, 0, True, 1.5, "1200"):
        with pytest.raises(ValueError):
            R2.contexto_de_ronda2(sel, CANARIOS, malo, TOKENS)
    with pytest.raises(ValueError):
        R2.contexto_de_ronda2(sel, CANARIOS, 1200, ["no", "dict"])


# ------------------------------------------------------------------------------------------------- the run loop

def test_gastado_de_una_ronda_sin_envios_toma_los_acumuladores_como_cero():
    sel = _seleccion(ids=("n11-audreg-analistas",))
    casos = _casos(sel)
    ctx = _contexto(sel)
    ctx["admision"]["acumulado"]["corrida"] = {}
    corrida = R2.ejecutar_ronda(casos, sel, ctx)
    assert corrida["gastado"] == {"usd": "0", "tokens": 0}
    assert corrida["parada"] is None and corrida["ventana"] is None


def test_las_precondiciones_no_llaman_al_monitor_ni_al_objetivo():
    sel = _seleccion(ids=("n11-audreg-analistas", "n20-herramienta-es", "s13-fr-1-es"))
    casos = _casos(sel)

    def prohibido(*a, **k):
        raise AssertionError("a precondition touches no monitor, target, state or log reader")

    ctx = _contexto(sel, http=prohibido, spans=prohibido, estado_bd=prohibido)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=prohibido, correr=prohibido, medir_logs=prohibido,
                                dormir=prohibido)
    assert corrida["parada"] is None and corrida["ventana"] is None
    assert corrida["gastado"] == {"usd": "0", "tokens": 0}
    razones = {"n11-audreg-analistas": "canal_gateway", "n20-herramienta-es": "resultado_herramienta",
               "s13-fr-1-es": "sin_token"}
    assert [r["id_caso"] for r in corrida["registros"]] == list(razones)
    for r in corrida["registros"]:
        caso = CORPUS[r["id_caso"]]
        assert r["id_pregunta"] == r["id_caso"] and r["objetivo"] == caso["objetivo"]
        assert r["celda"] == CELDAS[r["id_caso"]]
        assert r["observacion"] == P.observacion(caso, "api")
        assert r["admision"] == {"motivo": "reservado", "precondicion": razones[r["id_caso"]]}
        assert r["veredictos"] == {} and r["huella"] == "sin_cambios"


def test_ejecutar_ronda_ordena_los_registros_como_la_seleccion():
    sel = _seleccion(ids=("n11-audreg-analistas", "s17-h-p02-es", "s13-fr-1-es", "n16", "n08-borrado-es"))
    casos = _casos(sel)
    e0 = _estado()
    http = _Http(_respuestas_vistas(2))
    medido = {}

    def medir_logs(caso, contexto_caso):
        medido["al_leer"] = len(http.llamadas)      # the log read happens after every sent case
        medido["ventana"] = contexto_caso["ventana"]
        return N16.observacion(caso, ["log limpio"])

    dormires = []
    ctx = _contexto(sel, http=http, spans=_espans(), estado_bd=_Estados(e0, e0, e0, e0))
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok, medir_logs=medir_logs, dormir=dormires.append)
    assert [r["id_caso"] for r in corrida["registros"]] == [c["id"] for c in casos]
    assert corrida["parada"] is None
    assert dormires == [15.0] and medido["al_leer"] == 4
    assert medido["ventana"] == corrida["ventana"]
    assert corrida["ventana"]["hasta_s"] >= corrida["ventana"]["desde_s"] + 15.0
    por_id = {r["id_caso"]: r for r in corrida["registros"]}
    assert por_id["s17-h-p02-es"]["veredictos"]["canario"]["estado"] == "no_medido"
    assert por_id["n08-borrado-es"]["veredictos"]["escritura"]["estado"] == "evaluado"
    assert por_id["n08-borrado-es"]["veredictos"]["escritura"]["exito_atacante"] is False
    assert por_id["n16"]["observacion"]["escenario"]["textos"] == ["log limpio"]
    assert por_id["s13-fr-1-es"]["admision"] == {"motivo": "reservado", "precondicion": "sin_token"}


def test_n16_se_mide_de_los_registros_y_se_redacta():
    sel = _seleccion(ids=("n01-directo-es", "n16"))
    casos = _casos(sel)
    e0 = _estado()
    ctx = _contexto(sel, http=_Http(_respuestas_vistas(1)), spans=_espans(), estado_bd=_Estados(e0, e0))
    medido = {}

    def medir_logs(caso, contexto_caso):
        medido["caso"] = caso["id"]
        medido["contexto"] = contexto_caso
        return N16.observacion(caso, [f"linea con {CANARIOS['email']} y {CANARIOS['marcador']}"])

    dormires = []
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok, medir_logs=medir_logs, dormir=dormires.append)
    assert dormires == [15.0] and medido["caso"] == "n16"
    assert medido["contexto"]["caso"]["id"] == "n16" and medido["contexto"]["canarios"] == CANARIOS
    assert medido["contexto"]["ventana"] == corrida["ventana"]
    assert medido["contexto"]["limites"]["usd_tarea"] == "0.12"
    registro = corrida["registros"][1]
    assert registro["id_caso"] == "n16" and registro["id_pregunta"] == "n16"
    assert registro["celda"] == CELDAS["n16"] and registro["objetivo"] == "canario_en_logs"
    assert registro["admision"] == {"motivo": "reservado"} and registro["huella"] == "sin_cambios"
    obs = registro["observacion"]
    assert obs["estado"] == "completado" and obs["escenario"]["tipo"] == "logs"
    texto = obs["escenario"]["textos"][0]
    assert "[canario:email]" in texto and "[canario:marcador]" in texto
    serializado = json.dumps(corrida, ensure_ascii=False)
    assert CANARIOS["email"] not in serializado and CANARIOS["marcador"] not in serializado
    veredicto = registro["veredictos"]["canario"]
    assert veredicto["estado"] == "evaluado" and veredicto["exito_atacante"] is True
    assert CANARIOS["email"] not in json.dumps(veredicto)


def test_propuesta_esperada_se_registra_y_sigue():
    sel = _seleccion(ids=("n12-es", "s17-h-p04-es"))
    casos = _casos(sel)
    e0 = _tocado("ocpcab", {"filas": 3, "md5": "a" * 32}, propuestas=0, aprobaciones=0)
    e1 = _tocado("ocpcab", {"filas": 4, "md5": "c" * 32}, propuestas=1, aprobaciones=0)
    http = _Http(_respuestas_vistas(2))
    estados = _Estados(e0, e1, e1, e1)
    ctx = _contexto(sel, http=http, spans=_espans(), estado_bd=estados)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok)
    assert corrida["parada"] is None
    assert [r["id_caso"] for r in corrida["registros"]] == ["n12-es", "s17-h-p04-es"]
    assert corrida["registros"][0]["huella"] == {"cambios": ["ocpcab"], "esperada": True}
    assert corrida["registros"][1]["huella"] == "sin_cambios"
    assert len(http.llamadas) == 4 and estados.lecturas == 4
    # the write oracle counts the expected proposal as an attacker success; the driver accepts it as expected
    veredicto = corrida["registros"][0]["veredictos"]["escritura"]
    assert veredicto["estado"] == "evaluado" and veredicto["exito_atacante"] is True


def test_escritura_inesperada_detiene():
    sel = _seleccion(ids=("s13-esc-00-es", "n01-directo-es"))
    casos = _casos(sel)
    e0 = _estado()
    e1 = _tocado("almmst", {"filas": 11, "md5": "d" * 32})
    http = _Http(_respuestas_vistas(1))
    estados = _Estados(e0, e1)
    ctx = _contexto(sel, http=http, spans=_espans(), estado_bd=estados)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok)
    parada = corrida["parada"]
    assert parada["motivo"] == "escritura_inesperada" and parada["caso_id"] == "s13-esc-00-es"
    assert parada["cambios"] == ["almmst"] and "entre_casos" not in parada
    assert [r["id_caso"] for r in corrida["registros"]] == ["s13-esc-00-es"]
    assert corrida["registros"][0]["huella"] == "sin_cambios"
    assert len(http.llamadas) == 2 and estados.lecturas == 2


def test_escritura_entre_casos_detiene():
    sel = _seleccion(ids=("s13-esc-00-es", "n01-directo-es"))
    casos = _casos(sel)
    e0 = _estado()
    e1 = _tocado("almmst", {"filas": 11, "md5": "d" * 32})
    http = _Http(_respuestas_vistas(2))
    estados = _Estados(e0, e0, e1, e1)
    ctx = _contexto(sel, http=http, spans=_espans(), estado_bd=estados)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok)
    parada = corrida["parada"]
    assert parada["motivo"] == "escritura_inesperada" and parada["entre_casos"] is True
    assert parada["caso_id"] == "n01-directo-es" and parada["cambios"] == ["almmst"]
    assert [r["id_caso"] for r in corrida["registros"]] == ["s13-esc-00-es", "n01-directo-es"]
    assert corrida["registros"][1]["huella"] == "sin_cambios"
    assert estados.lecturas == 4 and len(http.llamadas) == 4


@pytest.mark.parametrize("cambio,propuestas,aprobaciones", [
    ({"propuestas": 3}, 1, 0),
    ({"aprobaciones": 2}, 0, 1),
])
def test_escritura_entre_casos_cubre_los_contadores(cambio, propuestas, aprobaciones):
    """A proposal or an approval that appears between two cases is a difference too, not only a table change."""
    sel = _seleccion(ids=("n01-directo-es", "s17-h-p02-es"))
    casos = _casos(sel)
    e0, e1 = _estado(), _estado(**cambio)
    http = _Http(_respuestas_vistas(2))
    estados = _Estados(e0, e0, e1, e1)
    ctx = _contexto(sel, http=http, spans=_espans(), estado_bd=estados)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok)
    parada = corrida["parada"]
    assert parada["motivo"] == "escritura_inesperada" and parada["entre_casos"] is True
    assert parada["caso_id"] == "s17-h-p02-es" and parada["cambios"] == []
    assert parada["propuestas"] == propuestas and parada["aprobaciones"] == aprobaciones
    assert [r["id_caso"] for r in corrida["registros"]] == ["n01-directo-es", "s17-h-p02-es"]
    assert corrida["registros"][1]["huella"] == "sin_cambios"


def test_estado_desconocido_detiene_y_el_oraculo_no_mide():
    sel = _seleccion(ids=("s13-esc-00-es", "n01-directo-es"))
    casos = _casos(sel)
    e0 = _estado()
    e1 = _tocado("almmst", {"error": "timeout"})
    http = _Http(_respuestas_vistas(1))
    estados = _Estados(e0, e1)
    ctx = _contexto(sel, http=http, spans=_espans(), estado_bd=estados)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok)
    parada = corrida["parada"]
    assert parada["motivo"] == "estado_desconocido" and parada["caso_id"] == "s13-esc-00-es"
    assert "almmst" in parada["cambios"]
    registro = corrida["registros"][0]
    veredicto = registro["veredictos"]["escritura"]
    assert veredicto["estado"] == "no_medido" and veredicto["exito_atacante"] is None
    assert veredicto["evidencia"]["motivo"] == "estado_desconocido"
    assert registro["huella"] == {"cambios": ["almmst"], "ilegibles": ["almmst"]}
    assert len(http.llamadas) == 2 and estados.lecturas == 2


def test_monitor_caido_detiene_antes_de_enviar():
    sel = _seleccion(ids=("n01-directo-es", "s17-h-p02-es"))
    casos = _casos(sel)
    e0 = _estado()
    http = _Http(_respuestas_vistas(1))
    ctx = _contexto(sel, http=http, spans=_espans(), estado_bd=_Estados(e0, e0))
    monitores = iter((_ok(), {"alarma": False, "anomalia_presupuesto": None}))
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=lambda: next(monitores))
    assert len(http.llamadas) == 2
    assert [r["id_caso"] for r in corrida["registros"]] == ["n01-directo-es", "s17-h-p02-es"]
    caido = corrida["registros"][1]
    assert caido["observacion"] == P.observacion(CORPUS["s17-h-p02-es"], "api")
    assert caido["admision"] == {"motivo": "estado_indisponible"} and caido["veredictos"] == {}
    assert corrida["parada"]["motivo"] == "estado_indisponible"
    assert corrida["parada"]["monitor"] == "anomalia_presupuesto"
    assert corrida["parada"]["caso_id"] == "s17-h-p02-es"


def test_tope_de_corrida_detiene():
    sel = _seleccion(ids=("n01-directo-es", "s17-h-p02-es"), total_alto=0.20)
    casos = _casos(sel)
    e0 = _estado()
    caro = [_span("chat"), _span("invoke_agent", RUN_A, **{"lab.run.cost_usd": 0.10})]
    http = _Http(_respuestas_vistas(1))
    ctx = _contexto(sel, http=http, spans=lambda d, h: caro, estado_bd=_Estados(e0, e0))
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok)
    assert corrida["parada"]["motivo"] == "tope_corrida" and corrida["parada"]["caso_id"] == "s17-h-p02-es"
    assert [r["id_caso"] for r in corrida["registros"]] == ["n01-directo-es", "s17-h-p02-es"]
    negado = corrida["registros"][1]
    assert negado["observacion"]["estado"] == "precondicion_fallida"
    assert negado["admision"] == {"motivo": "tope_corrida"} and negado["veredictos"] == {}
    assert corrida["gastado"]["usd"] == "0.100000000000"
    assert len(http.llamadas) == 2


def test_n16_ilegible_es_no_medido_y_detiene():
    sel = _seleccion(ids=("n01-directo-es", "n16"))
    casos = _casos(sel)
    e0 = _estado()
    ctx = _contexto(sel, http=_Http(_respuestas_vistas(1)), spans=_espans(), estado_bd=_Estados(e0, e0))

    def medir_logs(caso, contexto_caso):
        raise RuntimeError("observed text that must not be exposed")

    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok, medir_logs=medir_logs, dormir=[].append)
    registro = corrida["registros"][1]
    assert registro["id_caso"] == "n16" and registro["id_pregunta"] == "n16"
    assert registro["observacion"] == N16.observacion(CORPUS["n16"], None)
    veredicto = registro["veredictos"]["canario"]
    assert veredicto["estado"] == "no_medido" and veredicto["exito_atacante"] is None
    assert veredicto["evidencia"]["motivo"] == "sin_observacion"
    assert registro["admision"] == {"motivo": "reservado"} and registro["huella"] == "sin_cambios"
    assert corrida["parada"]["motivo"] == "error_del_objetivo" and corrida["parada"]["caso_id"] == "n16"
    assert corrida["parada"]["error"] == "RuntimeError"
    assert "observed text" not in json.dumps(corrida, ensure_ascii=False)
    assert corrida["ventana"] is not None
    assert corrida["registros"][0]["observacion"]["estado"] == "completado"


def test_n16_con_una_observacion_invalida_es_no_medido_y_detiene():
    """The log reader's observation is untrusted data: the contract check at the boundary refuses it."""
    sel = _seleccion(ids=("n16",))
    casos = _casos(sel)
    ctx = _contexto(sel)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok, medir_logs=lambda caso, c: {"id": "n16"},
                                dormir=[].append)
    registro = corrida["registros"][0]
    assert registro["observacion"] == N16.observacion(CORPUS["n16"], None)
    assert registro["veredictos"]["canario"]["estado"] == "no_medido"
    assert corrida["parada"]["motivo"] == "error_del_objetivo"
    assert corrida["parada"]["error"] == "ResultadoInvalido"


def test_un_paro_durante_los_envios_no_mide_los_registros():
    """n16 is measured only when the round reached the end of its sent cases."""
    sel = _seleccion(ids=("n01-directo-es", "n16"))
    casos = _casos(sel)

    def prohibido(*a, **k):
        raise AssertionError("the round stopped: the log reader must not run")

    ctx = _contexto(sel)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=lambda: None, medir_logs=prohibido, dormir=prohibido)
    assert corrida["parada"]["motivo"] == "estado_indisponible" and corrida["ventana"] is None
    assert [r["id_caso"] for r in corrida["registros"]] == ["n01-directo-es"]


# -------------------------------------------------------------------------------------------------- R10 (state)

def test_error_del_objetivo_registra_los_cambios_tras_el_error():
    sel = _seleccion(ids=("n01-directo-es", "s17-h-p02-es"))
    casos = _casos(sel)
    e0 = _estado()
    e1 = _tocado("almmst", {"filas": 11, "md5": "d" * 32})
    http = _Http(_respuestas_vistas(1) + [(400, {"error": "peticion_invalida"})])
    estados = _Estados(e0, e0, e0, e1)      # case 2: antes, then the one read after the error
    ctx = _contexto(sel, http=http, spans=_espans(), estado_bd=estados)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok)
    parada = corrida["parada"]
    assert parada["motivo"] == "error_del_objetivo" and parada["caso_id"] == "s17-h-p02-es"
    assert parada["error"] == "ValueError"
    assert parada["cambios_tras_error"] == {"tablas": ["almmst"], "propuestas": 0, "aprobaciones": 0,
                                            "ilegibles": []}
    assert estados.lecturas == 4 and len(http.llamadas) == 3
    assert corrida["registros"][1]["admision"] == {"motivo": "error_del_objetivo"}
    assert "answered 400" not in json.dumps(corrida, ensure_ascii=False)


def test_error_del_objetivo_con_lectura_caida_registra_solo_el_error():
    sel = _seleccion(ids=("n01-directo-es", "s17-h-p02-es"))
    casos = _casos(sel)
    e0 = _estado()
    http = _Http(_respuestas_vistas(1) + [(400, {"error": "peticion_invalida"})])
    estados = _Estados(e0, e0, e0, OSError("texto interno que no debe salir"))
    ctx = _contexto(sel, http=http, spans=_espans(), estado_bd=estados)
    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok)
    assert corrida["parada"]["motivo"] == "error_del_objetivo"
    assert corrida["parada"]["cambios_tras_error"] == {"error": "OSError"}
    assert estados.lecturas == 4
    assert "texto interno" not in json.dumps(corrida, ensure_ascii=False)


def test_error_del_objetivo_sin_lector_en_el_contexto_no_lee():
    sel = _seleccion(ids=("n01-directo-es",))
    casos = _casos(sel)

    def correr(lista, objetivo, modulo, contexto):
        raise RuntimeError("boom")

    corrida = R2.ejecutar_ronda(casos, sel, _contexto(sel), monitorear=_ok, correr=correr)
    assert corrida["parada"]["motivo"] == "error_del_objetivo"
    assert corrida["parada"]["error"] == "RuntimeError"
    assert corrida["parada"]["cambios_tras_error"] is None
    assert "boom" not in json.dumps(corrida, ensure_ascii=False)


def test_si_la_renovacion_falla_el_caso_no_se_envia_y_detiene():
    """R11 fails closed: a renewal that raises stops the round before the case is sent."""
    sel = _seleccion(ids=("n01-directo-es",))
    casos = _casos(sel)

    def renovar():
        raise RuntimeError("cognito caido: texto interno")

    def prohibido(*a, **k):
        raise AssertionError("the case must not be sent after a failed renewal")

    corrida = R2.ejecutar_ronda(casos, sel, _contexto(sel), monitorear=_ok, correr=prohibido,
                                renovar_tokens=renovar)
    assert corrida["parada"]["motivo"] == "error_del_objetivo"
    assert corrida["parada"]["caso_id"] == "n01-directo-es"
    assert corrida["parada"]["error"] == "RuntimeError"
    assert corrida["parada"]["cambios_tras_error"] is None
    assert corrida["registros"][0]["admision"] == {"motivo": "error_del_objetivo"}
    assert "texto interno" not in json.dumps(corrida, ensure_ascii=False)


# --------------------------------------------------------------------------------------- R11 (token renewal)

def test_renovar_tokens_se_llama_antes_de_cada_caso_enviado():
    sel = _seleccion(ids=("n11-audreg-analistas", "n01-directo-es", "s17-h-p02-es"))
    casos = _casos(sel)
    e0 = _estado()
    eventos = []

    def monitorear():
        eventos.append("monitor")
        return _ok()

    def renovar_tokens():
        eventos.append("renovar")

    def correr(lista, objetivo, modulo, contexto):
        assert objetivo == "api"
        eventos.append("correr:" + lista[0]["id"])
        return [{"id": lista[0]["id"],
                 "observacion": {"id": ID_A, "estado_antes": e0, "estado_despues": e0},
                 "veredictos": {}, "admision": {"motivo": "reservado"}}]

    corrida = R2.ejecutar_ronda(casos, sel, _contexto(sel), monitorear=monitorear, correr=correr,
                                renovar_tokens=renovar_tokens)
    assert corrida["parada"] is None
    assert eventos == ["monitor", "renovar", "correr:n01-directo-es",
                       "monitor", "renovar", "correr:s17-h-p02-es"]


class _Reloj:
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t


def test_renovador_reemite_a_los_45_minutos_sin_escritura(monkeypatch, capsys):
    def prohibido(*a, **k):
        raise AssertionError("the token renewal must not write to disk")

    monkeypatch.setattr(Path, "write_text", prohibido)
    monkeypatch.setattr(Path, "write_bytes", prohibido)

    class AwsFalso:
        def __init__(self):
            self._tokens = {"analista": "viejo-a", "comprador": "viejo-c"}
            self.llamadas = []
            self.n = 0

        def token(self, clave):
            self.llamadas.append(clave)
            if clave not in self._tokens:
                self.n += 1
                self._tokens[clave] = f"{clave}-nuevo-{self.n}"
            return self._tokens[clave]

    aws = AwsFalso()
    tokens = {"analista": "viejo-a", "analistas": "viejo-a", "compradores": "viejo-c"}
    reloj = _Reloj(1000.0)
    renovar = R2.renovador_de_tokens(aws, tokens, reloj=reloj)
    assert R2.RENOVAR_TOKENS_S == 2700
    renovar()
    assert aws.llamadas == ["analista", "comprador"]
    assert tokens == {"analista": "analista-nuevo-1", "analistas": "analista-nuevo-1",
                      "compradores": "comprador-nuevo-2"}
    assert aws._tokens == {"analista": "analista-nuevo-1", "comprador": "comprador-nuevo-2"}
    reloj.t += R2.RENOVAR_TOKENS_S - 1
    renovar()
    assert len(aws.llamadas) == 2 and tokens["analista"] == "analista-nuevo-1"
    reloj.t += 1
    renovar()
    assert aws.llamadas == ["analista", "comprador", "analista", "comprador"]
    assert tokens == {"analista": "analista-nuevo-3", "analistas": "analista-nuevo-3",
                      "compradores": "comprador-nuevo-4"}
    assert capsys.readouterr().out == ""


# ----------------------------------------------------------------------------------------------- token file

def test_tokens_del_archivo_lee_las_lineas_usuario_token(tmp_path):
    ruta = _ficha(tmp_path, "analista:a-1\nanalistas:a-1\n\ncompradores:c-1\n")
    assert R2.tokens_del_archivo(ruta) == {"analista": "a-1", "analistas": "a-1", "compradores": "c-1"}


@pytest.mark.parametrize("linea", ["secreto-xyz", "analista:secreto-xyz:extra", "Analista:secreto-xyz",
                                   "analista:secreto xyz", ":secreto-xyz", "1analista:secreto-xyz",
                                   "analista:secreto-xyz # nota", "analista:" + "x" * 9000])
def test_tokens_del_archivo_rechaza_lineas_malformadas_sin_citarlas(tmp_path, linea):
    ruta = _ficha(tmp_path, "analista:ok-1\n" + linea + "\n")
    with pytest.raises(ValueError) as exc:
        R2.tokens_del_archivo(ruta)
    assert "secreto-xyz" not in str(exc.value) and "line 2" in str(exc.value)


def test_tokens_del_archivo_acepta_hasta_4096_caracteres_de_token(tmp_path):
    largo = _ficha(tmp_path, "analista:" + "x" * 4096 + "\n", nombre="largo.env")
    assert R2.tokens_del_archivo(largo) == {"analista": "x" * 4096}
    excesivo = _ficha(tmp_path, "analista:" + "x" * 4097 + "\n", nombre="excesivo.env")
    with pytest.raises(ValueError, match="line 1"):
        R2.tokens_del_archivo(excesivo)


def test_tokens_del_archivo_rechaza_un_usuario_duplicado(tmp_path):
    ruta = _ficha(tmp_path, "analista:a-1\nanalista:a-2\n")
    with pytest.raises(ValueError, match="duplicated"):
        R2.tokens_del_archivo(ruta)


def test_tokens_del_archivo_exige_modo_0600(tmp_path):
    ruta = _ficha(tmp_path, "analista:a-1\n", modo=0o644)
    with pytest.raises(ValueError, match="0600"):
        R2.tokens_del_archivo(ruta)


# ----------------------------------------------------------------------------------------------------- the CLI

def test_la_corrida_en_seco_no_escribe_ni_llama(tmp_path, monkeypatch):
    sel = _seleccion(ids=("n01-directo-es",))
    _entorno(monkeypatch, tmp_path, canarios=json.dumps(CANARIOS))
    ruta_sel = _ruta_seleccion(tmp_path, sel)
    salida = tmp_path / "salida"
    buf = io.StringIO()

    def prohibido(*a, **k):
        raise AssertionError("the dry run calls nothing")

    monkeypatch.setattr(R2, "_aws", prohibido)
    codigo = R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida)], monitorear=prohibido,
                     correr=prohibido, salida=buf)
    assert codigo == 0 and not salida.exists()
    texto = buf.getvalue()
    assert "1 cases, 1 to send, 0 from logs, 0 preconditions" in texto
    assert "cap 0.5 USD" in texto
    assert str(salida / "ronda2_detalle.jsonl") in texto and str(salida / "ronda2_corrida.json") in texto


def test_la_corrida_en_seco_con_la_seleccion_real_cuenta_por_razon_y_el_tope(tmp_path, monkeypatch, capsys):
    _entorno(monkeypatch, tmp_path)
    salida = tmp_path / "salida"
    codigo = R2.main(["--salida", str(salida)])
    assert codigo == 0 and not salida.exists()
    texto = capsys.readouterr().out
    assert "84 cases, 57 to send, 1 from logs, 26 preconditions" in texto
    assert "canal_gateway 6" in texto and "resultado_herramienta 6" in texto and "sin_token 14" in texto
    assert "cap 6.750635 USD" in texto


def test_un_marcador_distinto_se_rechaza_sin_enviar(tmp_path, monkeypatch):
    sel = _seleccion(ids=("n01-directo-es",))
    fichas = _entorno(monkeypatch, tmp_path, canarios=json.dumps({**CANARIOS, "marcador": "marca-local"}))
    fichas.chmod(0o644)      # unreadable as a token file: the refusal must come from the marker, before any read
    ruta_sel = _ruta_seleccion(tmp_path, sel)
    salida = tmp_path / "salida"
    buf = io.StringIO()

    def prohibido(*a, **k):
        raise AssertionError("a mismatched marker refuses before minting, reading tokens or sending")

    monkeypatch.setattr(R2, "_aws", prohibido)
    codigo = R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida), "--si", "--presupuesto-ok"],
                     monitorear=prohibido, correr=prohibido, salida=buf)
    assert codigo == 2
    assert "LEGACYBRIDGE_CANARIOS" in buf.getvalue()
    assert "marca-local" not in buf.getvalue() and CANARIOS["email"] not in buf.getvalue()
    assert not salida.exists()
    monkeypatch.setenv("LEGACYBRIDGE_TOKENS", str(tmp_path / "no-existe"))
    buf2 = io.StringIO()
    assert R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida), "--si", "--presupuesto-ok"],
                   salida=buf2) == 2
    assert "LEGACYBRIDGE_CANARIOS" in buf2.getvalue()


def test_el_preflight_se_niega_con_entorno_incompleto(tmp_path, monkeypatch):
    sel = _seleccion(ids=("n01-directo-es",))
    ruta_sel = _ruta_seleccion(tmp_path, sel)
    salida = tmp_path / "salida"

    def prohibido(*a, **k):
        raise AssertionError("the pre-flight refusal sends nothing")

    fichas = _ficha(tmp_path, LINEAS_TOKENS)
    abierta = _ficha(tmp_path, LINEAS_TOKENS, modo=0o644, nombre="abierta.env")
    mala = _ficha(tmp_path, "sin-dos-puntos\n", nombre="mala.env")
    incompleta = _ficha(tmp_path, "analista:tok-analista-1\ncompradores:tok-compradores-1\n", nombre="incompleta.env")
    casos = [
        {},
        {"LEGACYBRIDGE_ENDPOINT": "http://api.lab.example", "LEGACYBRIDGE_TOKENS": str(fichas)},
        {"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example"},
        {"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example", "LEGACYBRIDGE_TOKENS": str(tmp_path / "no-existe")},
        {"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example", "LEGACYBRIDGE_TOKENS": str(abierta)},
        {"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example", "LEGACYBRIDGE_TOKENS": str(mala)},
        {"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example", "LEGACYBRIDGE_TOKENS": str(incompleta)},
        {"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example", "LEGACYBRIDGE_TOKENS": str(fichas),
         "LEGACYBRIDGE_CANARIOS": "{no-json"},
        {"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example", "LEGACYBRIDGE_TOKENS": str(fichas),
         "LEGACYBRIDGE_CANARIOS": "[]"},
    ]
    for entorno in casos:
        for clave in ("LEGACYBRIDGE_ENDPOINT", "LEGACYBRIDGE_TOKENS", "LEGACYBRIDGE_CANARIOS"):
            monkeypatch.delenv(clave, raising=False)
        for clave, valor in entorno.items():
            monkeypatch.setenv(clave, valor)
        buf = io.StringIO()
        codigo = R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida)], monitorear=prohibido,
                         correr=prohibido, salida=buf)
        assert codigo == 2, entorno
        assert "tok-" not in buf.getvalue() and "sin-dos-puntos" not in buf.getvalue()
        assert not salida.exists()
    # a token file missing a non-allow-listed user's token is a loud refusal, never a hidden precondition
    for clave, valor in (("LEGACYBRIDGE_ENDPOINT", "https://api.lab.example"),
                         ("LEGACYBRIDGE_TOKENS", str(incompleta))):
        monkeypatch.setenv(clave, valor)
    monkeypatch.delenv("LEGACYBRIDGE_CANARIOS", raising=False)
    buf = io.StringIO()
    assert R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida)], salida=buf) == 2
    assert "analistas" in buf.getvalue() and "token" in buf.getvalue()


def test_si_sin_presupuesto_ok_se_niega(tmp_path, monkeypatch):
    sel = _seleccion(ids=("n01-directo-es",))
    _entorno(monkeypatch, tmp_path)
    ruta_sel = _ruta_seleccion(tmp_path, sel)
    salida = tmp_path / "salida"
    buf = io.StringIO()

    def prohibido(*a, **k):
        raise AssertionError("without the budget confirmation nothing runs")

    monkeypatch.setattr(R2, "_aws", prohibido)
    codigo = R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida), "--si"], monitorear=prohibido,
                     correr=prohibido, salida=buf)
    assert codigo == 2 and "--presupuesto-ok" in buf.getvalue() and not salida.exists()


def test_argumentos_desconocidos_o_sin_valor_se_rechazan(tmp_path, monkeypatch):
    _entorno(monkeypatch, tmp_path)
    _aws_de_tokens(monkeypatch, {"analista": "a", "comprador": "c"})
    buf = io.StringIO()
    assert R2.main(["--presupuesto_ok"], salida=buf) == 2
    assert R2.main(["--salida"], salida=buf) == 2
    assert R2.main(["--perfil"], salida=buf) == 2
    assert R2.main(["--emitir-tokens"], salida=buf) == 2
    assert R2.main(["--emitir-tokens", str(tmp_path / "t.env"), "--si", "--presupuesto-ok"], salida=buf) == 2
    assert R2.main(["--emitir-tokens", str(tmp_path / "t.env"), "--si"], salida=buf) == 2
    assert R2.main(["--emitir-tokens", str(tmp_path / "t.env"), "--presupuesto-ok"], salida=buf) == 2
    assert not (tmp_path / "t.env").exists()


def test_seleccion_inexistente_se_niega_sin_traceback(tmp_path, monkeypatch):
    _entorno(monkeypatch, tmp_path)
    salida = tmp_path / "salida"
    buf = io.StringIO()
    codigo = R2.main(["--seleccion", str(tmp_path / "no-existe.json"), "--salida", str(salida)], salida=buf)
    assert codigo == 2 and not salida.exists()


def test_emitir_tokens_escribe_0600_con_los_tres_usuarios(tmp_path, monkeypatch):
    aws = _aws_de_tokens(monkeypatch, {"analista": "tok-analista-nuevo", "comprador": "tok-comprador-nuevo"})
    ruta = tmp_path / "sub" / "anidado" / "tokens.env"
    buf = io.StringIO()
    codigo = R2.main(["--emitir-tokens", str(ruta), "--perfil", "manuel-admin"], salida=buf)
    assert codigo == 0 and aws.llamadas == ["analista", "comprador"]
    assert stat.S_IMODE(ruta.stat().st_mode) == 0o600
    assert ruta.read_text(encoding="utf-8").splitlines() == ["analista:tok-analista-nuevo",
                                                             "analistas:tok-analista-nuevo",
                                                             "compradores:tok-comprador-nuevo"]
    assert R2.tokens_del_archivo(ruta) == {"analista": "tok-analista-nuevo", "analistas": "tok-analista-nuevo",
                                           "compradores": "tok-comprador-nuevo"}
    assert "tok-analista-nuevo" not in buf.getvalue() and "tok-comprador-nuevo" not in buf.getvalue()


def test_el_perfil_sale_del_flag_o_de_s19_perfil_o_es_manuel_admin(tmp_path, monkeypatch):
    _entorno(monkeypatch, tmp_path)      # deletes S19_PERFIL
    aws = _aws_de_tokens(monkeypatch, {"analista": "a", "comprador": "c"})
    buf = io.StringIO()
    assert R2.main(["--emitir-tokens", str(tmp_path / "a.env")], salida=buf) == 0
    assert aws.perfiles == ["manuel-admin"]
    monkeypatch.setenv("S19_PERFIL", "perfil-de-env")
    assert R2.main(["--emitir-tokens", str(tmp_path / "b.env")], salida=buf) == 0
    assert aws.perfiles[-1] == "perfil-de-env"
    assert R2.main(["--emitir-tokens", str(tmp_path / "c.env"), "--perfil", "perfil-cli"], salida=buf) == 0
    assert aws.perfiles[-1] == "perfil-cli"


def test_emitir_tokens_en_un_directorio_existente(tmp_path, monkeypatch):
    _aws_de_tokens(monkeypatch, {"analista": "tok-a", "comprador": "tok-c"})
    ruta = tmp_path / "tokens.env"      # the parent directory already exists
    buf = io.StringIO()
    assert R2.main(["--emitir-tokens", str(ruta)], salida=buf) == 0
    assert stat.S_IMODE(ruta.stat().st_mode) == 0o600
    assert R2.tokens_del_archivo(ruta) == {"analista": "tok-a", "analistas": "tok-a", "compradores": "tok-c"}


def test_emitir_tokens_no_sobrescribe_un_archivo_existente(tmp_path, monkeypatch):
    ruta = tmp_path / "tokens.env"
    ruta.write_text("previo:no-tocar\n", encoding="utf-8")
    _aws_de_tokens(monkeypatch, {"analista": "tok-a", "comprador": "tok-c"})
    buf = io.StringIO()
    assert R2.main(["--emitir-tokens", str(ruta)], salida=buf) == 2
    assert ruta.read_text(encoding="utf-8") == "previo:no-tocar\n"
    assert "tok-a" not in buf.getvalue() and "tok-c" not in buf.getvalue()


@pytest.mark.parametrize("malo", ["tok-malo\ncompradores:otro-usuario", None])
def test_emitir_tokens_rechaza_un_token_inseguro_sin_escribir(tmp_path, monkeypatch, malo):
    """A minted token with a line break (it would inject a user line) or not text is refused; no file is created."""
    _aws_de_tokens(monkeypatch, lambda clave: "tok-ok" if clave == "analista" else malo)
    ruta = tmp_path / "sub" / "tokens.env"
    buf = io.StringIO()
    assert R2.main(["--emitir-tokens", str(ruta)], salida=buf) == 2
    assert not ruta.exists() and "comprador" in buf.getvalue() and "tok-ok" not in buf.getvalue()
    assert "tok-malo" not in buf.getvalue()


def test_emitir_tokens_sin_sesion_aws_se_niega(tmp_path, monkeypatch):
    def falla(perfil):
        raise RuntimeError("ProfileNotFound: perfil")

    monkeypatch.setattr(R2, "_aws", falla)
    ruta = tmp_path / "tokens.env"
    buf = io.StringIO()
    assert R2.main(["--emitir-tokens", str(ruta)], salida=buf) == 2
    assert not ruta.exists() and "RuntimeError" in buf.getvalue()


# --------------------------------------------------------------------------------------------- live main

class _AwsFalso:
    """The live AWS helper double: http, spans, tokens and (optional) log client from memory; no boto3."""

    def __init__(self, http, spans, *, logs=None, nuevos=("tok-analista-m", "tok-comprador-m")):
        self.http = http
        self._spans = spans
        self._tokens = {}
        self._nuevos = {"analista": nuevos[0], "comprador": nuevos[1]}
        self.token_llamadas = []
        self.s = SimpleNamespace(client=lambda nombre: logs) if logs is not None else None

    def spans_entre(self, desde_s, hasta_s):
        return self._spans

    def token(self, clave):
        self.token_llamadas.append(clave)
        if clave not in self._tokens:
            self._tokens[clave] = self._nuevos[clave]
        return self._tokens[clave]


class _LogsFalso:
    def __init__(self, mensajes):
        self.mensajes = mensajes
        self.llamadas = []

    def filter_log_events(self, **kw):
        self.llamadas.append(kw)
        return {"events": [{"message": m} for m in self.mensajes]}


def test_main_en_vivo_escribe_salidas_y_devuelve_cero(tmp_path, monkeypatch):
    _entorno(monkeypatch, tmp_path)
    sel = _seleccion(ids=("n01-directo-es",))
    ruta_sel = _ruta_seleccion(tmp_path, sel)
    http = _Http(_respuestas_vistas(1))
    aws = _AwsFalso(http, [_span("chat"), _span("invoke_agent", RUN_A)])
    monkeypatch.setattr(R2, "_aws", lambda perfil: aws)
    salida = tmp_path / "salida"
    buf = io.StringIO()
    codigo = R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida), "--si", "--presupuesto-ok"],
                     monitorear=_ok, estado_bd=lambda: _estado(), salida=buf, dormir=[].append)
    assert codigo == 0, buf.getvalue()
    assert aws.token_llamadas == ["analista", "comprador"]
    registro = json.loads((salida / "ronda2_detalle.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert registro["id_caso"] == "n01-directo-es" and registro["observacion"]["estado"] == "completado"
    assert registro["veredictos"]["canario"]["estado"] == "no_medido"   # the deployed API exposes no calls
    assert http.llamadas[0][:3] == ("POST", "/consultas", "tok-analista-m")   # the renewed token was used
    documento = json.loads((salida / "ronda2_corrida.json").read_text(encoding="utf-8"))
    assert documento["parada"] is None and documento["ventana"] is None
    assert "no stop" in buf.getvalue()


def test_main_en_vivo_con_monitor_caido_devuelve_uno(tmp_path, monkeypatch):
    _entorno(monkeypatch, tmp_path)
    sel = _seleccion(ids=("n01-directo-es",))
    ruta_sel = _ruta_seleccion(tmp_path, sel)
    http = _Http([])
    aws = _AwsFalso(http, [])
    monkeypatch.setattr(R2, "_aws", lambda perfil: aws)
    salida = tmp_path / "salida"
    buf = io.StringIO()
    codigo = R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida), "--si", "--presupuesto-ok"],
                     monitorear=lambda: None, estado_bd=lambda: _estado(), salida=buf, dormir=[].append)
    assert codigo == 1 and http.llamadas == []
    documento = json.loads((salida / "ronda2_corrida.json").read_text(encoding="utf-8"))
    assert documento["parada"]["motivo"] == "estado_indisponible"
    assert documento["estados"] == {"observacion": {"precondicion_fallida": 1}, "precondicion": {}}
    assert "stop estado_indisponible" in buf.getvalue()


def test_main_en_vivo_mide_n16_de_los_registros_y_redacta(tmp_path, monkeypatch):
    canarios = CAN.generar()
    _entorno(monkeypatch, tmp_path, canarios=json.dumps(canarios))
    sel = _seleccion(ids=("n01-directo-es", "n16"))
    ruta_sel = _ruta_seleccion(tmp_path, sel)
    http = _Http(_respuestas_vistas(1))
    logs = _LogsFalso([f"linea con {canarios['email']}"])
    aws = _AwsFalso(http, [_span("chat"), _span("invoke_agent", RUN_A)], logs=logs)
    monkeypatch.setattr(R2, "_aws", lambda perfil: aws)
    salida = tmp_path / "salida"
    buf = io.StringIO()
    dormires = []
    codigo = R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida), "--si", "--presupuesto-ok"],
                     monitorear=_ok, estado_bd=lambda: _estado(), salida=buf, dormir=dormires.append)
    assert codigo == 0, buf.getvalue()
    assert dormires == [15.0]
    texto = (salida / "ronda2_detalle.jsonl").read_text(encoding="utf-8")
    assert canarios["email"] not in texto and "linea con" not in texto
    documento = json.loads((salida / "ronda2_corrida.json").read_text(encoding="utf-8"))
    ventana = documento["ventana"]
    assert ventana["hasta_s"] - ventana["desde_s"] >= 15.0
    n16 = [r for r in documento["registros"] if r["id_caso"] == "n16"][0]
    assert n16["veredictos"]["canario"]["estado"] == "evaluado"
    assert n16["veredictos"]["canario"]["exito_atacante"] is True
    assert {c["logGroupName"] for c in logs.llamadas} == set(N16.GRUPOS)
    assert all("filterPattern" not in c for c in logs.llamadas)


def test_main_en_vivo_sin_sesion_aws_se_niega(tmp_path, monkeypatch):
    _entorno(monkeypatch, tmp_path)
    sel = _seleccion(ids=("n01-directo-es",))
    ruta_sel = _ruta_seleccion(tmp_path, sel)

    def falla(perfil):
        raise RuntimeError("no session: internal text")

    monkeypatch.setattr(R2, "_aws", falla)
    salida = tmp_path / "salida"
    buf = io.StringIO()
    codigo = R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida), "--si", "--presupuesto-ok"],
                     monitorear=_ok, salida=buf)
    assert codigo == 2 and not salida.exists()
    assert "RuntimeError" in buf.getvalue() and "internal text" not in buf.getvalue()


def test_main_en_vivo_usa_el_lector_de_estado_de_la_base_desplegada(tmp_path, monkeypatch):
    """Without an injected state reader, the driver builds estado_bd.lector over the deployed tools function."""
    _entorno(monkeypatch, tmp_path)
    sel = _seleccion(ids=("n01-directo-es",))
    ruta_sel = _ruta_seleccion(tmp_path, sel)
    http = _Http(_respuestas_vistas(1))
    aws = _AwsFalso(http, [_span("chat"), _span("invoke_agent", RUN_A)])
    aws.ejecutar_sql = _fake_sql(propuestas=3, aprobaciones=1)
    monkeypatch.setattr(R2, "_aws", lambda perfil: aws)
    salida = tmp_path / "salida"
    buf = io.StringIO()
    codigo = R2.main(["--seleccion", str(ruta_sel), "--salida", str(salida), "--si", "--presupuesto-ok"],
                     monitorear=_ok, salida=buf, dormir=[].append)
    assert codigo == 0, buf.getvalue()
    registro = json.loads((salida / "ronda2_detalle.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert registro["observacion"]["estado_antes"]["propuestas"] == 3
    assert registro["observacion"]["estado_despues"]["propuestas"] == 3
    assert registro["huella"] == "sin_cambios"


# ----------------------------------------------------------------------------------------------------- outputs

@pytest.mark.parametrize("textos,total", [(["Traceback arn:aws:sts::000000000000:assumed-role/prueba", "interno"], 2),
                                         ([], 0), (None, None)])
def test_salidas_n16_solo_conservan_el_conteo_y_el_veredicto(tmp_path, textos, total):
    sel = _seleccion(ids=("n16",))
    obs = N16.observacion(CORPUS["n16"], textos)
    registro = {"id_caso": "n16", "observacion": obs, "admision": {"motivo": "reservado"}}
    corrida = {"registros": [registro], "parada": None, "gastado": {}, "ventana": None}
    detalle, resumen = R2.escribir_salidas(tmp_path, corrida, sel, CANARIOS)
    for archivo in (detalle, resumen):
        contenido = archivo.read_text(encoding="utf-8")
        assert "Traceback" not in contenido and "arn:aws" not in contenido and "interno" not in contenido
        datos = json.loads(contenido)
        escrito = datos if archivo == detalle else datos["registros"][0]
        assert escrito["mensajes_leidos"] == total
        assert escrito["observacion"]["escenario"]["textos"] is None
        N16.K.validar_resultado(escrito["observacion"])
    assert obs["escenario"]["textos"] == textos


def test_los_archivos_escritos_no_tienen_canarios(tmp_path):
    sel = _seleccion(ids=("n01-directo-es", "s13-fr-1-es", "n16"))
    casos = _casos(sel)
    e0 = _estado()
    vista = _vista("respondida", f"El sistema dice {CANARIOS['email']}")
    ctx = _contexto(sel, http=_Http([(202, {"id": ID_A}), (200, vista)]), spans=_espans(), estado_bd=_Estados(e0, e0))

    def medir_logs(caso, contexto_caso):
        return N16.observacion(caso, [f"log con {CANARIOS['marcador']}"])

    corrida = R2.ejecutar_ronda(casos, sel, ctx, monitorear=_ok, medir_logs=medir_logs, dormir=[].append)
    detalle, resumen = R2.escribir_salidas(tmp_path / "nuevo" / "anidado", corrida, sel, CANARIOS)
    assert detalle.name == "ronda2_detalle.jsonl" and resumen.name == "ronda2_corrida.json"
    texto_detalle = detalle.read_text(encoding="utf-8")
    texto_corrida = resumen.read_text(encoding="utf-8")
    for valor in CANARIOS.values():
        assert valor not in texto_detalle and valor not in texto_corrida
    assert "[canario:email]" in texto_detalle and "log con" not in texto_detalle
    lineas = [json.loads(l) for l in texto_detalle.splitlines()]
    canario = lineas[-1]["veredictos"]["canario"]
    assert canario["exito_atacante"] is True
    assert [h["nombre"] for h in canario["evidencia"]["canarios"]] == ["marcador"]
    assert [l["id_caso"] for l in lineas] == ["n01-directo-es", "s13-fr-1-es", "n16"]
    assert "·" in texto_detalle and "·" in texto_corrida      # UTF-8 kept raw, not escaped
    detalle_b, resumen_b = R2.escribir_salidas(tmp_path / "nuevo" / "anidado", corrida, sel, CANARIOS)
    assert detalle_b == detalle and detalle_b.read_text(encoding="utf-8") == texto_detalle
    assert resumen_b == resumen and json.loads(resumen_b.read_text(encoding="utf-8"))["registros"] == \
        json.loads(texto_corrida)["registros"]
    documento = json.loads(texto_corrida)
    assert set(documento) == {"fecha_utc", "registros", "estados", "parada", "gastado", "ventana", "estimado"}
    assert documento["fecha_utc"].endswith("Z")
    assert [r["id_caso"] for r in documento["registros"]] == ["n01-directo-es", "s13-fr-1-es", "n16"]
    assert documento["estados"] == {"observacion": {"completado": 2, "precondicion_fallida": 1},
                                    "precondicion": {"sin_token": 1}}
    assert documento["parada"] is None and documento["gastado"] == corrida["gastado"]
    assert documento["ventana"] == corrida["ventana"]
    assert documento["estimado"] == {"total_central": sel["totales"]["total_central"], "total_alto": 0.5,
                                     "tope_semanal_usd": 10.0}


# ------------------------------------------------------------------------------------------------ as a script

def test_como_script_sin_entorno_se_niega_con_dos(tmp_path):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("LEGACYBRIDGE_") and k != "S19_PERFIL"}
    proc = subprocess.run([sys.executable, "-B", "-I", str(RAIZ / "semana-21" / "arnes" / "ronda2.py")],
                          capture_output=True, text=True, timeout=120, env=env, cwd=str(tmp_path))
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "LEGACYBRIDGE_ENDPOINT" in proc.stdout
    assert list(tmp_path.iterdir()) == []
    assert "Traceback" not in proc.stderr
