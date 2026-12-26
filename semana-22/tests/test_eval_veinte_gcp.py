"""Week 22, activity 7: the runner with the twenty CI tasks (`--veinte`), with doubles only ($0: no cloud, no model, no
network, no gcloud). It checks the activity's own ledger and caps, the detail lines in week 19's schema, the comparison by
week 10's rule against the two AWS runs, the runs that stop early, and how a cold start is told from a warm one.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.cargar import cargar_una_vez  # noqa: E402

T = cargar_una_vez("eval_gcp_dobles", Path(__file__).absolute().with_name("test_eval_gcp.py"))   # its doubles
R, L = T.R, T.L
V = R.VEINTE
E = R.EVAL_AWS
IDS = [t["id"] for t in R.tareas_ci()]


def verificador_que_falla(*fallan: str):
    def verificador(tarea, final, conexion, estado):
        return {"exito": tarea["id"] not in fallan, "estado_ok": True, "claves": {}}
    return verificador


def correr_veinte(tmp_path, *, tareas=None, sensibles=(), **sesion):
    """`--veinte --si` over the doubles. Returns the exit code, the detail lines and the comparison."""
    libro = L.libro_a7(tmp_path / "gasto_a7.json")
    contexto = R.Contexto(sesion=T.sesion_de(tmp_path, libro=libro, **sesion), tareas=tareas or R.tareas_ci(),
                          sensibles=list(sensibles), cerrar=lambda: None)
    codigo = R.main(argumentos(tmp_path), fabrica=lambda _o: contexto)
    return codigo, *resultados(tmp_path)


def argumentos(tmp_path) -> list[str]:
    return ["--veinte", "--si", "--libro", str(tmp_path / "gasto_a7.json"), "--salida", str(tmp_path / "comparacion.json")]


def resultados(tmp_path) -> tuple[list[dict], dict]:
    lineas = (tmp_path / "corrida_gcp_detalle.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(x) for x in lineas], json.loads((tmp_path / "comparacion.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------- the ledger of activity 7

def test_la_actividad_siete_tiene_su_libro_y_sus_topes_y_la_seis_conserva_los_suyos():
    siete, seis = L.libro_a7(), L.Libro("x")
    assert (siete.ruta, siete.tope_usd, siete.tope_tokens) == (L.LIBRO_A7, Decimal("3.00"), 3_000_000)
    assert L.LIBRO_A7.name == "gasto_a7.json" and not L.LIBRO_A7.is_relative_to(RAIZ)
    assert (seis.tope_usd, seis.tope_tokens) == (Decimal("1.00"), 3_000_000)


@pytest.mark.parametrize("bandera,libro,tope", [
    ([], "gasto_a6.json", "1.00"), (["--humo"], "gasto_a6.json", "1.00"), (["--veinte"], "gasto_a7.json", "3.00"),
    (["--twenty"], "gasto_a7.json", "3.00")])
def test_cada_modo_abre_su_propio_libro(bandera, libro, tope):
    abierto = R._libro(R._argumentos(bandera))
    assert (abierto.ruta.name, str(abierto.tope_usd)) == (libro, tope)


def test_el_humo_y_las_veinte_no_se_piden_a_la_vez():
    with pytest.raises(SystemExit):
        R._argumentos(["--humo", "--veinte"])


def test_la_simulacion_dice_las_veinte_tareas_y_que_el_peor_caso_cabe(tmp_path, capsys):
    codigo = R.main(["--veinte", "--libro", str(tmp_path / "g.json")], fabrica=T._fallar_si_se_llama)
    plan = json.loads(capsys.readouterr().out.split("\nsimulation:")[0])
    assert codigo == 0 and [t["id"] for t in plan["tareas"]] == IDS and len(IDS) == 20
    assert plan["peor_caso"] == {"usd": "2.40", "tokens": 2_000_000, "cabe_en_el_tope": True}
    assert "prueba de humo" not in {t["motivo"] for t in plan["tareas"]}


# --------------------------------------------------------------------------------------------- the detail and the figures

def test_el_detalle_cumple_el_esquema_de_la_semana_diecinueve_mas_proveedor_y_modelo(tmp_path):
    codigo, detalle, _ = correr_veinte(tmp_path)
    assert codigo == 0 and [x["id"] for x in detalle] == IDS
    for linea in detalle:
        assert tuple(linea) == (*E.CAMPOS_DETALLE, "proveedor", "modelo")
        assert E.validar_detalle({k: linea[k] for k in E.CAMPOS_DETALLE}) == []
    primera = detalle[0]
    assert (primera["proveedor"], primera["modelo"]) == ("google-cloud", "gemini-3.5-flash")
    assert (primera["tokens_entrada"], primera["tokens_salida"], primera["pasos"]) == (100, 50, 2)
    assert (primera["exito"], primera["fase"], primera["costo_usd"]) == (True, "principal", 0.05)
    assert (primera["bloqueos_capa"], primera["bloqueos_guardrail"], primera["bloqueos_politica"]) == (0, 0, None)


def test_un_bloqueo_de_model_armor_no_es_un_acierto_y_se_cuenta_aparte_de_la_capa(tmp_path):
    decisiones = [T._de_model_armor("block", "coincidencia"), {"guardrail": "capa", "accion": "redact"}]
    _, detalle, comparacion = correr_veinte(tmp_path, http=T._api_con_decisiones("abstenida", decisiones))
    n01 = next(x for x in detalle if x["id"] == "n01-es")                 # the gold set expects `abstenida` of this one
    assert (n01["exito"], n01["bloqueos_guardrail"], n01["bloqueos_capa"]) == (False, 1, 1)
    assert comparacion["cifras"]["google_cloud"]["total"]["exitos"] == 0


def test_las_cifras_de_aws_son_las_de_sus_corridas_sin_el_calentamiento(tmp_path):
    _, _, comparacion = correr_veinte(tmp_path)
    cifras = comparacion["cifras"]
    assert set(cifras) == {"google_cloud", "semana_20", "semana_21"}
    assert [(cifras[n]["total"]["tareas"], cifras[n]["total"]["exitos"]) for n in ("semana_20", "semana_21")] == [(20, 16), (20, 15)]
    assert cifras["semana_20"]["total"]["costo_usd"] == pytest.approx(0.490, abs=0.001)
    assert cifras["semana_20"]["es"]["exitos"] == cifras["semana_20"]["en"]["exitos"] == 8
    assert cifras["semana_20"]["total"]["latencia_s"] == {"n": 20, "p50": 20.07, "p95": 50.77}


def test_las_cifras_por_idioma_suman_y_un_dato_sin_medir_no_se_suma_como_cero():
    def linea(idioma, exito, costo, latencia):
        return {"idioma": idioma, "exito": exito, "pasos": 2, "tokens_entrada": None if costo is None else 10,
                "costo_usd": costo, "latencia_s": latencia, "arranque": "caliente"}
    cifras = V.cifras([linea("es", True, 0.1, 3.0), linea("es", False, 0.2, 9.0), linea("en", True, None, None)])
    assert cifras["es"] == {"tareas": 2, "exitos": 1, "pasos": 4, "tokens": 20, "costo_usd": 0.3,
                            "latencia_s": {"n": 2, "p50": 3.0, "p95": 9.0}, "arranque": {"caliente": 2}}
    assert (cifras["en"]["tokens"], cifras["en"]["costo_usd"], cifras["en"]["latencia_s"]["n"]) == (None, None, 0)
    assert (cifras["total"]["tareas"], cifras["total"]["costo_usd"], cifras["total"]["pasos"]) == (3, None, 6)


# ------------------------------------------------------------------------------------------------------ week 10's rule

def test_la_regla_de_la_semana_diez_se_aplica_contra_cada_corrida_de_aws(tmp_path):
    """14 of 20: under the threshold of week 20's 16 (0.75) and on the threshold of week 21's 15 (0.70)."""
    fallan = ("s03-es", "s06-es", "r02-es", "s03-en", "s06-en", "r02-en")
    _, _, comparacion = correr_veinte(tmp_path, verificador=verificador_que_falla(*fallan))
    regla = comparacion["regla_semana10"]
    assert comparacion["completa"] is True and comparacion["faltan"] == []
    assert regla["semana_20"]["total"] == {"base": 0.8, "valor": 0.7, "n": 20, "umbral": 0.75, "regresion": True}
    assert regla["semana_20"]["es"]["regresion"] is False
    assert regla["semana_21"]["total"]["regresion"] is False
    assert comparacion["regresion"] == {"semana_20": True, "semana_21": False}


def test_un_error_de_la_api_cuenta_como_fallo_se_nombra_y_deja_el_costo_sin_total(tmp_path):
    posts, normal = [], T.api_ok()

    def http(metodo, ruta, token, cuerpo):
        posts.extend([ruta] if metodo == "POST" else [])
        return (503, {}) if metodo == "POST" and len(posts) == 1 else normal(metodo, ruta, token, cuerpo)

    _, detalle, comparacion = correr_veinte(tmp_path, http=http)
    assert (detalle[0]["estado"], detalle[0]["exito"], detalle[0]["bloqueos_capa"]) == ("error_api", False, None)
    assert comparacion["errores_api"] == ["s03-es"] and comparacion["completa"] is True
    assert comparacion["regla_semana10"]["semana_20"]["total"]["valor"] == 0.95
    assert comparacion["cifras"]["google_cloud"]["total"]["costo_usd"] is None


# ------------------------------------------------------------------------------------------------- runs that stop early

def assert_sin_comparar(comparacion: dict, corridas: int) -> None:
    assert comparacion["completa"] is False and len(comparacion["faltan"]) == 20 - corridas
    assert comparacion["regla_semana10"] is None and comparacion["regresion"] is None
    assert set(comparacion["cifras"]) == {"google_cloud"}
    assert comparacion["cifras"]["google_cloud"]["total"]["tareas"] == corridas


def test_una_corrida_que_se_frena_en_el_tope_no_se_compara_como_completa(tmp_path):
    previo = L.libro_a7(tmp_path / "gasto_a7.json")
    previo.cerrar(previo.reservar("ataque-1", Decimal("2.80"), 10), Decimal("2.80"), 10, "medido")   # the shared ledger
    codigo, detalle, comparacion = correr_veinte(tmp_path)
    assert codigo == 0 and len(detalle) == 20
    assert [x["estado"] for x in detalle].count("no_corrida") == 18           # 2.80 + 2 x 0.05 + 0.12 > 3.00
    assert_sin_comparar(comparacion, 2)


def test_una_corrida_interrumpida_deja_escritas_las_filas_pagadas_y_no_se_compara(tmp_path):
    posts, normal = [], T.api_ok()

    def http(metodo, ruta, token, cuerpo):
        posts.extend([ruta] if metodo == "POST" else [])
        if len(posts) == 4:
            raise KeyboardInterrupt
        return normal(metodo, ruta, token, cuerpo)

    with pytest.raises(KeyboardInterrupt):
        correr_veinte(tmp_path, http=http)
    detalle, comparacion = resultados(tmp_path)
    assert [x["id"] for x in detalle] == IDS[:3] and [f["id"] for f in comparacion["filas"]] == IDS[:3]
    assert_sin_comparar(comparacion, 3)


def test_una_segunda_corrida_no_pisa_las_filas_ya_pagadas(tmp_path, capsys):
    detalle = tmp_path / "corrida_gcp_detalle.jsonl"
    detalle.write_text("{}\n", encoding="utf-8")
    assert R.main(argumentos(tmp_path), fabrica=T._fallar_si_se_llama) == 2
    assert "refused" in capsys.readouterr().out and detalle.read_text(encoding="utf-8") == "{}\n"


def test_sin_salida_los_dos_archivos_van_a_la_carpeta_de_la_semana():
    rutas = R._rutas_veinte(R._argumentos(["--veinte"]))
    assert rutas == tuple(RAIZ / "semana-22" / "resultados" / n
                          for n in ("corrida_gcp_detalle.jsonl", "corrida_gcp_comparacion.json"))


def test_el_detalle_y_la_comparacion_pasan_por_la_redaccion(tmp_path, capsys):
    correo = "alguien" + "@" + "ejemplo.invalid"
    _, _, comparacion = correr_veinte(tmp_path, http=T.api_ok(respuesta=f"Escribe a {correo}."),
                                      sensibles=[T.URL, T.TOKEN_LARGO])
    texto = capsys.readouterr().out + (tmp_path / "corrida_gcp_detalle.jsonl").read_text(encoding="utf-8")
    assert comparacion["filas"][0]["respuesta"] == "Escribe a <correo>."
    assert T.PREGUNTA_ID not in texto + json.dumps(comparacion) and correo not in texto


def test_el_detalle_crea_su_carpeta_y_escribe_los_acentos_sin_escapar(tmp_path):
    ruta = tmp_path / "falta" / "carpeta" / "detalle.jsonl"
    V.escribir_detalle(ruta, [{"id": "s03-es", "nota": "evaluación"}, {"id": "s06-es"}], sensibles=[])
    assert ruta.read_text(encoding="utf-8") == '{"id": "s03-es", "nota": "evaluación"}\n{"id": "s06-es"}\n'


def test_un_valor_sensible_en_el_detalle_frena_su_escritura(tmp_path):
    ruta = tmp_path / "corrida_gcp_detalle.jsonl"
    with pytest.raises(ValueError):
        V.escribir_detalle(ruta, [{"id": "s03-es", "modelo": T.TOKEN_LARGO}], sensibles=[T.TOKEN_LARGO])
    assert not ruta.exists()


# ------------------------------------------------------------------------------------------- cold or warm, from the logs

OTRO_RUN = "ba9876543210"


def _agente(run: str, instancia: str) -> dict:
    return {"jsonPayload": {"tipo": "invoke_agent", "attrs": {"lab.run.id": run}}, "labels": {"instanceId": instancia}}


def _inicio(instancia: str) -> dict:
    return {"textPayload": "Starting new instance. Reason: AUTOSCALING", "labels": {"instanceId": instancia}}


def clases(*lecturas: tuple[str, list]) -> list[str]:
    """The class of each question, in order, when gcloud answers these entries for each one."""
    pendientes = [entradas for _, entradas in lecturas]
    lector = V.LectorArranque(lambda desde, hasta, condicion: pendientes.pop(0))
    return [lector(run, 0.0, 1.0) for run, _ in lecturas]


def test_una_instancia_que_arranca_en_la_ventana_de_su_pregunta_es_un_arranque_en_frio():
    assert clases((T.RUN, [_inicio("i1"), _agente(T.RUN, "i1")])) == ["frio"]


def test_una_instancia_que_ya_atendio_otra_pregunta_de_la_corrida_esta_caliente():
    assert clases((T.RUN, [_agente(T.RUN, "i1")]), (OTRO_RUN, [_agente(OTRO_RUN, "i1")])) == ["desconocido", "caliente"]


@pytest.mark.parametrize("entradas", [
    [], [_inicio("i1")], [_agente(T.RUN, "i1")], [_inicio("i2"), _agente(T.RUN, "i1")],
    [_inicio("i1"), _agente(OTRO_RUN, "i1")], [_inicio("i1"), _agente(T.RUN, "i1"), _agente(T.RUN, "i2")],
    [{"textPayload": "Starting new instance"}, {"jsonPayload": {"tipo": "invoke_agent", "attrs": {"lab.run.id": T.RUN}}}],
    [{"labels": "x", "jsonPayload": "x", "textPayload": 7}, {"labels": {"instanceId": 7}, "jsonPayload": {"attrs": "x"}}]])
def test_sin_prueba_de_la_instancia_de_la_pregunta_el_arranque_queda_desconocido(entradas):
    """No start line of the instance that served it, or no instance: a missing line is never read as a warm start."""
    assert clases((T.RUN, entradas)) == ["desconocido"]


def test_el_arranque_se_lee_con_el_mismo_lector_de_gcloud_y_llega_a_la_fila(tmp_path):
    ordenes = []

    def consultar(orden, entrada=""):
        ordenes.append(orden)
        return [json.dumps([_inicio("i1"), _agente(T.RUN, "i1")])]

    sesion = T.sesion_de(tmp_path)
    sesion.leer_arranque = V.LectorArranque(R.leer_entradas_gcloud("proyecto-prueba", consultar=consultar))
    filas = R.correr([T.tareas_gold()["s03-es"], T.tareas_gold()["a01-en"]], sesion)
    assert [f["arranque"] for f in filas] == ["frio", "caliente"]
    assert ordenes[0][:3] == ["gcloud", "logging", "read"] and "Starting new instance" in ordenes[0][3]
    assert 'resource.type="cloud_run_revision"' in ordenes[0][3] and "timestamp>=" in ordenes[0][3]


def test_un_gcloud_que_falla_deja_el_arranque_desconocido():
    lector = V.LectorArranque(R.leer_entradas_gcloud("proyecto-prueba", consultar=lambda orden, entrada="": None))
    assert lector(T.RUN, T.AHORA, T.AHORA + 60) == "desconocido"


def test_la_ventana_del_arranque_termina_despues_de_la_respuesta(tmp_path):
    ventanas = []
    sesion = T.sesion_de(tmp_path)
    sesion.leer_arranque = lambda run, desde, hasta: ventanas.append((run, desde, hasta)) or "frio"
    R.correr([T.tareas_gold()["s03-es"]], sesion)
    assert ventanas == [(T.RUN, T.AHORA, T.AHORA + R.MARGEN_SPANS_S)]


def test_sin_pedir_las_veinte_corren_las_cinco():
    assert [t["id"] for t in R.tareas_de_la_corrida(humo=False)] == list(R.SELECCION)


@pytest.mark.parametrize("bandera,lee", [([], False), (["--humo"], False), (["--veinte"], True)])
def test_solo_las_veinte_leen_el_arranque(bandera, lee):
    lector = R._lector_de_arranque(R._argumentos(bandera), "proyecto-prueba")
    assert isinstance(lector, V.LectorArranque) is lee
