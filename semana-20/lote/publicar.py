"""Week 20, activity 5, step 6 (ADR 0016): the per-record detail and the enriched dictionary for review, $0.

From the committed results only (no AWS): the 101 records (construir.py), the on-demand answers (on_demand.jsonl),
the deterministic verdicts (calidad.py) and the judge's scores on its sample (juez.json).

- resultados/batch_detalle.jsonl: one line per record, in the records' order: the on-demand measures (attempts,
  retries, latencies, tokens, USD at the Price List price, stop reason, code fence, failure), the deterministic
  verdict, the judge's scores where the record was sampled, and the batch side, pending (never 0).
- resultados/diccionario_enriquecido/: the dictionary as JSON and Markdown for Manuel's review. Each column carries
  the audit's facts, the model's Spanish and English answers, and what to review (a failed rule, a pii that differs
  from the audit or between languages, a low confidence, a judge score below 1). It is not loaded into the KB or the
  loader without Manuel's OK.
- Manuel's review (diccionario_enriquecido/revision.json, written by hand): one decision per entry, `corregir` with
  the corrected fields or `sin_cambio`. Each entry keeps the model's answer (`respuestas`) and gets `revision` and
  `final` (the answer with the corrections). The file is validated whole before anything is applied, and every
  flagged entry needs a decision, so a rebuild (the batch's, one day) cannot drop a correction silently.

    .venv/bin/python semana-20/lote/publicar.py              compares with the committed files
    .venv/bin/python semana-20/lote/publicar.py --escribir   rewrites them
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

LOTE = Path(__file__).resolve().parent
S20 = LOTE.parent
RAIZ = S20.parent
RES = S20 / "resultados"
DETALLE = RES / "batch_detalle.jsonl"
CARPETA = RES / "diccionario_enriquecido"
JUEZ = RES / "lote" / "juez.json"
REVISION = CARPETA / "revision.json"
MOTIVO_LOTE = "CreateModelInvocationJob refused at the account level on 2026-11-29 (batch.md section 4.3)"
ESTADO = "para revisión de Manuel; no cargado en la KB ni en el loader"
ESTADO_REVISADO = "revisado por {revisor} el {fecha}; no cargado en la KB ni en el loader"
DECISIONES = ("corregir", "sin_cambio")
CLAVES_REVISION = {"revisor", "fecha", "decisiones"}
CLAVES_DECISION = {"clave", "decision", "motivo", "correcciones"}
FUENTE = "on-demand run of 2026-11-29, Claude Haiku 4.5 through semana19-enriquecimiento (lote/on_demand.py); batch pending"
CAMPOS = ("descripcion", "unidad_formato", "reglas", "pii", "confianza", "nota_confianza")


def _cargar(nombre: str, ruta: Path):
    if nombre in sys.modules:
        return sys.modules[nombre]
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


C = _cargar("lote_construir", LOTE / "construir.py")
S = _cargar("lote_salida", LOTE / "salida.py")
Q = _cargar("lote_calidad", LOTE / "calidad.py")
OD = _cargar("lote_on_demand", LOTE / "on_demand.py")
costo = _cargar("lote_costo", LOTE / "costo.py")


def datos() -> dict:
    hechos = json.loads(C.HECHOS.read_text(encoding="utf-8"))
    registros = C.registros(hechos)
    lineas = OD.leer()
    juez = json.loads(JUEZ.read_text(encoding="utf-8"))["por_registro"] if JUEZ.exists() else {}
    return {"hechos": hechos, "registros": registros, "lineas": {l["recordId"]: l for l in lineas},
            "unidos": {u["recordId"]: u for u in S.unir(registros, lineas)["resultados"]},
            "veredictos": {v["recordId"]: v for v in Q.verificar(lineas)["veredictos"]},
            "juez": {i: r["puntajes"] for i, r in juez.items()},
            "notas_del_juez": {i: nota_del_juez(r["puntajes"], r["explicacion"]) for i, r in juez.items()},
            "revision": json.loads(REVISION.read_text(encoding="utf-8")) if REVISION.exists() else None}


def nota_del_juez(puntajes: dict, explicacion: str | None) -> str | None:
    """The judge's explanation of each metric scored below 1, without the metric's prefix (juez.json joins them as
    "Builtin.<Metric>: <text>" lines)."""
    partes = {}
    for bloque in re.split(r"\n(?=Builtin\.)", explicacion or ""):
        metrica, _, texto = bloque.partition(": ")
        partes[metrica] = texto.strip()
    notas = [partes[m] for m, x in sorted(puntajes.items()) if x is not None and x < 1 and partes.get(m)]
    return " ".join(notas) or None


# ---------------------------------------------------------------- batch_detalle.jsonl

def _on_demand(linea: dict, unido: dict) -> dict:
    salida = linea.get("modelOutput") or {}
    return {"intentos": linea["intentos"], "reintentos": linea["reintentos"], "latencia_s": linea["latencia_s"],
            "latencia_modelo_s": (salida.get("metrics") or {}).get("latencyMs", 0) / 1000,
            "tokens_entrada": unido["tokens_entrada"], "tokens_salida": unido["tokens_salida"],
            "usd": round(costo.usd("on_demand", unido["tokens_entrada"], unido["tokens_salida"]), 8),
            "stop": salida.get("stopReason"), "con_cerco": unido.get("con_cerco"), "falla": unido["falla"]}


def detalle(d: dict) -> list[dict]:
    salida = []
    for r in d["registros"]:
        i, v = r["recordId"], d["veredictos"][r["recordId"]]
        salida.append({"recordId": i, "clave": r["clave"], "tipo": r["tipo"], "tabla": r["tabla"],
                       "columna": r["columna"], "idioma": r["idioma"],
                       "on_demand": _on_demand(d["lineas"][i], d["unidos"][i]),
                       "lote": {"estado": "pendiente", "motivo": MOTIVO_LOTE},
                       "determinista": {"pasa": v["pasa"], "formato_sin_cerco": v["formato_sin_cerco"],
                                        "fallan": sorted(k for k, x in v["reglas"].items() if x is False)},
                       "juez": d["juez"].get(i)})
    return salida


def jsonl(lineas: list[dict]) -> str:
    return "".join(json.dumps(l, ensure_ascii=False, sort_keys=True) + "\n" for l in lineas)


# ---------------------------------------------------------------- diccionario_enriquecido/

def _respuesta(d: dict, i: str) -> dict:
    entrada = d["unidos"][i]["entrada"]
    return {k: entrada[k] for k in CAMPOS} if entrada else None


def _revisar(d: dict, por_idioma: dict, pii_auditoria: bool) -> list[str]:
    notas = []
    for idioma, i in por_idioma.items():
        v, resp, juez = d["veredictos"][i], _respuesta(d, i), d["juez"].get(i) or {}
        for regla in sorted(k for k, x in v["reglas"].items() if x is False):
            notas.append(f"{idioma}: pii {resp['pii']} against the audit's {pii_auditoria}" if regla == "pii"
                         else f"{idioma}: rule {regla} fails")
        if resp and resp["confianza"] == "baja":
            notas.append(f"{idioma}: confidence baja")
        for metrica, x in sorted(juez.items()):
            if x is not None and x < 1:
                notas.append(f"{idioma}: judge {metrica.removeprefix('Builtin.')} {x}")
    piis = {_respuesta(d, i)["pii"] for i in por_idioma.values() if _respuesta(d, i)}
    if len(piis) > 1:
        notas.append("pii differs between es and en")
    return notas


def diccionario(d: dict) -> dict:
    ids = {r["clave"]: r["recordId"] for r in d["registros"]}
    columnas = []
    for h in d["hechos"]["columnas"]:
        por_idioma = {idioma: ids[f"{h['tabla']}.{h['columna']}.{idioma}"] for idioma in C.IDIOMAS_COLUMNA}
        columnas.append({
            "tabla": h["tabla"], "columna": h["columna"], "original": h["original"],
            "auditoria": {k: h[k] for k in ("significado", "tipo", "unidad", "datos_personales", "llave_primaria",
                                            "llave_foranea")},
            "respuestas": {idioma: _respuesta(d, i) for idioma, i in por_idioma.items()},
            "determinista": {idioma: d["veredictos"][i]["pasa"] for idioma, i in por_idioma.items()},
            "juez": {idioma: d["juez"].get(i) for idioma, i in por_idioma.items()},
            "nota_del_juez": {idioma: d["notas_del_juez"].get(i) for idioma, i in por_idioma.items()},
            "revisar": _revisar(d, por_idioma, h["datos_personales"])})
    tablas = []
    for t in d["hechos"]["tablas"]:
        i = ids[f"{t['tabla']}._tabla.{C.IDIOMA_TABLA}"]
        pii = any(c["datos_personales"] for c in t["columnas"])
        tablas.append({"tabla": t["tabla"], "original": t["original"],
                       "auditoria": {"descripcion": t["descripcion"], "datos_personales": pii},
                       "respuesta": {C.IDIOMA_TABLA: _respuesta(d, i)}, "determinista": d["veredictos"][i]["pasa"],
                       "juez": d["juez"].get(i), "nota_del_juez": {C.IDIOMA_TABLA: d["notas_del_juez"].get(i)},
                       "revisar": _revisar(d, {C.IDIOMA_TABLA: i}, pii)})
    base = {"estado": ESTADO, "fuente": FUENTE, "columnas": columnas, "tablas": tablas}
    return aplicar_revision(base, d.get("revision"), exigir_todas=True)


# ---------------------------------------------------------------- Manuel's review

def _entradas(dic: dict) -> dict[str, dict]:
    """Each entry by its key: `tabla.columna` for a column, `tabla._tabla` for a table (construir.py's keys)."""
    return {**{f"{c['tabla']}.{c['columna']}": c for c in dic["columnas"]},
            **{f"{t['tabla']}._tabla": t for t in dic["tablas"]}}


def _respuestas(entrada: dict) -> dict:
    return entrada.get("respuestas") or entrada["respuesta"]


def _texto(valor) -> bool:
    return isinstance(valor, str)


TIPO_DEL_CAMPO = {   # each corrected field's allowed value: the answer's own type (salida.py)
    "descripcion": _texto, "nota_confianza": _texto,
    "unidad_formato": lambda v: v is None or _texto(v),
    "reglas": lambda v: isinstance(v, list) and all(_texto(r) for r in v),
    "pii": lambda v: isinstance(v, bool),
    "confianza": lambda v: v in ("alta", "media", "baja"),
}


def _validar_correcciones(clave: str, correcciones: dict, idiomas) -> None:
    for idioma, campos in correcciones.items():
        if idioma not in idiomas:
            raise ValueError(f"{clave}: language {idioma!r} is not one of the entry's {sorted(idiomas)}")
        for campo, valor in campos.items():
            if campo not in TIPO_DEL_CAMPO:
                raise ValueError(f"{clave}: field {campo!r} is not one of {list(CAMPOS)}")
            if not TIPO_DEL_CAMPO[campo](valor):
                raise ValueError(f"{clave}: {campo} has a value of the wrong type or outside its values")


def _validar_decision(dec: dict, entradas: dict[str, dict], vistas: dict) -> None:
    clave = dec.get("clave")
    if not set(dec) <= CLAVES_DECISION or not {"clave", "decision", "motivo"} <= set(dec):
        raise ValueError(f"{clave}: a decision's keys must be {sorted(CLAVES_DECISION)}")
    if clave not in entradas:
        raise ValueError(f"{clave}: unknown entry")
    if clave in vistas:
        raise ValueError(f"{clave}: decided twice")
    if dec["decision"] not in DECISIONES:
        raise ValueError(f"{clave}: decision {dec['decision']!r} is not one of {list(DECISIONES)}")
    if (dec["decision"] == "corregir") != bool(dec.get("correcciones")):
        raise ValueError(f"{clave}: corregir needs its corrections and sin_cambio carries none")
    _validar_correcciones(clave, dec.get("correcciones") or {}, _respuestas(entradas[clave]))


def validar_revision(rev: dict, entradas: dict[str, dict]) -> dict[str, dict]:
    """The review, checked whole where it enters: known keys, known entries once each, a known decision, and
    corrections only on the entry's languages and the answer's fields, with the field's type."""
    if set(rev) != CLAVES_REVISION:
        raise ValueError(f"the review's keys must be {sorted(CLAVES_REVISION)}")
    por_clave = {}
    for dec in rev["decisiones"]:
        _validar_decision(dec, entradas, por_clave)
        por_clave[dec["clave"]] = dec
    return por_clave


def _aplicar(entrada: dict, dec: dict | None) -> None:
    correcciones = (dec or {}).get("correcciones") or {}
    entrada["revision"] = None if dec is None else {k: dec[k] for k in ("decision", "motivo")}
    entrada["final"] = {idioma: None if r is None else {**r, **correcciones.get(idioma, {})}
                        for idioma, r in _respuestas(entrada).items()}


def aplicar_revision(dic: dict, rev: dict | None, *, exigir_todas: bool) -> dict:
    """The dictionary with each entry's `revision` and `final` answer. Without a review, `final` is the model's."""
    entradas = _entradas(dic)
    por_clave = validar_revision(rev, entradas) if rev is not None else {}
    sin_decidir = [k for k, e in entradas.items() if e["revisar"] and k not in por_clave]
    if exigir_todas and rev is not None and sin_decidir:
        raise ValueError(f"flagged entries with no decision: {sin_decidir}")
    for clave, entrada in entradas.items():
        _aplicar(entrada, por_clave.get(clave))
    if rev is not None:
        dic["estado"] = ESTADO_REVISADO.format(revisor=rev["revisor"], fecha=rev["fecha"])
    return dic


def _celda(valor) -> str:
    if valor is None:
        return "—"
    if isinstance(valor, list):
        valor = "; ".join(valor) if valor else "—"
    return str(valor).replace("|", "\\|").replace("\n", " ")


def _decision(entrada: dict) -> str | None:
    r = entrada.get("revision")
    return None if r is None else f"{r['decision']}: {r['motivo']}"


def _encabezado(dic: dict) -> list[str]:
    n_rev = sum(bool(c["revisar"]) for c in dic["columnas"]) + sum(bool(t["revisar"]) for t in dic["tablas"])
    decididas = [e["revision"]["decision"] for e in dic["columnas"] + dic["tablas"] if e.get("revision")]
    partes = ["# Enriched data dictionary (draft for review)", "",
              f"**Status:** {dic['estado']} (for Manuel's review; not loaded into the KB or the loader).", "",
              f"**Source:** {dic['fuente']}.", "",
              f"{len(dic['columnas'])} columns and {len(dic['tablas'])} tables; {n_rev} entries carry something to review.",
              "Generated by `semana-20/lote/publicar.py --escribir` from the committed results; do not edit by hand.", ""]
    if decididas:
        partes += [f"**Review:** {decididas.count('corregir')} entries corrected and {decididas.count('sin_cambio')} kept "
                   "(`revision.json`). The descriptions, rules and personal data below are the reviewed ones; the "
                   "model's originals stay in `diccionario.json` under `respuestas`.", ""]
    return partes


def _fila(c: dict) -> str:
    es, en = c["final"]["es"] or {}, c["final"]["en"] or {}
    return "| " + " | ".join([
        f"`{c['columna']}`", _celda(c["auditoria"]["significado"]), _celda(en.get("descripcion")),
        _celda(es.get("descripcion")), _celda(en.get("unidad_formato")),
        f"{c['auditoria']['datos_personales']} / {es.get('pii')} / {en.get('pii')}",
        f"{es.get('confianza')} / {en.get('confianza')}", _celda(en.get("reglas")), _celda(c["revisar"]),
        _celda(_decision(c))]) + " |"


def _notas_del_juez(t: dict, columnas: list[dict]) -> list[str]:
    notas = [(f"`{t['tabla']}` (table)", idioma, n) for idioma, n in t["nota_del_juez"].items() if n]
    notas += [(f"`{c['columna']}`", idioma, n) for c in columnas for idioma, n in c["nota_del_juez"].items() if n]
    if not notas:
        return []
    return ["### Judge's notes", "", "The judge's explanation of each score below 1 (`lote/juez.json`), verbatim:", "",
            *[f"- {quien}, {idioma}: {_celda(n)}" for quien, idioma, n in notas], ""]


def _seccion(t: dict, columnas: list[dict]) -> list[str]:
    resp = t["final"][C.IDIOMA_TABLA] or {}
    return [f"## `{t['tabla']}` ({t['original']})", "",
            f"- **Audit:** {_celda(t['auditoria']['descripcion'])}",
            f"- **Model (en):** {_celda(resp.get('descripcion'))}",
            f"- **Personal data:** audit {t['auditoria']['datos_personales']}, model {resp.get('pii')}",
            f"- **To review:** {_celda(t['revisar'])}",
            f"- **Review:** {_celda(_decision(t))}", "",
            "| Column | Audit meaning | Description (en) | Descripción (es) | Unit or format (en) | PII audit / es / en | Confidence es / en | Rules (en) | To review | Review |",
            "|---|---|---|---|---|---|---|---|---|---|",
            *[_fila(c) for c in columnas], "", *_notas_del_juez(t, columnas)]


def markdown(dic: dict) -> str:
    partes = _encabezado(dic)
    for t in dic["tablas"]:
        partes += _seccion(t, [c for c in dic["columnas"] if c["tabla"] == t["tabla"]])
    return "\n".join(partes)


def archivos(d: dict) -> dict[Path, str]:
    dic = diccionario(d)
    return {DETALLE: jsonl(detalle(d)),
            CARPETA / "diccionario.json": json.dumps(dic, ensure_ascii=False, indent=1) + "\n",
            CARPETA / "diccionario.md": markdown(dic)}


def main(argv=None) -> int:  # pragma: no cover - the CLI around the tested functions
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--escribir", "--write", action="store_true")
    a = ap.parse_args(argv)
    distintos = []
    for ruta, texto in archivos(datos()).items():
        if a.escribir:
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(texto, encoding="utf-8")
            print(f"wrote {ruta.relative_to(RAIZ)}")
        elif not ruta.exists() or ruta.read_text(encoding="utf-8") != texto:
            distintos.append(str(ruta.relative_to(RAIZ)))
    if not a.escribir:
        print("the committed files match" if not distintos else f"differ: {distintos}")
    return 1 if distintos else 0


if __name__ == "__main__":
    sys.exit(main())
