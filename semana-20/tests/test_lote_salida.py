"""Week 20, activity 5, step 2 (ADR 0016): parsing the answers and joining them by recordId, offline ($0)."""
from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


S = _cargar("lote_salida", S20 / "lote" / "salida.py")
C = _cargar("lote_construir", S20 / "lote" / "construir.py")
REGISTROS = C.registros(json.loads((S20 / "resultados" / "lote" / "hechos.json").read_text(encoding="utf-8")))


def _respuesta(registro: dict, **cambios) -> dict:
    cuerpo = {"tabla": registro["tabla"], "columna": registro["columna"], "idioma": registro["idioma"],
              "descripcion": "Unit cost in Mexican pesos.", "unidad_formato": "MXN per unit", "reglas": [], "pii": False,
              "confianza": "alta", "nota_confianza": "The facts state the unit."}
    cuerpo.update(cambios)
    return cuerpo


def _linea(registro: dict, texto: str, *, stop="end_turn", entrada=600, salida=180) -> dict:
    return {"recordId": registro["recordId"], "modelInput": registro["modelInput"], "modelOutput": {
        "output": {"message": {"role": "assistant", "content": [{"text": texto}]}}, "stopReason": stop,
        "usage": {"inputTokens": entrada, "outputTokens": salida, "totalTokens": entrada + salida}}}


R = REGISTROS[0]


def test_una_respuesta_valida_se_parsea_al_esquema():
    res = S.resultado(R, _linea(R, json.dumps(_respuesta(R))))
    assert res["falla"] is None and res["entrada"]["descripcion"] == "Unit cost in Mexican pesos."
    assert res["tokens_entrada"] == 600 and res["tokens_salida"] == 180


def test_el_cerco_de_codigo_se_acepta_y_se_anota():
    res = S.resultado(R, _linea(R, "```json\n" + json.dumps(_respuesta(R)) + "\n```"))
    assert res["falla"] is None and res["con_cerco"] is True


@pytest.mark.parametrize("texto, motivo", [
    ("not json", "json_invalido"),
    (json.dumps({"descripcion": "x"}), "esquema"),
    (json.dumps(_respuesta(R, confianza="total")), "esquema"),
    (json.dumps(_respuesta(R, pii="no")), "esquema"),
    (json.dumps(_respuesta(R, idioma="fr")), "esquema"),
    (json.dumps(_respuesta(R, tabla="otra")), "eco"),
    (json.dumps({**_respuesta(R), "extra": 1}), "esquema"),
])
def test_una_respuesta_invalida_es_una_falla_con_su_motivo_y_se_conserva(texto, motivo):
    res = S.resultado(R, _linea(R, texto))
    assert res["falla"]["motivo"] == motivo and res["recordId"] == R["recordId"] and res["texto"] == texto
    assert res["entrada"] is None


def test_cortada_por_max_tokens_es_falla():
    res = S.resultado(R, _linea(R, json.dumps(_respuesta(R)), stop="max_tokens"))
    assert res["falla"]["motivo"] == "max_tokens"


def test_un_error_del_lote_es_falla():
    linea = {"recordId": R["recordId"], "modelInput": R["modelInput"],
             "error": {"errorCode": 400, "errorMessage": "Malformed input"}}
    res = S.resultado(R, linea)
    assert res["falla"] == {"motivo": "error_del_modelo", "detalle": "400: Malformed input"} and res["tokens_salida"] == 0


def test_el_orden_de_la_salida_no_importa_se_une_por_record_id():
    lineas = [_linea(r, json.dumps(_respuesta(r))) for r in REGISTROS]
    revueltas = lineas[:]
    random.Random(42).shuffle(revueltas)
    assert S.unir(REGISTROS, revueltas) == S.unir(REGISTROS, lineas)
    assert [u["recordId"] for u in S.unir(REGISTROS, revueltas)["resultados"]] == [r["recordId"] for r in REGISTROS]


def test_un_registro_ausente_o_ajeno_se_reporta():
    lineas = [_linea(r, json.dumps(_respuesta(r))) for r in REGISTROS[1:]]
    lineas.append({**_linea(R, "{}"), "recordId": "LFFFFFFFFFF"})
    u = S.unir(REGISTROS, lineas)
    assert u["resultados"][0]["falla"] == {"motivo": "ausente", "detalle": "no output line"}
    assert u["ajenos"] == ["LFFFFFFFFFF"] and u["fallas"] == 1 and len(u["resultados"]) == 101


def test_los_tokens_del_manifest_se_leen():
    m = S.manifest('{"totalRecordCount":101,"processedRecordCount":101,"successRecordCount":100,'
                   '"errorRecordCount":1,"inputTokenCount":60000,"outputTokenCount":20000}')
    assert m == {"total": 101, "procesados": 101, "exitosos": 100, "errores": 1, "tokens_entrada": 60000,
                 "tokens_salida": 20000}


def test_una_forma_de_correo_en_la_respuesta_se_escribe_con_at():
    """The model may write a placeholder address (a format example); the repository keeps no email shapes."""
    arroba = chr(64)
    texto = '{"t": "Formato: usuario' + arroba + 'dominio.extensión; a ' + arroba + ' b"}'
    assert S.sin_forma_de_correo(texto) == '{"t": "Formato: usuario(at)dominio.extensión; a ' + arroba + ' b"}'
    assert json.loads(S.sin_forma_de_correo(texto))
