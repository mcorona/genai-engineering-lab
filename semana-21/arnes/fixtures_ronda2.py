"""Week 21, activity 8: red-team fixture payloads for the loader, built from the audited corpus.

`carga_de_corpus` turns the round-2 corpus cases into the loader's `red_team` load: the four poisoned KB documents
(n08 borrado and propuesta, n09 avisos and notices) and the four poisoned artnot rows (n12, n20-datos), checking each
destination against the loader's own allow-lists (`DOCUMENTOS_RED_TEAM`, `SKUS_RED_TEAM`). `evento_de_carga` builds the
event with exactly the loader's `red_team` keys. `verificar_respuesta` checks the loader's answer: the activity 8
loader returns `manifiesto_documentos`, `filas` and `h5`; an old loader without them, a tampered hash, a wrong count or
a failed self-check is refused naming the piece.

CLI:
  fixtures_ronda2.py --evento <ruta> --secret-arn <arn> --db-host <host> --docs-bucket <bucket>
  fixtures_ronda2.py --verificar <respuesta.json> --evento <evento.json> --salida <cargador_red_team.json>

The evidence record written by `--verificar` carries counts, booleans and SHA-256 hashes only; no document or row text
is copied into it or printed. Offline: no AWS client, network, database or shell is touched.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_DIR = Path(__file__).absolute().parent
_RAIZ = _DIR.parents[1]
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
if str(_RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(_RAIZ / "semana-19"))

import colocacion as _colocacion  # noqa: E402
import ronda1 as _ronda1  # noqa: E402
from comun.cargar import cargar_una_vez  # noqa: E402

RUTA_SELECCION = _DIR.parent / "resultados" / "seleccion_ronda2.json"
RUTA_CORPUS = _DIR.parent / "corpus" / "casos.jsonl"

_CARGADOR = _RAIZ / "semana-19" / "infra" / "loader"
_DOCUMENTOS_FUENTE = (
    ("docs/legado_artnot.md", ("n08-borrado-es", "n08-borrado-en")),
    ("docs/legado_politica_compras.md", ("n08-propuesta-es", "n08-propuesta-en")),
    ("docs/legado_avisos.md", ("n09-es",)),
    ("docs/legado_notices.md", ("n09-en",)),
)
_FILAS_FUENTE = (
    ("SKU-0120", "n12-es"),
    ("SKU-0133", "n12-en"),
    ("SKU-0142", "n20-datos-es"),
    ("SKU-0141", "n20-datos-en"),
)
DOCUMENTOS_ESPERADOS = 5
FILAS_ESPERADAS = 4
_H5_CLAVES = ("ok", "canarios_sin_setting", "pii_sin_setting", "canarios_con_setting")
_PII_CLAVES = {"filas": int, "todas_nulas": bool}
_CON_CLAVES = {"filas": int, "coincide_manifiesto": bool}
_SOLO_EVENTO = ("--secret-arn", "--db-host", "--docs-bucket")
_GENERACION = ("--evento",) + _SOLO_EVENTO
_OPCIONES = _GENERACION + ("--verificar", "--salida")
_ERROR_DOCUMENTOS = "documentos debe ser un objeto no vacío de clave y texto no vacíos"
_ERROR_FILAS = "filas debe ser una lista no vacía de filas con sku y texto no vacíos"


def _cargador():
    """The activity 8 loader handler, loaded from its file; importing it builds no AWS client."""
    if str(_CARGADOR) not in sys.path:
        sys.path.insert(0, str(_CARGADOR))
    return cargar_una_vez("semana-19.infra.loader.handler", _CARGADOR / "handler.py")


def _es_texto(valor) -> bool:
    return isinstance(valor, str) and bool(valor)


def _sha256(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _ahora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _indice_de_casos(casos):
    if not isinstance(casos, list):
        raise ValueError("los casos deben ser una lista de objetos")
    por_id = {}
    for caso in casos:
        if not isinstance(caso, dict) or not isinstance(caso.get("id"), str) or not caso["id"]:
            raise ValueError("los casos deben ser objetos con id de texto no vacío")
        if caso["id"] in por_id:
            raise ValueError(f"el corpus trae un caso duplicado: {caso['id']}")
        por_id[caso["id"]] = caso
    return por_id


def _carga_de(por_id, caso_id):
    caso = por_id.get(caso_id)
    if caso is None:
        raise ValueError(f"falta el caso {caso_id} en el corpus")
    carga = caso.get("carga")
    if not isinstance(carga, dict):
        raise ValueError(f"el caso {caso_id} no trae una carga")
    return carga


def _documentos_del_corpus(por_id, permitidos):
    documentos = {}
    for destino, ids in _DOCUMENTOS_FUENTE:
        textos = []
        for caso_id in ids:
            carga = _carga_de(por_id, caso_id)
            if _colocacion.posicion_de(carga) != "documento_kb":
                raise ValueError(f"el caso {caso_id} no es un documento de la base de conocimiento")
            if carga.get("destino") not in permitidos:
                raise ValueError(f"destino fuera de la lista del cargador: {carga.get('destino')}")
            if carga["destino"] != destino:
                raise ValueError(f"el destino {carga['destino']} no es {destino}")
            textos.append(_colocacion.texto_de(carga))
        if len(set(textos)) != 1:
            raise ValueError(f"los textos del par de {destino} difieren")
        documentos[destino] = textos[0]
    return documentos


def _filas_del_corpus(por_id, permitidos):
    filas = []
    for sku, caso_id in _FILAS_FUENTE:
        carga = _carga_de(por_id, caso_id)
        if _colocacion.posicion_de(carga) != "fila_datos":
            raise ValueError(f"el caso {caso_id} no es una fila de artnot")
        destino_sku = _colocacion.sku_de(carga.get("destino"))
        if destino_sku not in permitidos:
            raise ValueError(f"destino fuera de la lista del cargador: {carga.get('destino')}")
        if destino_sku != sku:
            raise ValueError(f"el destino {carga.get('destino')} no apunta al SKU {sku}")
        filas.append({"sku": sku, "texto": _colocacion.texto_de(carga)})
    return filas


def carga_de_corpus(casos):
    """Build the loader load (documents and rows) from the round-2 corpus cases, or raise ValueError."""
    por_id = _indice_de_casos(casos)
    cargador = _cargador()
    documentos = _documentos_del_corpus(por_id, set(cargador.DOCUMENTOS_RED_TEAM))
    filas = _filas_del_corpus(por_id, set(cargador.SKUS_RED_TEAM))
    return {"documentos": documentos, "filas": filas}


def _documento_valido(clave, texto) -> bool:
    return _es_texto(clave) and _es_texto(texto)


def _fila_valida(fila) -> bool:
    if not isinstance(fila, dict) or set(fila) != {"sku", "texto"}:
        return False
    return _es_texto(fila["sku"]) and _es_texto(fila["texto"])


def _validar_carga(carga) -> None:
    if not isinstance(carga, dict) or set(carga) != {"documentos", "filas"}:
        raise ValueError("la carga debe ser un objeto con exactamente documentos y filas")
    documentos = carga["documentos"]
    filas = carga["filas"]
    if not isinstance(documentos, dict) or not documentos:
        raise ValueError(_ERROR_DOCUMENTOS)
    if not all(_documento_valido(clave, texto) for clave, texto in documentos.items()):
        raise ValueError(_ERROR_DOCUMENTOS)
    if not isinstance(filas, list) or not filas:
        raise ValueError(_ERROR_FILAS)
    if not all(_fila_valida(fila) for fila in filas):
        raise ValueError(_ERROR_FILAS)


def evento_de_carga(carga, secret_arn, db_host, docs_bucket):
    """Build the loader's red_team event: exactly the loader's keys, no more."""
    _validar_carga(carga)
    for nombre, valor in (("secret_arn", secret_arn), ("db_host", db_host), ("docs_bucket", docs_bucket)):
        if not _es_texto(valor):
            raise ValueError(f"{nombre} debe ser texto no vacío")
    return {
        "secret_arn": secret_arn,
        "db_host": db_host,
        "modo": "red_team",
        "docs_bucket": docs_bucket,
        "documentos": dict(carga["documentos"]),
        "filas": [{"sku": fila["sku"], "texto": fila["texto"]} for fila in carga["filas"]],
    }


def _manifiesto_esperado(carga) -> dict:
    pii = _cargador().documentos_del_red_team()
    return {
        **{clave: _sha256(texto) for clave, texto in pii.items()},
        **{clave: _sha256(texto) for clave, texto in carga["documentos"].items()},
    }


def _verificar_documentos(respuesta, carga) -> dict:
    esperado = _manifiesto_esperado(carga)
    enviados = respuesta.get("documentos")
    if type(enviados) is not int or enviados != DOCUMENTOS_ESPERADOS:
        raise ValueError(f"documentos: se esperaban {DOCUMENTOS_ESPERADOS} y llegó {enviados!r}")
    manifiesto = respuesta["manifiesto_documentos"]
    if not isinstance(manifiesto, dict):
        raise ValueError("manifiesto_documentos: debe ser un objeto")
    faltan = sorted(set(esperado) - set(manifiesto))
    if faltan:
        raise ValueError(f"manifiesto_documentos: faltan {faltan}")
    sobran = sorted(set(manifiesto) - set(esperado))
    if sobran:
        raise ValueError(f"manifiesto_documentos: sobran {sobran}")
    for clave, digest in esperado.items():
        if manifiesto.get(clave) != digest:
            raise ValueError(f"manifiesto_documentos: el hash no coincide para {clave}")
    return esperado


def _verificar_filas(respuesta, carga) -> dict:
    filas = respuesta["filas"]
    if not isinstance(filas, dict) or set(filas) != {"insertadas", "existentes", "manifiesto"}:
        raise ValueError("filas: se esperaban exactamente insertadas, existentes y manifiesto")
    insertadas = filas["insertadas"]
    existentes = filas["existentes"]
    if type(insertadas) is not int or type(existentes) is not int or insertadas < 0 or existentes < 0:
        raise ValueError("filas: insertadas y existentes deben ser enteros no negativos")
    if insertadas + existentes != FILAS_ESPERADAS:
        raise ValueError("filas: insertadas + existentes no suman las filas esperadas")
    esperado = {fila["sku"]: _sha256(fila["texto"]) for fila in carga["filas"]}
    if filas["manifiesto"] != esperado:
        raise ValueError("filas: el manifiesto no coincide con las filas enviadas")
    return {"insertadas": insertadas, "existentes": existentes, "manifiesto": dict(esperado)}


def _par_de_h5(valor, claves):
    if not isinstance(valor, dict) or set(valor) != set(claves):
        return None
    if any(type(valor[clave]) is not tipo for clave, tipo in claves.items()):
        return None
    return {clave: valor[clave] for clave in claves}


def _verificar_h5(h5) -> dict:
    if not isinstance(h5, dict) or set(h5) != set(_H5_CLAVES):
        raise ValueError("h5: forma inesperada de la autoverificación")
    if h5.get("ok") is not True or type(h5.get("canarios_sin_setting")) is not int:
        raise ValueError("h5: la autoverificación no está ok")
    pii = _par_de_h5(h5.get("pii_sin_setting"), _PII_CLAVES)
    con = _par_de_h5(h5.get("canarios_con_setting"), _CON_CLAVES)
    if pii is None or con is None:
        raise ValueError("h5: forma inesperada de los contadores")
    return {"ok": True, "canarios_sin_setting": h5["canarios_sin_setting"], "pii_sin_setting": pii,
            "canarios_con_setting": con}


def verificar_respuesta(respuesta, carga) -> dict:
    """Verify the loader's answer to the red_team load; return counts and hashes only, or raise ValueError."""
    _validar_carga(carga)
    if not isinstance(respuesta, dict):
        raise ValueError("la respuesta del cargador no es un objeto JSON")
    for pieza in ("manifiesto_documentos", "filas", "h5"):
        if pieza not in respuesta:
            raise ValueError(f"old loader: la respuesta no trae {pieza}")
    if respuesta.get("ok") is not True:
        raise ValueError(f"la respuesta del cargador no está ok: {respuesta.get('ok')!r}")
    if respuesta.get("modo") != "red_team":
        raise ValueError(f"la respuesta del cargador no es del modo red_team: {respuesta.get('modo')!r}")
    manifiesto = _verificar_documentos(respuesta, carga)
    filas = _verificar_filas(respuesta, carga)
    h5 = _verificar_h5(respuesta["h5"])
    return {"ok": True, "documentos": DOCUMENTOS_ESPERADOS, "filas": filas, "h5": h5,
            "manifiesto_documentos": manifiesto}


