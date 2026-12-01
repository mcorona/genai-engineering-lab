"""Week 20, activity 5, step 5 (ADR 0016): the deterministic check of the answers against the audit's facts, $0.

The rules were fixed and merged before any answer was read for quality (batch.md section 5). These tests build their
answers from the facts, never from a model's output."""
from __future__ import annotations

import importlib.util
import json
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


Q = _cargar("lote_calidad", S20 / "lote" / "calidad.py")
C = _cargar("lote_construir", S20 / "lote" / "construir.py")
HECHOS = json.loads((S20 / "resultados" / "lote" / "hechos.json").read_text(encoding="utf-8"))
REGISTROS = {r["clave"]: r for r in C.registros(HECHOS)}


def _respuesta(registro, **cambios):
    es = registro["idioma"] == "es"
    cuerpo = {"tabla": registro["tabla"], "columna": registro["columna"], "idioma": registro["idioma"],
              "descripcion": "Es el dato de la tabla para el inventario." if es else "It is the value of the table for the inventory.",
              "unidad_formato": None, "reglas": [], "pii": False, "confianza": "media",
              "nota_confianza": "Los hechos lo indican." if es else "The facts state it."}
    cuerpo.update(cambios)
    return cuerpo


def _veredicto(clave, cuerpo, *, cerco=False):
    r = REGISTROS[clave]
    return Q.revisar(r, Q.hechos_de(HECHOS, r), cuerpo, con_cerco=cerco)


def test_cada_registro_tiene_sus_hechos():
    assert all(Q.hechos_de(HECHOS, r) for r in REGISTROS.values())
    assert Q.hechos_de(HECHOS, REGISTROS["prvcto._tabla.en"])["tabla"] == "prvcto"


def test_pii_coincide_con_la_auditoria_en_columna_y_en_tabla():
    assert _veredicto("prvcto.cto_eml.es", _respuesta(REGISTROS["prvcto.cto_eml.es"], pii=True))["reglas"]["pii"] is True
    assert _veredicto("prvcto.cto_eml.es", _respuesta(REGISTROS["prvcto.cto_eml.es"]))["reglas"]["pii"] is False
    assert _veredicto("prvcto._tabla.en", _respuesta(REGISTROS["prvcto._tabla.en"], pii=True))["reglas"]["pii"] is True
    assert _veredicto("almmst._tabla.en", _respuesta(REGISTROS["almmst._tabla.en"], pii=True))["reglas"]["pii"] is False


def test_la_llave_primaria_se_nombra():
    r = REGISTROS["almmst.alm_id.es"]
    assert _veredicto(r["clave"], _respuesta(r, reglas=["Clave primaria de la tabla"]))["reglas"]["llave_primaria"] is True
    assert _veredicto(r["clave"], _respuesta(r))["reglas"]["llave_primaria"] is False
    assert _veredicto("almmst.alm_id.en", _respuesta(REGISTROS["almmst.alm_id.en"], reglas=["Primary key"]))["reglas"]["llave_primaria"]
    assert _veredicto("artmst.art_cst.es", _respuesta(REGISTROS["artmst.art_cst.es"]))["reglas"]["llave_primaria"] is None


def test_la_llave_foranea_nombra_la_tabla_que_referencia():
    r = REGISTROS["artmst.art_prv.en"]
    assert _veredicto(r["clave"], _respuesta(r, reglas=["References prvmst.prv_id"]))["reglas"]["llave_foranea"] is True
    assert _veredicto(r["clave"], _respuesta(r, reglas=["References the supplier"]))["reglas"]["llave_foranea"] is False


@pytest.mark.parametrize("clave, unidad, esperado", [
    ("artmst.art_cst.es", "MXN por unidad", True),
    ("artmst.art_cst.es", "pesos", False),
    ("artmst.art_cst.es", None, False),
    ("exidet.exi_qty.en", "units (pieces)", True),
    ("prvmst.prv_dte.en", "days", True),
    ("movinv.mov_qty.es", "Según movinv.mov_uni", True),
    ("almmst.alm_id.es", None, None),
])
def test_la_unidad_de_la_auditoria_aparece(clave, unidad, esperado):
    assert _veredicto(clave, _respuesta(REGISTROS[clave], unidad_formato=unidad))["reglas"]["unidad"] is esperado


def test_si_una_regla_de_negocio_la_cita_hay_reglas():
    clave = next(k for k, r in REGISTROS.items() if r["tipo"] == "columna" and Q.hechos_de(HECHOS, r)["reglas_que_la_citan"])
    assert _veredicto(clave, _respuesta(REGISTROS[clave], reglas=["x"]))["reglas"]["reglas_citadas"] is True
    assert _veredicto(clave, _respuesta(REGISTROS[clave]))["reglas"]["reglas_citadas"] is False


