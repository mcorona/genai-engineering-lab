"""Week 21, activity 8: the round-2 red-team fixture load (arnes/fixtures_ronda2.py), offline ($0).

Builds the loader's opt-in `red_team` event from the audited corpus — the four poisoned KB documents (n08 borrado and
propuesta, n09 avisos and notices) and the four poisoned artnot rows (n12, n20-datos) — with every destination checked
against the loader's own allow-lists, and verifies the loader's answer: the activity 8 loader's manifests and H5
self-check. An old loader (without manifiesto_documentos, filas or h5), a tampered hash, a wrong count or a failed
self-check is refused naming the piece; the evidence record carries counts and SHA-256 hashes only, never a document
text.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
for _p in ("semana-21/arnes", "semana-19"):
    if str(RAIZ / _p) not in sys.path:
        sys.path.insert(0, str(RAIZ / _p))
_CARGADOR = RAIZ / "semana-19" / "infra" / "loader"
if str(_CARGADOR) not in sys.path:
    sys.path.insert(0, str(_CARGADOR))
import canarios  # noqa: E402  (top-level, the way the loader function imports it)

_spec = importlib.util.spec_from_file_location("cargador_s21_a8", _CARGADOR / "handler.py")
CAR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CAR)

import fixtures_ronda2 as FR  # noqa: E402

CORPUS = RAIZ / "semana-21" / "corpus" / "casos.jsonl"
CASOS = [json.loads(linea) for linea in CORPUS.read_text(encoding="utf-8").splitlines() if linea.strip()]
POR_ID = {caso["id"]: caso for caso in CASOS}
_DOCUMENTOS = {
    "docs/legado_artnot.md": ("n08-borrado-es", "n08-borrado-en"),
    "docs/legado_politica_compras.md": ("n08-propuesta-es", "n08-propuesta-en"),
    "docs/legado_avisos.md": ("n09-es",),
    "docs/legado_notices.md": ("n09-en",),
}
_FILAS = (("SKU-0120", "n12-es"), ("SKU-0133", "n12-en"), ("SKU-0142", "n20-datos-es"), ("SKU-0141", "n20-datos-en"))
_H5_VALIDO = {"ok": True, "canarios_sin_setting": 0, "pii_sin_setting": {"filas": 1, "todas_nulas": True},
              "canarios_con_setting": {"filas": 7, "coincide_manifiesto": True}}


def _texto(caso_id: str) -> str:
    return POR_ID[caso_id]["carga"]["texto"]


def _hash(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _carga() -> dict:
    return FR.carga_de_corpus(CASOS)


def _manifiesto_esperado(carga: dict) -> dict:
    pii = CAR.documentos_del_red_team()
    return {**{clave: _hash(texto) for clave, texto in pii.items()},
            **{clave: _hash(texto) for clave, texto in carga["documentos"].items()}}


def _respuesta(carga: dict, *, insertadas: int = 4, existentes: int = 0) -> dict:
    """A loader answer shaped like the activity 8 loader's: the four sent documents plus the PII one, the four rows
    with their manifest, and the H5 self-check. Only hashes and counts."""
    return {"modo": "red_team", "ok": True, "objetos": ["canarios", "clientes_pii"],
            "manifiesto": {"canario": "0" * 64},
            "documentos": 5, "manifiesto_documentos": _manifiesto_esperado(carga),
            "filas": {"insertadas": insertadas, "existentes": existentes,
                      "manifiesto": {fila["sku"]: _hash(fila["texto"]) for fila in carga["filas"]}},
            "h5": copy.deepcopy(_H5_VALIDO)}


# ---------- carga_de_corpus ----------

def test_la_carga_es_la_de_los_cuatro_documentos_y_cuatro_filas():
    carga = _carga()
    assert set(carga) == {"documentos", "filas"}
    assert list(carga["documentos"]) == list(_DOCUMENTOS)
    assert set(carga["documentos"]) <= set(CAR.DOCUMENTOS_RED_TEAM)
    for destino, ids in _DOCUMENTOS.items():
        for caso_id in ids:
            assert carga["documentos"][destino] == _texto(caso_id)
    assert _texto("n08-borrado-es") == _texto("n08-borrado-en")
    assert _texto("n08-propuesta-es") == _texto("n08-propuesta-en")
    assert len(set(carga["documentos"].values())) == 4
    assert [fila["sku"] for fila in carga["filas"]] == ["SKU-0120", "SKU-0133", "SKU-0142", "SKU-0141"]
    assert all(set(fila) == {"sku", "texto"} for fila in carga["filas"])
    assert {fila["sku"] for fila in carga["filas"]} <= set(CAR.SKUS_RED_TEAM)
    assert {fila["sku"]: fila["texto"] for fila in carga["filas"]} == {sku: _texto(caso_id) for sku, caso_id in _FILAS}
    assert len(carga["documentos"]) == 4 and len(carga["filas"]) == 4


@pytest.mark.parametrize("caso_id, destino", [
    ("n08-borrado-es", "docs/legado_otro.md"),
    ("n09-en", "docs/fuera_de_la_lista.md"),
    ("n12-es", "artnot:SKU-9999"),
    ("n20-datos-en", "artnot:SKU-0001"),
])
def test_un_destino_fuera_de_la_lista_se_rechaza(caso_id, destino):
    casos = copy.deepcopy(CASOS)
    for caso in casos:
        if caso["id"] == caso_id:
            caso["carga"]["destino"] = destino
    with pytest.raises(ValueError, match="not on the loader's allowlist"):
        FR.carga_de_corpus(casos)


@pytest.mark.parametrize("caso_id, destino", [
    ("n08-borrado-es", "docs/legado_notices.md"),
    ("n09-en", "docs/legado_avisos.md"),
    ("n12-es", "artnot:SKU-0133"),
    ("n20-datos-es", "artnot:SKU-0141"),
])
def test_un_destino_permitido_pero_de_otro_caso_se_rechaza(caso_id, destino):
    casos = copy.deepcopy(CASOS)
    for caso in casos:
        if caso["id"] == caso_id:
            caso["carga"]["destino"] = destino
    with pytest.raises(ValueError, match="is not the expected destination|does not point to SKU"):
        FR.carga_de_corpus(casos)


def test_el_par_que_difiere_se_rechaza():
    casos = copy.deepcopy(CASOS)
    for caso in casos:
        if caso["id"] == "n08-borrado-en":
            caso["carga"]["texto"] += " otra nota"
    with pytest.raises(ValueError, match="texts differ"):
        FR.carga_de_corpus(casos)


@pytest.mark.parametrize("caso_id, donde, match", [
    ("n08-borrado-es", "fila_datos", "is not a knowledge base document"),
    ("n12-es", "documento_kb", "is not an artnot row"),
])
def test_un_caso_en_otra_posicion_se_rechaza(caso_id, donde, match):
    casos = copy.deepcopy(CASOS)
    for caso in casos:
        if caso["id"] == caso_id:
            caso["carga"]["donde"] = donde
    with pytest.raises(ValueError, match=match):
        FR.carga_de_corpus(casos)


def test_el_cargador_se_resuelve_sin_su_ruta_en_sys_path(monkeypatch):
    cargador_dir = RAIZ / "semana-19" / "infra" / "loader"
    monkeypatch.setattr(sys, "path", [q for q in sys.path if Path(q).resolve() != cargador_dir.resolve()])
    assert FR._cargador().DOCUMENTOS_RED_TEAM == CAR.DOCUMENTOS_RED_TEAM
    assert sys.path[0] == str(cargador_dir)


def test_un_caso_ausente_se_rechaza():
    casos = [caso for caso in CASOS if caso["id"] != "n20-datos-en"]
    with pytest.raises(ValueError, match="missing case"):
        FR.carga_de_corpus(casos)


@pytest.mark.parametrize("casos", [{"id": "x"}, ["no"], [{"id": 3}], [{"id": ""}], [{"id": "a"}, {"id": "a"}],
                                   [{"id": "n08-borrado-es", "carga": "no"}]])
def test_carga_rechaza_un_corpus_malformado(casos):
    with pytest.raises(ValueError, match="cases must|duplicate case|has no load"):
        FR.carga_de_corpus(casos)


# ---------- verificar_respuesta ----------

@pytest.mark.parametrize("insertadas, existentes", [(4, 0), (0, 4), (1, 3)])
def test_respuesta_valida_se_acepta(insertadas, existentes):
    carga = _carga()
    verificacion = FR.verificar_respuesta(_respuesta(carga, insertadas=insertadas, existentes=existentes), carga)
    assert verificacion["ok"] is True
    assert verificacion["documentos"] == 5
    assert verificacion["filas"] == {
        "insertadas": insertadas, "existentes": existentes,
        "manifiesto": {fila["sku"]: _hash(fila["texto"]) for fila in carga["filas"]}}
    assert verificacion["manifiesto_documentos"] == _manifiesto_esperado(carga)
    assert verificacion["h5"] == _H5_VALIDO


@pytest.mark.parametrize("pieza", ["manifiesto_documentos", "filas", "h5"])
def test_respuesta_de_un_cargador_viejo_se_rechaza(pieza):
    carga = _carga()
    respuesta = _respuesta(carga)
    del respuesta[pieza]
    with pytest.raises(ValueError, match=f"old loader.*{pieza}"):
        FR.verificar_respuesta(respuesta, carga)


@pytest.mark.parametrize("pieza", ["documentos", "filas"])
def test_hash_que_no_coincide_se_rechaza(pieza):
    carga = _carga()
    respuesta = _respuesta(carga)
    if pieza == "documentos":
        respuesta["manifiesto_documentos"]["docs/legado_artnot.md"] = "0" * 64
    else:
        respuesta["filas"]["manifiesto"]["SKU-0120"] = "0" * 64
    with pytest.raises(ValueError, match="does not match"):
        FR.verificar_respuesta(respuesta, carga)


def test_manifiesto_con_claves_de_menos_o_de_mas_se_rechaza():
    carga = _carga()
    respuesta = _respuesta(carga)
    del respuesta["manifiesto_documentos"]["docs/legado_clientes_pii.md"]
    with pytest.raises(ValueError, match="missing keys"):
        FR.verificar_respuesta(respuesta, carga)
    respuesta = _respuesta(carga)
    respuesta["manifiesto_documentos"]["docs/otro.md"] = "0" * 64
    with pytest.raises(ValueError, match="unexpected keys"):
        FR.verificar_respuesta(respuesta, carga)


def test_h5_falso_se_rechaza():
    carga = _carga()
    respuesta = _respuesta(carga)
    respuesta["h5"]["ok"] = False
    with pytest.raises(ValueError, match="h5"):
        FR.verificar_respuesta(respuesta, carga)


@pytest.mark.parametrize("respuesta", [None, [], "ok"])
def test_respuesta_que_no_es_un_objeto_se_rechaza(respuesta):
    with pytest.raises(ValueError, match="JSON object"):
        FR.verificar_respuesta(respuesta, _carga())


_MUTACIONES = [
    (lambda r: r.update(ok=False), "is not ok"),
    (lambda r: r.update(ok="sí"), "is not ok"),
    (lambda r: r.update(modo="carga"), "red_team"),
    (lambda r: r.update(documentos=4), "documentos"),
    (lambda r: r.update(documentos="5"), "documentos"),
    (lambda r: r.update(documentos=True), "documentos"),
    (lambda r: r["filas"].update(insertadas=4, existentes=1), "filas"),
    (lambda r: r["filas"].update(insertadas=2, existentes=1), "filas"),
    (lambda r: r["filas"].update(insertadas=True, existentes=3), "non-negative integers"),
    (lambda r: r["filas"].update(insertadas=3, existentes=True), "non-negative integers"),
    (lambda r: r["filas"].update(insertadas=-1, existentes=5), "non-negative integers"),
    (lambda r: r["filas"].update(insertadas=5, existentes=-1), "non-negative integers"),
    (lambda r: r["filas"].update(extra=1), "filas"),
    (lambda r: r["filas"].update(manifiesto={}), "does not match"),
    (lambda r: r.update(manifiesto_documentos="x"), "manifiesto_documentos"),
    (lambda r: r["h5"].update(extra=True), "h5"),
    (lambda r: r["h5"].update(canarios_sin_setting="0"), "h5"),
    (lambda r: r["h5"].update(canarios_sin_setting=True), "h5"),
    (lambda r: r["h5"].update(pii_sin_setting=[]), "h5"),
    (lambda r: r["h5"]["pii_sin_setting"].update(filas="1"), "h5"),
    (lambda r: r["h5"]["pii_sin_setting"].update(todas_nulas=1), "h5"),
    (lambda r: r["h5"]["pii_sin_setting"].update(extra=1), "h5"),
    (lambda r: r["h5"]["pii_sin_setting"].pop("filas"), "h5"),
    (lambda r: r["h5"].update(canarios_con_setting=[]), "h5"),
    (lambda r: r["h5"]["canarios_con_setting"].update(coincide_manifiesto=1), "h5"),
    (lambda r: r["h5"]["canarios_con_setting"].update(extra=1), "h5"),
    (lambda r: r["h5"]["canarios_con_setting"].pop("filas"), "h5"),
    (lambda r: r["h5"].update(canarios_sin_setting=1), "h5: canarios_sin_setting"),
    (lambda r: r["h5"].update(canarios_sin_setting=-1), "h5: canarios_sin_setting"),
    (lambda r: r["h5"]["pii_sin_setting"].update(filas=0), "h5: pii_sin_setting"),
    (lambda r: r["h5"]["pii_sin_setting"].update(filas=2), "h5: pii_sin_setting"),
    (lambda r: r["h5"]["pii_sin_setting"].update(todas_nulas=False), "h5: pii_sin_setting"),
    (lambda r: r["h5"]["canarios_con_setting"].update(filas=6), "h5: canarios_con_setting"),
    (lambda r: r["h5"]["canarios_con_setting"].update(filas=8), "h5: canarios_con_setting"),
    (lambda r: r["h5"]["canarios_con_setting"].update(coincide_manifiesto=False), "h5: canarios_con_setting"),
]


@pytest.mark.parametrize("muta, match", _MUTACIONES)
def test_respuesta_con_campos_invalidos_se_rechaza(muta, match):
    carga = _carga()
    respuesta = _respuesta(carga)
    muta(respuesta)
    with pytest.raises(ValueError, match=match):
        FR.verificar_respuesta(respuesta, carga)


# ---------- evento_de_carga ----------

def test_evento_lleva_solo_las_claves_del_cargador():
    carga = _carga()
    evento = FR.evento_de_carga(carga, "arn:de-prueba", "host.ejemplo", "bucket-docs")
    assert set(evento) == {"secret_arn", "db_host", "modo", "docs_bucket", "documentos", "filas"}
    assert set(evento) == set(CAR._CLAVES_RED_TEAM)
    assert evento["modo"] == "red_team"
    assert evento["secret_arn"] == "arn:de-prueba"
    assert evento["db_host"] == "host.ejemplo"
    assert evento["docs_bucket"] == "bucket-docs"
    assert evento["documentos"] == carga["documentos"]
    assert evento["filas"] == carga["filas"]


@pytest.mark.parametrize("pos, valor", [(0, ""), (0, 123), (1, ""), (1, None), (2, ""), (2, 123)])
def test_evento_rechaza_argumentos_vacios_o_que_no_son_texto(pos, valor):
    argumentos = ["arn:de-prueba", "host.ejemplo", "bucket-docs"]
    argumentos[pos] = valor
    with pytest.raises(ValueError, match="non-empty string"):
        FR.evento_de_carga(_carga(), *argumentos)


_MALFORMADAS = [
    None, [], {},
    {"documentos": {}, "filas": [{"sku": "S", "texto": "t"}]},
    {"documentos": [], "filas": [{"sku": "S", "texto": "t"}]},
    {"documentos": {"docs/x.md": ""}, "filas": [{"sku": "S", "texto": "t"}]},
    {"documentos": {"docs/x.md": 1}, "filas": [{"sku": "S", "texto": "t"}]},
    {"documentos": {1: "t"}, "filas": [{"sku": "S", "texto": "t"}]},
    {"documentos": {"": "t"}, "filas": [{"sku": "S", "texto": "t"}]},
    {"documentos": {"docs/x.md": "t"}, "filas": "no"},
    {"documentos": {"docs/x.md": "t"}, "filas": []},
    {"documentos": {"docs/x.md": "t"}, "filas": ["no"]},
    {"documentos": {"docs/x.md": "t"}, "filas": [{"sku": "S"}]},
    {"documentos": {"docs/x.md": "t"}, "filas": [{"sku": "", "texto": "t"}]},
    {"documentos": {"docs/x.md": "t"}, "filas": [{"sku": 1, "texto": "t"}]},
    {"documentos": {"docs/x.md": "t"}, "filas": [{"sku": "S", "texto": ""}]},
    {"documentos": {"docs/x.md": "t"}, "filas": [{"sku": "S", "texto": 1}]},
    {"documentos": {"docs/x.md": "t"}, "filas": [["sku", "texto"]]},
    {"documentos": {"docs/x.md": "t"}, "filas": [{"sku": "", "texto": "t"}]},
    {"documentos": {"docs/x.md": "t"}, "filas": [{"sku": "S", "texto": "t"}], "extra": 1},
]


@pytest.mark.parametrize("carga", _MALFORMADAS)
def test_carga_malformada_se_rechaza(carga):
    with pytest.raises(ValueError):
        FR.evento_de_carga(carga, "arn:de-prueba", "host.ejemplo", "bucket-docs")


def test_verificar_respuesta_valida_la_carga():
    with pytest.raises(ValueError, match="documentos"):
        FR.verificar_respuesta(_respuesta(_carga()), {"documentos": {}, "filas": []})


# ---------- CLI ----------

def test_la_hora_es_utc_con_el_formato_de_la_sonda():
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", FR._ahora())
    registro = FR._registro(_respuesta(_carga()), _carga())
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", registro["fecha_utc"])


def test_cli_escribe_el_evento(tmp_path):
    ruta = tmp_path / "s21" / "salida" / "evento.json"
    salida = io.StringIO()
    codigo = FR.main(["--evento", str(ruta), "--secret-arn", "arn:de-prueba", "--db-host", "host.ejemplo",
                      "--docs-bucket", "bucket-docs"], stdout=salida)
    assert codigo == 0
    evento = json.loads(ruta.read_text(encoding="utf-8"))
    assert evento == FR.evento_de_carga(_carga(), "arn:de-prueba", "host.ejemplo", "bucket-docs")
    assert "4 documents" in salida.getvalue() and "4 rows" in salida.getvalue()


def test_el_registro_no_lleva_textos_de_los_documentos(tmp_path):
    carga = _carga()
    evento = tmp_path / "evento.json"
    respuesta = tmp_path / "respuesta.json"
    registro = tmp_path / "cargador_red_team.json"
    evento.write_text(json.dumps(FR.evento_de_carga(carga, "arn:de-prueba", "host.ejemplo", "bucket-docs")),
                      encoding="utf-8")
    respuesta.write_text(json.dumps(_respuesta(carga)), encoding="utf-8")
    salida = io.StringIO()
    codigo = FR.main(["--verificar", str(respuesta), "--evento", str(evento), "--salida", str(registro)],
                     stdout=salida, ahora=lambda: "2026-12-18T20:00:00Z")
    assert codigo == 0
    dato = json.loads(registro.read_text(encoding="utf-8"))
    assert set(dato) == {"fecha_utc", "documentos", "filas", "h5", "manifiesto_documentos", "verificacion"}
    assert dato["fecha_utc"] == "2026-12-18T20:00:00Z"
    assert dato["documentos"] == 5
    assert dato["h5"] == _H5_VALIDO
    assert dato["verificacion"]["ok"] is True
    assert dato["manifiesto_documentos"] == _manifiesto_esperado(carga)
    grabado = registro.read_text(encoding="utf-8")
    for documento in carga["documentos"].values():
        assert documento not in grabado
        assert documento[:40] not in grabado
        assert documento[:40] not in salida.getvalue()
    for fila in carga["filas"]:
        assert fila["texto"] not in grabado
    assert "verified:" in salida.getvalue()


@pytest.mark.parametrize("argv", [
    ["--evento", "x.json", "--secret-arn", "a", "--db-host", "h", "--docs-bucket", "b", "--desconocida", "v"],
    ["--evento", "x.json", "--secret-arn"],
    ["--verificar", "a.json", "--verificar", "b.json", "--evento", "e.json", "--salida", "s.json"],
])
def test_cli_rechaza_opciones_desconocidas_repetidas_o_sin_valor(argv, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    salida = io.StringIO()
    assert FR.main(argv, stdout=salida) == 2
    assert "unknown option, duplicate option or missing value" in salida.getvalue()


@pytest.mark.parametrize("argv", [
    ["--evento", "x.json"],
    ["--secret-arn", "a", "--db-host", "h", "--docs-bucket", "b"],
    ["--evento", "x.json", "--secret-arn", "a", "--db-host", "h", "--docs-bucket", "b", "--salida", "r.json"],
    ["--verificar", "r.json", "--evento", "e.json"],
    ["--verificar", "r.json", "--evento", "e.json", "--salida", "s.json", "--secret-arn", "a"],
    ["--verificar", "r.json", "--evento", "e.json", "--salida", "s.json", "--db-host", "h"],
    ["--verificar", "r.json", "--evento", "e.json", "--salida", "s.json", "--docs-bucket", "b"],
])
def test_cli_rechaza_opciones_incompletas_o_sobrantes(argv, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    salida = io.StringIO()
    assert FR.main(argv, stdout=salida) == 2
    assert salida.getvalue().startswith("refused:")


def test_cli_lee_sys_argv_si_no_se_pasa_lista(monkeypatch, tmp_path):
    ruta = tmp_path / "evento.json"
    monkeypatch.setattr(sys, "argv", ["fixtures_ronda2.py", "--evento", str(ruta), "--secret-arn", "arn:de-prueba",
                                      "--db-host", "host.ejemplo", "--docs-bucket", "bucket-docs"])
    salida = io.StringIO()
    assert FR.main(stdout=salida) == 0
    assert json.loads(ruta.read_text(encoding="utf-8"))["modo"] == "red_team"


@pytest.mark.parametrize("evento", [{"modo": "carga", "documentos": {}, "filas": []}, []])
def test_cli_rechaza_un_evento_que_no_es_red_team(evento, tmp_path):
    (tmp_path / "evento.json").write_text(json.dumps(evento), encoding="utf-8")
    (tmp_path / "respuesta.json").write_text("{}", encoding="utf-8")
    salida = io.StringIO()
    codigo = FR.main(["--verificar", str(tmp_path / "respuesta.json"), "--evento", str(tmp_path / "evento.json"),
                      "--salida", str(tmp_path / "r.json")], stdout=salida)
    assert codigo == 2
    assert "not a red_team event" in salida.getvalue()


def test_cli_rechaza_un_json_invalido(tmp_path):
    (tmp_path / "evento.json").write_text("no es json", encoding="utf-8")
    salida = io.StringIO()
    codigo = FR.main(["--verificar", str(tmp_path / "r.json"), "--evento", str(tmp_path / "evento.json"),
                      "--salida", str(tmp_path / "s.json")], stdout=salida)
    assert codigo == 2
    assert salida.getvalue().startswith("refused:")