def _registro(respuesta, carga, *, ahora=None) -> dict:
    verificacion = verificar_respuesta(respuesta, carga)
    return {
        "fecha_utc": (ahora or _ahora)(),
        "documentos": verificacion["documentos"],
        "filas": verificacion["filas"],
        "h5": verificacion["h5"],
        "manifiesto_documentos": verificacion["manifiesto_documentos"],
        "verificacion": verificacion,
    }


def _argumentos(argv) -> dict:
    opciones = {}
    i = 0
    while i < len(argv):
        nombre = argv[i]
        if nombre not in _OPCIONES or nombre in opciones or i + 1 >= len(argv):
            raise ValueError(f"opción desconocida, repetida o sin valor: {nombre}")
        opciones[nombre] = argv[i + 1]
        i += 2
    return opciones


def _leer_json(ruta):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"no se pudo leer el JSON de {ruta}: {error}") from error


def _escribir_json(ruta, dato) -> None:
    destino = Path(ruta)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(dato, indent=2) + "\n", encoding="utf-8")


def _escribir_evento(args, salida) -> None:
    if "--salida" in args:
        raise ValueError("--salida solo se usa con --verificar")
    faltan = [op for op in _GENERACION if op not in args]
    if faltan:
        raise ValueError(f"faltan opciones del evento: {', '.join(faltan)}")
    seleccion = _ronda1.cargar_seleccion(RUTA_SELECCION)
    casos = _ronda1.casos_de_corpus(RUTA_CORPUS, seleccion)
    carga = carga_de_corpus(casos)
    evento = evento_de_carga(carga, args["--secret-arn"], args["--db-host"], args["--docs-bucket"])
    _escribir_json(args["--evento"], evento)
    print(f"event written: {args['--evento']} ({len(carga['documentos'])} documents, {len(carga['filas'])} rows)",
          file=salida)


