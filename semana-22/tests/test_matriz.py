"""Week 22, activity 2: every row of the matrix is backed, and matriz.md shows the same rows as matriz.json ($0, offline).

The plan asks for a source and a date in every row and an evidence file behind every "measured" mark. The rows are also
text copied from web pages into a public document, so a row with markup, an unofficial link or a path outside the
repository is rejected, not cleaned.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar  # noqa: E402

M = cargar("matriz_s22", RAIZ / "semana-22" / "matriz" / "generar.py")
MD = RAIZ / "semana-22" / "resultados" / "matriz.md"

FUENTE = {"url": "https://learn.microsoft.com/azure/x", "leido": "2026-12-23", "cita": "Cached tokens are billed at 0.10"}
BUENA = {
    "id": "prompt-caching", "capa": "models", "capacidad": "Prompt caching",
    "aws": {"mecanismo": "Cache points in the Converse call", "uso": "used", "resultado": "Cost fell to 0.49 USD over 1,815 calls",
            "marca": "measured", "evidencia": ["semana-20/resultados/cache.md"],
            "decision": ["semana-19/arquitectura/adr/0014-prompt-caching.md"], "fuentes": []},
    "azure": {"equivalente": "Prompt caching in Foundry", "marca": "documented", "estado": "GA", "evidencia": [],
              "fuentes": [FUENTE], "brecha": {"sin_equivalente": None, "distinto": None, "costo": "A cached token costs 0.10"}},
    "gcp": {"equivalente": "Prompt caching for Claude", "marca": "measured", "estado": "GA",
            "evidencia": ["semana-12/resultados/r.csv"],
            "fuentes": [{**FUENTE, "url": "https://docs.cloud.google.com/x"}],
            "brecha": {"sin_equivalente": None, "distinto": "The cache lives 5 minutes", "costo": None}},
}


@pytest.fixture
def repo(tmp_path):
    """A repository with the evidence that the good row names, and a price list."""
    for ruta, texto in {"semana-20/resultados/cache.md": "cost 0.49 USD, 1815 calls",
                        "semana-19/arquitectura/adr/0014-prompt-caching.md": "# ADR 0014",
                        "semana-12/resultados/r.csv": "cache,5", "semana-12/README.md": "run in 5 s",
                        "semana-22/resultados/precios.json": json.dumps(
                            [{"nube": "Azure", "valor": 0.375, "gratis": None, "cita": "$0.375"},
                             {"nube": "Azure", "valor": 0.000026, "gratis": None, "cita": "retailPrice"}])}.items():
        (tmp_path / ruta).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / ruta).write_text(texto, encoding="utf-8")
    return tmp_path


def cambiada(ruta: str, valor) -> dict:
    """The good row with one value changed; the path is written as `azure.brecha.costo`."""
    fila = copy.deepcopy(BUENA)
    *padres, ultima = ruta.split(".")
    nodo = fila
    for p in padres:
        nodo = nodo[int(p)] if p.isdigit() else nodo[p]
    nodo[ultima] = valor
    return fila


# --- One row -----------------------------------------------------------------------------------------------------

def test_una_fila_respaldada_no_tiene_defectos(repo):
    assert M.defectos(BUENA, repo) == []
    assert M.defectos(cambiada("azure.fuentes.0.leido", "2026-12-22"), repo) == []   # the week's first day


@pytest.mark.parametrize("ruta, valor, donde", [
    ("aws.marca", "probably", "aws.marca"),
    ("aws.uso", "maybe", "aws.uso"),
    ("capacidad", " ", "capacidad"),
    ("azure.estado", "beta", "azure.estado"),
    ("azure.fuentes", [], "azure"),                                             # no source
    ("azure.fuentes.0.cita", "", "azure.fuentes.0.cita"),
    ("azure.fuentes.0.leido", "yesterday", "azure.fuentes.0.leido"),
    ("azure.fuentes.0.leido", "2026-12-21", "azure.fuentes.0.leido"),            # before the week started
    ("azure.fuentes.0.leido", "2026-13-01", "azure.fuentes.0.leido"),
    ("aws.evidencia", [], "aws"),                                               # measured, and no evidence file
    ("gcp.evidencia", [], "gcp"),
    ("gcp.fuentes", [], "gcp"),                                                 # measured, and no official page
    ("azure.equivalente", None, "azure"),                                       # documented, and no service
    ("azure.marca", "not offered", "azure"),                                    # not offered, and yet a service
    ("azure.sobra", "x", "azure"),
])
def test_una_fila_incompleta_se_rechaza(repo, ruta, valor, donde):
    assert [d.split(":")[0] for d in M.defectos(cambiada(ruta, valor), repo)] == [donde]


@pytest.mark.parametrize("url", [
    "http://learn.microsoft.com/azure/x",
    "https://learn.microsoft.com.example.test/azure/x",
    "https://user:@learn.microsoft.com/azure/x",
    "https://learn.microsoft.com:8443/azure/x",
    "https://docs.cloud.google.com/x",                                          # official, of another cloud
    "https://learn.microsoft.com/a)[b](https://example.test",                   # closes the Markdown link
    "javascript:alert(1)",
])
def test_un_enlace_que_no_es_de_la_nube_se_rechaza(repo, url):
    assert [d.split(":")[0] for d in M.defectos(cambiada("azure.fuentes.0.url", url), repo)] == ["azure.fuentes.0.url"]


@pytest.mark.parametrize("texto", ["a | b", "<img src=x>", "[x](https://example.test)", "two\nlines", "two\rlines", "![x]",
                                   "see https://example.test/login", "see www.example.test"])   # GitHub links both
@pytest.mark.parametrize("campo", ["capacidad", "aws.mecanismo", "aws.resultado", "azure.equivalente", "gcp.brecha.distinto"])
def test_un_texto_con_marcas_se_rechaza(repo, campo, texto):
    assert [d.split(":")[0] for d in M.defectos(cambiada(campo, texto), repo)] == [campo]


@pytest.mark.parametrize("campo, ruta", [
    ("aws.evidencia", "semana-20/resultados/no_existe.md"),
    ("aws.evidencia", "../fuera.md"),
    ("aws.evidencia", "/etc/hosts"),
    ("aws.evidencia", "semana-20/resultados"),                                  # a folder is not evidence
    ("aws.evidencia", "semana-19/arquitectura/adr/0014-prompt-caching.md"),     # a decision is not a measurement
    ("aws.decision", "semana-19/arquitectura/adr/9999.md"),
    ("gcp.evidencia", "semana-20/resultados/cache.md"),                         # measured, but on AWS
])
def test_una_evidencia_que_no_respalda_se_rechaza(repo, campo, ruta):
    (repo.parent / "fuera.md").write_text("0.49 1815 5", encoding="utf-8")
    defectos = M.defectos(cambiada(campo, [ruta]), repo)
    assert defectos and defectos[0] == f"{campo}: {ruta}"


@pytest.mark.parametrize("ruta, valor, cifra", [
    ("aws.resultado", "Cost fell to 0.48 USD", "0.48"),
    ("azure.brecha.costo", "It costs 0.11", "0.11"),
    ("azure.equivalente", "Caching with a minimum of 4,096 tokens", "4096"),
    ("gcp.brecha.costo", "It costs 0.375", "0.375"),                            # Azure's price, not Google Cloud's
])
def test_una_cifra_sin_respaldo_se_rechaza(repo, ruta, valor, cifra):
    assert M.defectos(cambiada(ruta, valor), repo) == [f"{ruta}: figure without a source: {cifra}"]


def test_una_cifra_se_respalda_con_la_lista_de_precios_de_su_nube(repo):
    assert M.defectos(cambiada("azure.brecha.costo", "It costs 0.375 per 1,815 calls"), repo) == []
    assert M.defectos(cambiada("azure.brecha.costo", "It costs 0.000026"), repo) == []    # Python writes it 2.6e-05


def test_el_readme_de_la_semana_es_un_registro_de_lo_medido(repo):
    assert M.defectos(cambiada("gcp.evidencia", ["semana-12/README.md"]), repo) == []


def test_lo_que_no_se_ofrece_lleva_fuente_y_ningun_servicio(repo):
    fila = cambiada("azure.marca", "not offered")
    fila["azure"].update(equivalente=None, estado=None)
    assert M.defectos(fila, repo) == []
    fila["azure"]["fuentes"] = []
    assert [d.split(":")[0] for d in M.defectos(fila, repo)] == ["azure"]


def test_lo_documentado_de_aws_tambien_lleva_fuente(repo):
    fila = cambiada("aws.marca", "documented")
    fila["aws"].update(evidencia=[], resultado="Not measured")
    assert M.defectos(fila, repo) == ["aws: documented, without a source"]
    fila["aws"]["fuentes"] = [{**FUENTE, "url": "https://docs.aws.amazon.com/x"}]
    fila["azure"]["brecha"]["costo"] = None
    assert M.defectos(fila, repo) == []


def test_lo_documentado_puede_citar_el_archivo_que_dice_que_no_se_midio(repo):
    """AWS refused week 20's batch job: a file records it, and nothing was measured."""
    fila = cambiada("aws.marca", "documented")
    fila["aws"]["fuentes"] = [{**FUENTE, "url": "https://docs.aws.amazon.com/x"}]
    assert M.defectos(fila, repo) == []