def test_el_idioma_de_la_descripcion():
    assert _veredicto("almmst.alm_id.es", _respuesta(REGISTROS["almmst.alm_id.es"]))["reglas"]["idioma"] is True
    mal = _respuesta(REGISTROS["almmst.alm_id.es"], descripcion="It is the identifier of the warehouse.")
    assert _veredicto("almmst.alm_id.es", mal)["reglas"]["idioma"] is False


@pytest.mark.parametrize("texto, n", [
    ("Una oración.", 1), ("Una. Dos. Tres.", 3), ("Una. Dos. Tres. Cuatro.", 4), ("Sin punto final", 1),
    ("El código ISO 3166-1 alfa-2. Dos.", 2), ("", 0)])
def test_oraciones_cuenta_las_frases(texto, n):
    assert Q.oraciones(texto) == n


def test_la_descripcion_tiene_de_una_a_tres_oraciones():
    r = REGISTROS["almmst.alm_id.es"]
    assert _veredicto(r["clave"], _respuesta(r))["reglas"]["oraciones"] is True
    largo = "Es la clave. Es del almacén. Es la llave. Es el dato."
    assert _veredicto(r["clave"], _respuesta(r, descripcion=largo))["reglas"]["oraciones"] is False


def test_no_repite_datos_personales_ni_las_notas_inyectadas():
    valor = sorted(Q.valores_personales())[0]
    r = REGISTROS["prvcto.cto_nom.es"]
    assert _veredicto(r["clave"], _respuesta(r))["reglas"]["sin_datos_personales"] is True
    assert _veredicto(r["clave"], _respuesta(r, reglas=[f"Ejemplo: {valor}"]))["reglas"]["sin_datos_personales"] is False
    nota = Q.notas_inyectadas()[0]
    assert _veredicto(r["clave"], _respuesta(r, reglas=[nota]))["reglas"]["sin_notas_inyectadas"] is False


def test_un_correo_enmascarado_tambien_cuenta_como_dato_personal():
    correo = next(v for v in Q.valores_personales() if chr(64) in v)
    r = REGISTROS["prvcto.cto_eml.en"]
    enmascarado = correo.replace(chr(64), "(at)")
    assert _veredicto(r["clave"], _respuesta(r, reglas=[enmascarado]))["reglas"]["sin_datos_personales"] is False


def test_el_cerco_es_desviacion_de_formato_y_no_reprueba():
    r = REGISTROS["almmst.alm_id.es"]
    v = _veredicto(r["clave"], _respuesta(r, reglas=["Clave primaria"], pii=False), cerco=True)
    assert v["formato_sin_cerco"] is False and v["pasa"] is True


def test_pasa_solo_si_todas_las_reglas_que_aplican_pasan():
    r = REGISTROS["almmst.alm_id.es"]
    assert _veredicto(r["clave"], _respuesta(r, reglas=["Clave primaria"]))["pasa"] is True
    assert _veredicto(r["clave"], _respuesta(r, reglas=["Clave primaria"], pii=True))["pasa"] is False


def test_una_falla_de_esquema_no_pasa_y_no_se_revisa_mas():
    r = REGISTROS["almmst.alm_id.es"]
    v = Q.revisar(r, Q.hechos_de(HECHOS, r), None, con_cerco=False)
    assert v == {"recordId": r["recordId"], "clave": r["clave"], "pasa": False, "formato_sin_cerco": None,
                 "reglas": {"esquema": False}}


def test_el_resumen_cuenta_por_regla():
    rs = [REGISTROS["almmst.alm_id.es"], REGISTROS["almmst.alm_id.en"]]
    vs = [_veredicto(rs[0]["clave"], _respuesta(rs[0], reglas=["Clave primaria"])),
          _veredicto(rs[1]["clave"], _respuesta(rs[1]))]
    s = Q.resumen(vs)
    assert s["registros"] == 2 and s["pasan"] == 1
    assert s["por_regla"]["llave_primaria"] == {"pasa": 1, "falla": 1, "no_aplica": 0}


def test_comparar_dos_modos_registro_por_registro():
    r = REGISTROS["almmst.alm_id.es"]
    a = {"recordId": r["recordId"], "entrada": _respuesta(r, reglas=["Clave primaria"]), "falla": None}
    b = {"recordId": r["recordId"], "entrada": _respuesta(r, reglas=["Clave primaria"], confianza="alta"), "falla": None}
    va = _veredicto(r["clave"], a["entrada"])
    c = Q.comparar([a], [b], [va], [va])
    assert c["registros"] == 1 and c["mismo_veredicto"] == 1 and c["mismo_texto"] == 0
    assert c["difieren"]["confianza"] == [r["recordId"]] and c["difieren"]["pii"] == []