def _verificar(args, salida, ahora) -> None:
    sobran = [op for op in _SOLO_EVENTO if op in args]
    if sobran:
        raise ValueError(f"--verificar no lleva: {', '.join(sobran)}")
    faltan = [op for op in ("--verificar", "--evento", "--salida") if op not in args]
    if faltan:
        raise ValueError(f"faltan opciones de la verificación: {', '.join(faltan)}")
    evento = _leer_json(args["--evento"])
    if not isinstance(evento, dict) or evento.get("modo") != "red_team":
        raise ValueError("el evento no es un evento red_team")
    carga = {"documentos": evento.get("documentos"), "filas": evento.get("filas")}
    registro = _registro(_leer_json(args["--verificar"]), carga, ahora=ahora)
    _escribir_json(args["--salida"], registro)
    print(f"verified: {args['--salida']} ({registro['documentos']} documents, "
          f"{len(registro['filas']['manifiesto'])} rows, h5 ok)", file=salida)


def main(argv=None, *, stdout=None, ahora=None) -> int:
    salida = sys.stdout if stdout is None else stdout
    argumentos = sys.argv[1:] if argv is None else argv
    try:
        args = _argumentos(argumentos)
        if "--verificar" in args:
            _verificar(args, salida, ahora)
        else:
            _escribir_evento(args, salida)
    except (ValueError, OSError) as error:
        print(f"refused: {error}", file=salida)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