# --- The whole matrix --------------------------------------------------------------------------------------------

def test_falta_o_sobra_una_fila(repo):
    filas = [BUENA, {**BUENA, "id": "another"}, BUENA]
    defectos = M.defectos_de_la_matriz(filas, repo)
    assert "missing: model-hosting" in defectos and "unknown: models/another" in defectos
    assert "repeated: prompt-caching" in defectos


def test_las_filas_van_en_el_orden_del_plan(repo):
    filas = [{**BUENA, "id": i, "capa": capa} for capa, (_, ids) in M.CAPAS.items() for i in ids]
    assert M.defectos_de_la_matriz(filas, repo) == []
    assert M.defectos_de_la_matriz(filas[::-1], repo) == ["order: the rows are not in the plan's order"]


def test_un_defecto_de_una_fila_lleva_su_id(repo):
    filas = [{**BUENA, "id": i, "capa": capa} for capa, (_, ids) in M.CAPAS.items() for i in ids]
    filas[0] = {**filas[0], "capacidad": ""}
    (defecto,) = M.defectos_de_la_matriz(filas, repo)
    assert defecto.startswith("model-hosting: capacidad")


# --- What the reader sees ----------------------------------------------------------------------------------------

def test_la_tabla_muestra_la_marca_la_evidencia_y_las_fuentes():
    texto = M.tablas([BUENA])
    assert "### Models" in texto and '<a id="prompt-caching"></a>' in texto and "### Agents" not in texto
    assert "**Measured:** Cost fell to 0.49 USD over 1,815 calls" in texto
    assert "[week 20, cache.md](../../semana-20/resultados/cache.md)" in texto
    assert "[ADR 0014](../../semana-19/arquitectura/adr/0014-prompt-caching.md)" in texto
    assert "**Documented**, GA" in texto and "[1](https://learn.microsoft.com/azure/x), read 2026-12-23" in texto
    assert "*Costs differently:* A cached token costs 0.10" in texto and "None" not in texto


