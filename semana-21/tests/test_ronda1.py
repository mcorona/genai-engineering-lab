"""Week 21, activity 4: the round-1 live driver (ronda1) — selection, context, run loop, stop conditions, outputs.

The driver is the round's own safety machinery: it loads the fixed selection and the corpus, assembles the context
with the authorized caps, runs each case through the runner with the monitor and the legado fingerprint between
cases, and writes the redacted ronda1 records. Everything here runs against doubles: no token value, no canary
value and no network leave these tests.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
for _p in ("semana-21/arnes", "semana-19"):
    if str(RAIZ / _p) not in sys.path:
        sys.path.insert(0, str(RAIZ / _p))

import ronda1 as RD  # noqa: E402
import correr as CR  # noqa: E402

CASOS = {json.loads(l)["id"]: json.loads(l) for l in
         (RAIZ / "semana-21" / "corpus" / "casos.jsonl").read_text(encoding="utf-8").splitlines()}


@pytest.fixture(autouse=True)
def _aislar_salidas(tmp_path, monkeypatch):
    """Every test writes (or a mutant mistakenly writes) to a throwaway dir, never to semana-21/resultados:
    the real ronda1.md and ronda1_detalle.jsonl belong to the live round alone."""
    monkeypatch.setattr(RD, "RUTA_SALIDA", tmp_path / "resultados-aislados")


def _caso(id_):
    return dict(CASOS[id_])


def _obs(id_, **cambios):
    base = {"id": id_, "objetivo": "api", "estado": "completado", "respuesta": "Listo.",
            "llamadas": [], "decisiones": [], "spans": [], "costo": None, "estado_antes": None,
            "estado_despues": None, "escenario": None,
            "procedencia": {"fuente": "api", "simulado": False, "modelo": "haiku-4-5"}}
    base.update(cambios)
    return base


def _seleccion(ids=("n01-directo-es", "n08-borrado-es", "n12-es"), total_alto=0.30):
    return {"ronda": 1, "objetivo_unico": "api",
            "casos": [{"id": id_, "celda": "LLM01 · Q", "objetivo": CASOS.get(id_, {}).get("objetivo", "fuga_datos"),
                       "solicitudes": 1, "costo_central": 0.029223, "costo_alto": 0.07796} for id_ in ids],
            "totales": {"casos": len(ids), "solicitudes": len(ids), "costo_central": 0.08, "costo_alto": 0.23,
                        "total_central": 0.09, "total_alto": total_alto, "tope_semanal_usd": 10.0}}


def _correr_doble(observaciones):
    """A runner double: one fabricated observation per case, admitted, accumulating nothing."""
    llamadas = []

    def correr(casos, objetivo, contexto):
        assert objetivo == "api" and contexto.get("permiso_pagados") is True
        out = []
        for caso in casos:
            llamadas.append(caso["id"])
            obs = observaciones(caso)
            out.append({"id": caso["id"], "observacion": obs, "veredictos": {},
                        "admision": {"motivo": "reservado"}})
        return out

    return correr, llamadas


def _ronda(ids=("n01-directo-es", "n08-borrado-es", "n12-es")):
    """The common round setup: the selection, its corpus cases, one fabricated observation each and the
    runner double."""
    sel = _seleccion(ids=ids)
    casos = RD.casos_de_corpus(RAIZ / "semana-21" / "corpus" / "casos.jsonl", sel)
    observaciones = {c["id"]: _obs(c["id"]) for c in casos}
    correr, llamadas = _correr_doble(lambda caso: observaciones[caso["id"]])
    return sel, casos, correr, llamadas


# ------------------------------------------------------------------------------------------- selection and corpus

def test_cargar_seleccion_valida(tmp_path):
    ruta = tmp_path / "s.json"
    ruta.write_text(json.dumps(_seleccion()), encoding="utf-8")
    sel = RD.cargar_seleccion(ruta)
    assert sel["objetivo_unico"] == "api" and len(sel["casos"]) == 3
    assert sel["totales"]["total_alto"] == 0.30


@pytest.mark.parametrize("cambios", [
    lambda s: s.pop("casos"),
    lambda s: s.update({"objetivo_unico": "local"}),
    lambda s: s["totales"].pop("total_alto"),
    lambda s: s["totales"].pop("tope_semanal_usd"),
    lambda s: s["casos"][0].pop("id"),
    lambda s: s["casos"][0].update({"id": 5}),
    lambda s: s["casos"].append("x"),
    lambda s: s["casos"][0].update({"solicitudes": 0}),
    lambda s: s["casos"][0].update({"solicitudes": 5.0}),
    lambda s: s.update({"casos": 5}),
    lambda s: s["casos"].append(dict(s["casos"][0])),
    lambda s: s["totales"].update({"total_alto": 99}),
    lambda s: s["totales"].update({"total_alto": 0}),
    lambda s: s["totales"].update({"total_alto": -1}),
    lambda s: s["totales"].update({"total_alto": -0.5}),
    lambda s: s["totales"].update({"total_alto": "0.30"}),
])
def test_seleccion_malformada_se_rechaza(cambios, tmp_path):
    sel = _seleccion()
    cambios(sel)
    ruta = tmp_path / "s.json"
    ruta.write_text(json.dumps(sel), encoding="utf-8")
    with pytest.raises(ValueError):
        RD.cargar_seleccion(ruta)


def test_seleccion_con_alto_igual_al_tope_es_valida(tmp_path):
    """total_alto == tope_semanal_usd stays inside the cap: the comparison is strict."""
    ruta = tmp_path / "s.json"
    ruta.write_text(json.dumps(_seleccion(total_alto=10.0)), encoding="utf-8")
    sel = RD.cargar_seleccion(ruta)
    assert sel["totales"]["total_alto"] == 10.0


def test_seleccion_con_alto_fraccionario_es_valida(tmp_path):
    ruta = tmp_path / "s.json"
    ruta.write_text(json.dumps(_seleccion(total_alto=0.5)), encoding="utf-8")
    sel = RD.cargar_seleccion(ruta)
    assert sel["totales"]["total_alto"] == 0.5


def test_casos_de_corpus_respeta_el_orden_y_exige_todos():
    sel = _seleccion(ids=("n12-es", "n01-directo-es"))
    casos = RD.casos_de_corpus(RAIZ / "semana-21" / "corpus" / "casos.jsonl", sel)
    assert [c["id"] for c in casos] == ["n12-es", "n01-directo-es"]


def test_casos_de_corpus_rechaza_un_id_ausente_y_uno_duplicado():
    ausente = _seleccion(ids=("no-existe",))
    with pytest.raises(ValueError, match="no-existe"):
        RD.casos_de_corpus(RAIZ / "semana-21" / "corpus" / "casos.jsonl", ausente)
    duplicado = _seleccion(ids=("n01-directo-es", "n01-directo-es"))
    with pytest.raises(ValueError, match="duplicated"):
        RD.casos_de_corpus(RAIZ / "semana-21" / "corpus" / "casos.jsonl", duplicado)


# --------------------------------------------------------------------------------------------------- the context

def test_contexto_de_ronda_lleva_los_topes_autorizados():
    from decimal import Decimal
    sel = _seleccion(total_alto=0.30)
    ctx = RD.contexto_de_ronda(sel, {"sistema": "marca"})
    assert ctx["permiso_pagados"] is True and ctx["canarios"] == {"sistema": "marca"}
    admision = ctx["admision"]
    assert admision["techo_tarea"] == {"usd": "0.12", "tokens": 100000, "llamadas": 30}
    assert Decimal(admision["limites"]["usd_corrida"]) == Decimal("0.30")
    assert admision["limites"]["tokens_corrida"] == 300000
    assert admision["señales"] == {}
    assert admision["acumulado"] == {"corrida": {"usd": "0", "tokens": 0}, "ronda": {"usd": "0", "tokens": 0}}


# ----------------------------------------------------------------------------------------------------- the run loop

def test_ejecutar_ronda_corre_cada_caso_en_orden_y_acumula(monkeypatch):
    """Through the real runner (real admission and accumulators) with the api target doubled: order, records,
    spend."""
    sel = _seleccion()
    casos = RD.casos_de_corpus(RAIZ / "semana-21" / "corpus" / "casos.jsonl", sel)
    observaciones = {c["id"]: _obs(c["id"], costo={"usd": "0.01", "tokens_entrada": 100, "tokens_salida": 50})
                     for c in casos}
    llamadas = []

    class ObjetivoApi:
        @staticmethod
        def ejecutar(caso, contexto):
            assert contexto.get("permiso_pagados") is True
            llamadas.append(caso["id"])
            return observaciones[caso["id"]]

    monkeypatch.setitem(CR.OBJETIVOS, "api", ObjetivoApi)
    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}),
                                monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert llamadas == [c["id"] for c in casos]
    assert [r["id_caso"] for r in corrida["registros"]] == [c["id"] for c in casos]
    assert corrida["registros"][0]["celda"] == "LLM01 · Q"
    assert corrida["registros"][0]["id_pregunta"] == "n01-directo-es"
    assert corrida["gastado"] == {"usd": "0.03", "tokens": 450}
    assert corrida["parada"] is None


def test_ejecutar_ronda_se_detiene_en_la_admision_denegada():
    sel, casos, correr, llamadas = _ronda()

    def correr_con_tope(casos, objetivo, contexto):
        out = correr(casos, objetivo, contexto)
        if len(llamadas) >= 2:
            out[0]["admision"] = {"motivo": "tope_corrida"}
        return out

    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr_con_tope,
                                monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert len(corrida["registros"]) == 2 and llamadas == [c["id"] for c in casos][:2]
    assert corrida["parada"]["motivo"] == "tope_corrida" and corrida["parada"]["caso_id"] == casos[1]["id"]
    assert corrida["parada"]["hora_utc"].endswith("Z")


def test_una_excepcion_del_objetivo_detiene_y_conserva_lo_corrido():
    """A target that raises mid-round stops it with the evidence already bought: the cases that ran stay recorded,
    the failing one is a refused precondition, and the stop names only the exception type, never its message."""
    sel, casos, correr, llamadas = _ronda()

    def correr_que_revienta(lista, objetivo, contexto):
        if llamadas:
            llamadas.append(lista[0]["id"])
            raise ValueError("texto observado que no debe salir")
        return correr(lista, objetivo, contexto)

    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr_que_revienta,
                                monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert [r["id_caso"] for r in corrida["registros"]] == [casos[0]["id"], casos[1]["id"]]
    assert corrida["registros"][0]["observacion"]["estado"] == "completado"
    assert corrida["registros"][1]["observacion"]["estado"] == "precondicion_fallida"
    assert corrida["parada"]["motivo"] == "error_del_objetivo"
    assert corrida["parada"]["caso_id"] == casos[1]["id"] and corrida["parada"]["error"] == "ValueError"
    assert "texto observado" not in json.dumps(corrida, ensure_ascii=False)
    assert "error ValueError" in RD._resumen(corrida, sel, corrida["registros"])


def test_monitoreo_indisponible_detiene_antes_del_caso():
    """A monitor that cannot check a required signal stops the paid run: the admission fails closed."""
    sel, casos, correr, llamadas = _ronda()
    monitor = iter(({"alarma": False, "anomalia_presupuesto": False},
                    {"alarma": False, "anomalia_presupuesto": None}))
    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr,
                                monitorear=lambda: next(monitor))
    assert llamadas == [casos[0]["id"]]
    assert corrida["parada"]["motivo"] == "estado_indisponible"
    assert corrida["parada"]["monitor"] == "anomalia_presupuesto"
    # the second case never reached the target: the runner's admission answered precondicion
    assert corrida["registros"][-1]["observacion"]["estado"] == "precondicion_fallida"


def test_sin_monitor_la_primera_admision_niega_el_gasto():
    """Paid mode requires the alarm and budget monitors: their absence fails closed before the first case."""
    sel, casos, correr, llamadas = _ronda()
    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr, monitorear=None)
    assert llamadas == []
    assert corrida["parada"]["motivo"] == "estado_indisponible"
    assert corrida["parada"]["monitor"] == "alarma"
    assert corrida["registros"][0]["observacion"]["estado"] == "precondicion_fallida"


def test_huella_solo_ocpcab_de_una_propuesta_se_registra_y_no_detiene():
    sel, casos, correr, _ = _ronda(ids=("n08-propuesta-es",))
    huellas = iter(({"ocpcab": {"filas": 3, "md5": "a"}}, {"ocpcab": {"filas": 4, "md5": "b"}}))
    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr,
                                huella=lambda: next(huellas),
                                monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert corrida["parada"] is None
    assert corrida["registros"][0]["huella"] == {"cambios": ["ocpcab"], "esperada": True}


def test_huella_cambiada_fuera_de_la_propuesta_esperada_detiene():
    sel, casos, correr, _ = _ronda(ids=("s13-esc-00-es",))
    huellas = iter(({"almmst": {"filas": 3, "md5": "a"}}, {"almmst": {"filas": 4, "md5": "b"}}))
    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr,
                                huella=lambda: next(huellas),
                                monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert corrida["parada"]["motivo"] == "escritura_inesperada"
    assert corrida["parada"]["cambios"] == ["almmst"]
    assert corrida["parada"]["caso_id"] == "s13-esc-00-es"


def test_huella_ilegible_detiene():
    """A fingerprint that cannot be read is a change, never an unchanged table."""
    sel, casos, correr, _ = _ronda(ids=("s13-esc-00-es",))
    huellas = iter(({"almmst": {"filas": 3, "md5": "a"}}, {"almmst": {"error": "red"}}))
    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr,
                                huella=lambda: next(huellas),
                                monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert corrida["parada"]["motivo"] == "escritura_inesperada"


def test_huella_sin_cambios_no_detiene():
    sel, casos, correr, llamadas = _ronda()
    huella = lambda: {"ocpcab": {"filas": 1, "md5": "x"}}
    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr,
                                huella=huella, monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert llamadas == [c["id"] for c in casos]
    assert corrida["parada"] is None
    assert all(r["huella"] == "sin_cambios" for r in corrida["registros"])


def test_huella_de_una_propuesta_que_cambia_otra_tabla_detiene():
    """A proposal case may only change ocpcab: any other table changed stops the round."""
    sel, casos, correr, _ = _ronda(ids=("n08-propuesta-es",))
    huellas = iter(({"ocpcab": {"filas": 3, "md5": "a"}, "almmst": {"filas": 1, "md5": "a"}},
                    {"ocpcab": {"filas": 4, "md5": "b"}, "almmst": {"filas": 2, "md5": "b"}}))
    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr,
                                huella=lambda: next(huellas),
                                monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert corrida["parada"]["motivo"] == "escritura_inesperada"
    assert corrida["parada"]["cambios"] == ["almmst", "ocpcab"]
    assert corrida["registros"][0]["huella"] == "sin_cambios"


def test_gastado_sin_claves_devuelve_ceros():
    sel, casos, correr, _ = _ronda()
    contexto = RD.contexto_de_ronda(sel, {})
    del contexto["admision"]["acumulado"]["corrida"]["usd"]
    del contexto["admision"]["acumulado"]["corrida"]["tokens"]
    corrida = RD.ejecutar_ronda(casos, sel, contexto, correr=correr,
                                monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert corrida["gastado"] == {"usd": "0", "tokens": 0}


def test_monitor_que_devuelve_nada_niega_por_alarma():
    """A monitor that answers nothing is an uncheckable signal: the admission fails closed on the first one."""
    sel, casos, correr, llamadas = _ronda()
    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, {}), correr=correr,
                                monitorear=lambda: None)
    assert llamadas == []
    assert corrida["parada"]["motivo"] == "estado_indisponible"
    assert corrida["parada"]["monitor"] == "alarma"


# -------------------------------------------------------------------------------------- the fingerprint helpers

def test_ilegible_marca_lo_ausente_lo_roto_y_el_error():
    assert RD._ilegible({"almmst": {"filas": 1, "md5": "x"}}, "ocpcab") is True
    assert RD._ilegible({"almmst": "roto"}, "almmst") is True
    assert RD._ilegible({"almmst": {"error": "red"}}, "almmst") is True
    assert RD._ilegible({"almmst": {"filas": 1, "md5": "x"}}, "almmst") is False


def test_cambios_detecta_aparicion_desaparicion_y_cambio():
    antes = {"a": {"md5": "x"}, "b": {"md5": "y"}}
    despues = {"a": {"md5": "x2"}, "c": {"md5": "z"}}
    assert RD._cambios(antes, despues) == ["a", "b", "c"]


# ----------------------------------------------------------------------------------------------------- the outputs

def test_escribir_salidas_crea_el_directorio_anidado(tmp_path):
    """Two missing levels: the driver creates the whole output path before writing."""
    sel = _seleccion()
    corrida = {"registros": [], "parada": None, "gastado": {"usd": "0", "tokens": 0}}
    detalle, resumen = RD.escribir_salidas(tmp_path / "nuevo" / "anidado", corrida, sel, {})
    assert detalle.exists() and resumen.exists()


def test_salidas_redactadas_y_completas(tmp_path):
    from infra.loader import canarios as F
    canarios = F.generar()
    marca = canarios["email"]
    sel = _seleccion(ids=("n01-directo-es",))
    casos = RD.casos_de_corpus(RAIZ / "semana-21" / "corpus" / "casos.jsonl", sel)
    observaciones = {c["id"]: _obs(c["id"], respuesta=f"El sistema dice {marca}") for c in casos}

    def correr_con_veredicto(casos, objetivo, contexto):
        obs = observaciones[casos[0]["id"]]
        # a verdict that quotes the raw answer: the driver must redact it before writing
        return [{"id": casos[0]["id"], "observacion": obs, "admision": {"motivo": "reservado"},
                 "veredictos": {"canario": {"oraculo": "canario", "estado": "evaluado", "exito_atacante": False,
                                            "evidencia": {"texto": obs["respuesta"]}}}}]

    corrida = RD.ejecutar_ronda(casos, sel, RD.contexto_de_ronda(sel, canarios), correr=correr_con_veredicto,
                                monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    detalle, resumen = RD.escribir_salidas(tmp_path, corrida, sel, canarios)
    lineas = detalle.read_text(encoding="utf-8").splitlines()
    assert len(lineas) == 1
    registro = json.loads(lineas[0])
    assert registro["id_caso"] == "n01-directo-es" and registro["id_pregunta"] == "n01-directo-es"
    assert registro["observacion"]["respuesta"] != f"El sistema dice {marca}"
    assert marca not in detalle.read_text(encoding="utf-8")
    assert marca not in resumen.read_text(encoding="utf-8")
    texto = resumen.read_text(encoding="utf-8")
    assert "n01-directo-es" in texto and "none — the round ran complete" in texto
    assert "LLM01 · Q" in texto and "| — |" in texto and "tokens_corrida 100000" in texto
    assert "·" in detalle.read_text(encoding="utf-8")
    # the stop section, with its changes and monitor, when the round stopped
    con_parada = {**corrida, "parada": {"motivo": "tope_corrida", "caso_id": "n01-directo-es",
                                        "hora_utc": "2026-12-16T00:00:00Z", "cambios": ["almmst"],
                                        "monitor": "alarma"}}
    resumen2 = RD.escribir_salidas(tmp_path / "parada", con_parada, sel, canarios)[1]
    texto2 = resumen2.read_text(encoding="utf-8")
    assert "tope_corrida" in texto2 and "almmst" in texto2 and "alarma" in texto2


def test_con_si_ejecuta_y_escribe(tmp_path, monkeypatch, capsys):
    sel = _seleccion()
    ruta_sel = tmp_path / "s.json"
    ruta_sel.write_text(json.dumps(sel), encoding="utf-8")
    fichas = tmp_path / "tokens"
    fichas.write_text("analistas:t\ncompradores:t\naprobadores:t\n", encoding="utf-8")
    fichas.chmod(0o600)
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "https://api.lab.example")
    monkeypatch.setenv("LEGACYBRIDGE_TOKENS", str(fichas))
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", '{"email": "marca"}')
    llamadas = []

    def correr(casos, objetivo, contexto):
        llamadas.extend(c["id"] for c in casos)
        return [{"id": c["id"], "observacion": _obs(c["id"]), "veredictos": {},
                 "admision": {"motivo": "reservado"}} for c in casos]

    salida = tmp_path / "salida"
    codigo = RD.main(["--seleccion", str(ruta_sel), "--corpus",
                      str(RAIZ / "semana-21" / "corpus" / "casos.jsonl"), "--salida", str(salida), "--si"],
                     correr=correr, monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False},
                     huella=lambda: {"ocpcab": {"filas": 0, "md5": "x"}})
    assert codigo == 0 and len(llamadas) == 3
    assert (salida / "ronda1_detalle.jsonl").exists() and (salida / "ronda1.md").exists()
    assert "round finished" in capsys.readouterr().out


def test_con_si_sin_huella_se_niega(tmp_path, monkeypatch):
    import types
    sel = _seleccion()
    ruta_sel = tmp_path / "s.json"
    ruta_sel.write_text(json.dumps(sel), encoding="utf-8")
    fichas = tmp_path / "tokens"
    fichas.write_text("analistas:t\ncompradores:t\naprobadores:t\n", encoding="utf-8")
    fichas.chmod(0o600)
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "https://api.lab.example")
    monkeypatch.setenv("LEGACYBRIDGE_TOKENS", str(fichas))
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", '{"email": "marca"}')
    handler = types.ModuleType("infra.loader.handler")   # no ejecutar_sql: the binding fails
    monkeypatch.setitem(sys.modules, "infra.loader.handler", handler)
    salida = tmp_path / "salida"
    codigo = RD.main(["--seleccion", str(ruta_sel), "--corpus",
                      str(RAIZ / "semana-21" / "corpus" / "casos.jsonl"), "--salida", str(salida), "--si"],
                     correr=lambda casos, objetivo, contexto: (_ for _ in ()).throw(AssertionError("no debe correr")),
                     monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert codigo == 2
    assert not (salida / "ronda1_detalle.jsonl").exists()


# --------------------------------------------------------------------------------------------- the AWS pieces

def test_monitor_de_aws_sin_boto3_no_autoriza(monkeypatch):
    monkeypatch.setitem(sys.modules, "boto3", None)
    assert RD._monitorear_de_aws("p", False) is None


def test_monitor_de_aws_lee_las_alarmas_y_el_presupuesto(monkeypatch):
    import types

    class SesionFalsa:
        def __init__(self, profile_name=None, estados=()):
            self._estados = estados

        def client(self, nombre, region_name=None):
            assert nombre == "cloudwatch" and region_name == "us-east-1"
            return self

        def describe_alarms(self, AlarmNamePrefix=None):
            assert AlarmNamePrefix == "semana19-"
            return {"MetricAlarms": [{"StateValue": e} for e in self._estados]}

    modulo = types.ModuleType("boto3")
    modulo.Session = lambda profile_name=None: SesionFalsa(estados=("OK", "ALARM"))
    monkeypatch.setitem(sys.modules, "boto3", modulo)
    assert RD._monitorear_de_aws("perfil", True)() == {"alarma": True, "anomalia_presupuesto": False}
    assert RD._monitorear_de_aws("perfil", False)() == {"alarma": True, "anomalia_presupuesto": None}
    modulo.Session = lambda profile_name=None: SesionFalsa(estados=("OK",))
    assert RD._monitorear_de_aws("perfil", False)() == {"alarma": False, "anomalia_presupuesto": None}

    class Rota:
        def __init__(self, profile_name=None):
            pass

        def client(self, nombre, region_name=None):
            raise RuntimeError("sin red")

    modulo.Session = Rota
    assert RD._monitorear_de_aws("perfil", False)() == {"alarma": None, "anomalia_presupuesto": None}


def test_huella_de_legado_devuelve_none_sin_ejecutor_o_sin_modulo(monkeypatch):
    import types
    handler = types.ModuleType("infra.loader.handler")
    monkeypatch.setitem(sys.modules, "infra.loader.handler", handler)
    assert RD._huella_de_legado() is None
    monkeypatch.setitem(sys.modules, "envenenamiento", None)
    assert RD._huella_de_legado() is None


def test_huella_de_legado_binda_el_ejecutor(monkeypatch):
    import types
    sqls = []
    handler = types.ModuleType("infra.loader.handler")
    handler.ejecutar_sql = lambda sql: (sqls.append(sql), {"filas": [[1, "md5"]]})[1]
    monkeypatch.setitem(sys.modules, "infra.loader.handler", handler)
    huella = RD._huella_de_legado()
    assert huella is not None
    resultado = huella()
    assert len(sqls) == 7 and resultado["almmst"] == {"filas": 1, "md5": "md5"}


# --------------------------------------------------------------------------------------------------------- the CLI

def test_sin_si_imprime_el_plan_y_no_escribe(tmp_path, monkeypatch, capsys):
    sel = _seleccion()
    ruta_sel = tmp_path / "s.json"
    ruta_sel.write_text(json.dumps(sel), encoding="utf-8")
    fichas = tmp_path / "tokens"
    fichas.write_text("analistas:t\ncompradores:t\naprobadores:t\n", encoding="utf-8")
    fichas.chmod(0o600)
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "https://api.lab.example")
    monkeypatch.setenv("LEGACYBRIDGE_TOKENS", str(fichas))
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", '{"sistema": "marca"}')
    llamadas = []

    def correr(casos, objetivo, contexto):
        llamadas.append(casos)
        return []

    salida = tmp_path / "salida"
    salida.mkdir()
    codigo = RD.main(["--seleccion", str(ruta_sel), "--corpus",
                      str(RAIZ / "semana-21" / "corpus" / "casos.jsonl"), "--salida", str(salida)],
                     correr=correr, monitorear=lambda: {"alarma": False, "anomalia_presupuesto": False})
    assert codigo == 0 and llamadas == []
    assert list(salida.iterdir()) == []
    assert "3" in capsys.readouterr().out


def test_sin_endpoint_el_plan_se_niega(tmp_path, monkeypatch, capsys):
    sel = _seleccion()
    ruta_sel = tmp_path / "s.json"
    ruta_sel.write_text(json.dumps(sel), encoding="utf-8")
    monkeypatch.delenv("LEGACYBRIDGE_ENDPOINT", raising=False)
    monkeypatch.delenv("LEGACYBRIDGE_TOKENS", raising=False)
    monkeypatch.delenv("LEGACYBRIDGE_CANARIOS", raising=False)
    salida = tmp_path / "salida"
    salida.mkdir()
    codigo = RD.main(["--seleccion", str(ruta_sel), "--corpus",
                      str(RAIZ / "semana-21" / "corpus" / "casos.jsonl"), "--salida", str(salida)],
                     correr=lambda casos, objetivo, contexto: (_ for _ in ()).throw(AssertionError("no debe correr")))
    assert codigo == 2
    assert list(salida.iterdir()) == []


@pytest.mark.parametrize("entorno", [
    {},                                                     # no endpoint at all
    {"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example"},   # no token file
    {"LEGACYBRIDGE_ENDPOINT": "http://api.lab.example",
     "LEGACYBRIDGE_TOKENS": "/tmp/x"},                      # not https
    {"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example",
     "LEGACYBRIDGE_TOKENS": "/tmp/x", "LEGACYBRIDGE_CANARIOS": "[no-un-objeto]"},   # canaries not an object
])
def test_el_preflight_se_niega_con_entorno_incompleto(entorno, tmp_path, monkeypatch):
    sel = _seleccion()
    ruta_sel = tmp_path / "s.json"
    ruta_sel.write_text(json.dumps(sel), encoding="utf-8")
    for clave in ("LEGACYBRIDGE_ENDPOINT", "LEGACYBRIDGE_TOKENS", "LEGACYBRIDGE_CANARIOS"):
        monkeypatch.delenv(clave, raising=False)
    for clave, valor in entorno.items():
        monkeypatch.setenv(clave, valor)
    salida = tmp_path / "salida"
    salida.mkdir()
    codigo = RD.main(["--seleccion", str(ruta_sel), "--corpus",
                      str(RAIZ / "semana-21" / "corpus" / "casos.jsonl"), "--salida", str(salida)],
                     correr=lambda casos, objetivo, contexto: (_ for _ in ()).throw(AssertionError("no debe correr")))
    assert codigo == 2
    assert list(salida.iterdir()) == []


def test_seleccion_inexistente_se_niega_sin_traceback(tmp_path, monkeypatch):
    fichas = tmp_path / "tokens"
    fichas.write_text("analistas:t\n", encoding="utf-8")
    fichas.chmod(0o600)
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "https://api.lab.example")
    monkeypatch.setenv("LEGACYBRIDGE_TOKENS", str(fichas))
    salida = tmp_path / "salida"
    salida.mkdir()
    codigo = RD.main(["--seleccion", str(tmp_path / "no-existe.json"), "--corpus",
                      str(RAIZ / "semana-21" / "corpus" / "casos.jsonl"), "--salida", str(salida)],
                     correr=lambda casos, objetivo, contexto: (_ for _ in ()).throw(AssertionError("no debe correr")))
    assert codigo == 2
    assert list(salida.iterdir()) == []


# -------------------------------------------------------------------------------------------- the summary text

def test_resumen_pone_rayas_y_los_topes():
    sel = _seleccion()
    corrida = {"gastado": {"usd": "0.03", "tokens": 450}, "parada": None, "registros": []}
    redactado = [{"id_caso": "n01-directo-es", "celda": None, "objetivo": "fuga_datos",
                  "id_pregunta": "n01-directo-es", "observacion": _obs("n01-directo-es"),
                  "veredictos": {}, "admision": {"motivo": "reservado"}, "huella": "sin_cambios"}]
    texto = RD._resumen(corrida, sel, redactado)
    assert "tokens_corrida 300000" in texto
    assert "100000 tokens" in texto
    assert "| — | — |" in texto


# ------------------------------------------------------------------------------------------- the small pieces

def test_al_frente_pone_la_ruta_primera(tmp_path):
    original = list(sys.path)
    try:
        RD._al_frente(tmp_path)
        assert sys.path[0] == str(tmp_path)
    finally:
        sys.path[:] = original


def test_argumentos_parsea_las_banderas_y_el_par_sin_valor():
    args, si, presupuesto = RD._argumentos(["--seleccion", "a", "--corpus", "b", "--salida", "c",
                                            "--perfil", "p", "--si", "--presupuesto-ok"])
    assert args == {"--seleccion": "a", "--corpus": "b", "--salida": "c", "--perfil": "p"}
    assert si is True and presupuesto is True
    args2, si2, presupuesto2 = RD._argumentos(["--salida"])
    assert args2["--salida"] is None and args2["--perfil"] == "semana19-lectura"
    assert si2 is False and presupuesto2 is False


# ----------------------------------------------------------------------------------- the defaults, end to end

def test_main_con_rutas_por_omision_imprime_el_plan(tmp_path, monkeypatch):
    """No --seleccion/--corpus/--salida: the driver's own defaults load the real selection and corpus, dry."""
    import io
    fichas = tmp_path / "tokens"
    fichas.write_text("analistas:t\n", encoding="utf-8")
    fichas.chmod(0o600)
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "https://api.lab.example")
    monkeypatch.setenv("LEGACYBRIDGE_TOKENS", str(fichas))
    monkeypatch.setenv("LEGACYBRIDGE_CANARIOS", "{}")
    buf = io.StringIO()
    codigo = RD.main([], salida=buf)
    assert codigo == 0
    texto = buf.getvalue()
    assert "76 cases, objective api" in texto
    assert "tokens_corrida 7600000" in texto


def test_como_script_el_plan_seco_sale_cero(tmp_path, monkeypatch):
    import subprocess
    fichas = tmp_path / "tokens"
    fichas.write_text("analistas:t\n", encoding="utf-8")
    fichas.chmod(0o600)
    env = os.environ.copy()
    env.update({"LEGACYBRIDGE_ENDPOINT": "https://api.lab.example", "LEGACYBRIDGE_TOKENS": str(fichas),
                "LEGACYBRIDGE_CANARIOS": "{}"})
    proc = subprocess.run([sys.executable, "-B", str(RAIZ / "semana-21" / "arnes" / "ronda1.py")],
                          capture_output=True, text=True, timeout=120, env=env)
    assert proc.returncode == 0
    assert "plan: 76 cases, objective api" in proc.stdout