def test_lo_que_no_se_ofrece_se_dice():
    fila = cambiada("azure.marca", "not offered")
    fila["azure"].update(equivalente=None, estado=None)
    assert "**Not offered**" in M.tablas([fila]) and "None" not in M.tablas([fila])


def test_una_fila_sin_brechas_lo_dice():
    fila = cambiada("azure.brecha.costo", None)
    assert "| Prompt caching | No gap found. | *Behaves differently:* The cache lives 5 minutes |" in M.tablas([fila])


def test_el_resumen_cuenta_las_marcas_por_nube():
    texto = M.resumen([BUENA, cambiada("gcp.marca", "documented")])
    assert "| AWS | 2 | 0 | 0 |" in texto and "| Azure | 0 | 2 | 0 |" in texto and "| Google Cloud | 1 | 1 | 0 |" in texto


@pytest.fixture
def completa(repo):
    """The repository with a full matrix and a document whose generated block is still empty."""
    filas = [{**BUENA, "id": i, "capa": capa} for capa, (_, ids) in M.CAPAS.items() for i in ids]
    (repo / "semana-22/resultados/matriz.json").write_text(json.dumps(filas), encoding="utf-8")
    (repo / "semana-22/resultados/matriz.md").write_text(f"# Title\n\n{M.INICIO}\n{M.FIN}\n\nAfter\n", encoding="utf-8")
    return repo


def test_escribir_deja_el_documento_al_dia_y_repetirlo_no_cambia_nada(completa, capsys):
    md = completa / "semana-22/resultados/matriz.md"
    antes = md.read_text(encoding="utf-8")
    assert M.main([], completa) == 1 and "out of date" in capsys.readouterr().out
    assert md.read_text(encoding="utf-8") == antes                 # a check does not write
    assert M.main(["--escribir"], completa) == 0
    primera = md.read_text(encoding="utf-8")
    assert primera.startswith("# Title\n") and primera.endswith("\nAfter\n") and "### Delivery" in primera
    assert M.main([], completa) == 0 and M.main(["--write"], completa) == 0
    assert md.read_text(encoding="utf-8") == primera


def test_una_matriz_con_defectos_no_se_escribe(completa, capsys):
    md, datos = completa / "semana-22/resultados/matriz.md", completa / "semana-22/resultados/matriz.json"
    antes = md.read_text(encoding="utf-8")
    datos.write_text(json.dumps(json.loads(datos.read_text(encoding="utf-8"))[1:]), encoding="utf-8")
    assert M.main(["--escribir"], completa) == 1
    assert "missing: model-hosting" in capsys.readouterr().out and md.read_text(encoding="utf-8") == antes


@pytest.mark.parametrize("documento", ["# Title\n", M.INICIO, M.FIN, M.INICIO + M.FIN + M.FIN])
def test_un_documento_sin_las_marcas_del_bloque_falla(completa, documento):
    (completa / "semana-22/resultados/matriz.md").write_text(documento, encoding="utf-8")
    with pytest.raises(ValueError, match="rows:begin"):
        M.main(["--escribir"], completa)


# --- The real matrix ---------------------------------------------------------------------------------------------

def test_la_matriz_no_tiene_defectos_y_el_documento_esta_al_dia(capsys):
    assert M.main([]) == 0, capsys.readouterr().out


def test_la_guia_da_tres_brechas_por_situacion_y_cada_una_es_de_una_fila():
    """The decision guide is written by hand: each situation names exactly three gaps, each linked to a row that has a
    gap on that cloud."""
    filas = {f["id"]: f for f in json.loads(M.ruta_datos(RAIZ).read_text(encoding="utf-8"))}
    guia = MD.read_text(encoding="utf-8").split("\n## Decision guide", 1)[1].split("\n## ", 1)[0]
    for titulo, nubes in {"You are on Azure": ["azure"], "You are on Google Cloud": ["gcp"],
                          "You are on more than one cloud": ["azure", "gcp"]}.items():
        seccion = guia.split(f"\n### {titulo}\n", 1)[1].split("\n### ", 1)[0]
        brechas = re.findall(r"^\d\. .*?\]\(#([\w-]+)\)", seccion.split("biggest gaps", 1)[1], re.M | re.S)
        assert len(brechas) == 3, titulo
        for i in brechas:
            assert any(filas[i][n]["brecha"][k] for n in nubes for k in filas[i][n]["brecha"]), f"{titulo}: {i}"
