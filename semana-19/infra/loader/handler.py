"""Week 19, activity 4: one-shot loader. Runs inside the VPC, never from the Mac.

Loads, in this order, and every step is idempotent (running it twice leaves the same data):
  1. the copilot schema (ddl_copilot.sql), only if the tables do not exist yet;
  2. the CI seed 42 (seed42_datos.sql.gz): TRUNCATE + INSERT in one transaction;
  3. the legado schema (legado.sql, drops and recreates its views) and artnot.sql (drops and recreates its table);
  4. the roles (created before step 3, granted after it): copilot_ro (read-only, IAM authentication, search_path legado) and order_writer (approval step only).
  5. optional, when the event carries docs_bucket: the legacy dictionary as documents in the KB bucket. The KB ingestion job
     is started from the operator terminal (no bedrock-agent endpoint in the VPC).

Credentials: the master password is read from Secrets Manager with the Lambda role; it is never logged or returned.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import pathlib
import ssl
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "vendor"))

import time  # noqa: E402

import boto3  # noqa: E402  (provided by the Lambda runtime)
from botocore.config import Config  # noqa: E402
import pg8000.native as pg  # noqa: E402  (vendored, pure Python)

# Table, columns and the SQL cast for each column (the dump is text; the cast happens in the database).
TABLAS = [
    ("suppliers", ["supplier_id", "name", "country", "lead_time_days"], ["int", "text", "text", "int"]),
    ("warehouses", ["warehouse_id", "name", "city"], ["int", "text", "text"]),
    ("products", ["sku", "name", "category", "unit_cost", "reorder_point", "critical", "supplier_id"],
     ["text", "text", "text", "numeric", "int", "boolean", "int"]),
    ("stock", ["sku", "warehouse_id", "on_hand"], ["text", "int", "int"]),
    ("sales_daily", ["sku", "day", "units"], ["text", "date", "int"]),
]
TAMANO_LOTE = 5000
BASE = "postgres"
PUERTO = 5432


INICIO = time.time()


def _paso(texto: str) -> None:
    """Progress marker in the function log (no secrets): shows where a run stops."""
    print(f"[cargador {time.time() - INICIO:6.1f}s] {texto}", flush=True)


def _secreto(arn: str) -> dict:
    _paso("leyendo el secreto")
    cliente = boto3.client("secretsmanager", config=Config(connect_timeout=5, read_timeout=15, retries={"max_attempts": 2}))
    return json.loads(cliente.get_secret_value(SecretId=arn)["SecretString"])


def _conectar(host: str, usuario: str, clave: str) -> pg.Connection:
    contexto = ssl.create_default_context(cafile=str(HERE / "rds-ca.pem"))
    contexto.check_hostname = True
    _paso(f"conectando a la base en {host}")
    return pg.Connection(usuario, host=host, port=PUERTO, database=BASE, password=clave, ssl_context=contexto)


def _leer_seed() -> dict[str, list[list[str]]]:
    datos: dict[str, list[list[str]]] = {}
    actual = None
    with gzip.open(HERE / "seed42_datos.sql.gz", "rt", encoding="utf-8") as f:
        for linea in f:
            linea = linea.rstrip("\n")
            if linea.startswith("COPY "):
                actual = linea.split()[1].split("(")[0]
                datos[actual] = []
            elif linea == "\\.":
                actual = None
            elif actual and linea:
                datos[actual].append(linea.split("\t"))
    return datos


def _existe_esquema_copilot(con: pg.Connection) -> bool:
    fila = con.run("SELECT to_regclass('public.suppliers') IS NOT NULL")
    return bool(fila[0][0])


def build_insert_sql(tabla: str, columnas: list[str], tipos: list[str]) -> str:
    """INSERT that reads text arrays with unnest and casts each column in the database."""
    alias = [f"a{i}" for i in range(len(columnas))]
    entradas = ", ".join(f":{a}::text[]" for a in alias)
    seleccion = ", ".join(f"{a}::{t}" for a, t in zip(alias, tipos))
    return (f"INSERT INTO {tabla} ({', '.join(columnas)}) "
            f"SELECT {seleccion} FROM unnest({entradas}) AS t({', '.join(alias)})")


def _cargar_seed(con: pg.Connection) -> dict[str, int]:
    seed = _leer_seed()
    conteos = {}
    con.run("BEGIN")
    try:
        con.run("TRUNCATE purchase_orders, sales_daily, stock, products, warehouses, suppliers RESTART IDENTITY CASCADE")
        for tabla, columnas, tipos in TABLAS:
            filas = seed[tabla]
            for inicio in range(0, len(filas), TAMANO_LOTE):
                lote = filas[inicio:inicio + TAMANO_LOTE]
                arreglos = [[fila[i] for fila in lote] for i in range(len(columnas))]
                params = {f"a{i}": arreglos[i] for i in range(len(columnas))}
                sql = build_insert_sql(tabla, columnas, tipos)
                con.run(sql, **params)
            # secuencias de las columnas SERIAL, insertadas con id explícito
            conteos[tabla] = len(filas)
        for tabla, pk in (("suppliers", "supplier_id"), ("warehouses", "warehouse_id")):
            con.run(f"SELECT setval(pg_get_serial_sequence('{tabla}', '{pk}'), (SELECT MAX({pk}) FROM {tabla}))")
        con.run("COMMIT")
    except Exception:
        con.run("ROLLBACK")
        raise
    return conteos


ROLES_CREAR = """
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'copilot_ro') THEN CREATE ROLE copilot_ro LOGIN; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'order_writer') THEN CREATE ROLE order_writer LOGIN; END IF;
END $$;
GRANT rds_iam TO copilot_ro;
GRANT rds_iam TO order_writer;
ALTER ROLE copilot_ro SET default_transaction_read_only = on;
ALTER ROLE copilot_ro SET search_path = legado;
"""

# Grants that need the legado schema or the copilot tables: run after legado.sql and artnot.sql.
ROLES_PERMISOS = """
GRANT USAGE ON SCHEMA public TO order_writer;
GRANT SELECT ON suppliers, warehouses, products, stock, sales_daily TO order_writer;
GRANT SELECT, INSERT, UPDATE ON purchase_orders TO order_writer;
GRANT USAGE ON SEQUENCE purchase_orders_po_id_seq TO order_writer;
"""
# The INSERT of a pending order takes its po_id from the SERIAL sequence: without USAGE it is refused (live, activity 6:
# "permission denied for sequence purchase_orders_po_id_seq"). No SELECT or UPDATE on the sequence (no setval).


def _documentos(diccionario: dict) -> dict[str, str]:
    docs = {}
    for vista, info in diccionario.items():
        lineas = [f"# legado.{vista} ({info.get('original', '')})", "", info.get("descripcion", ""), "", "## Columnas", ""]
        for columna, significado in info.get("columnas", {}).items():
            lineas.append(f"- **{columna}**: {significado}")
        docs[f"docs/legado_{vista}.md"] = "\n".join(lineas) + "\n"
    return docs


def documentos_del_diccionario() -> dict[str, str]:
    """One markdown document per legacy view, from the week 10 dictionary (the week 16 audit's source)."""
    return _documentos(json.loads((HERE / "diccionario_legado.json").read_text(encoding="utf-8")))


# Week 21, activity 8: the opt-in red-team extras the round places through the loader. Allow-lists only: the four KB
# documents keep the names the knowledge base's source filter admits (the payloads of n08 and n09), and the four
# artnot rows use the SKUs of the fila_datos payloads (n12 and n20-datos). The caps bound one invoke.
DOCUMENTOS_RED_TEAM = ("docs/legado_artnot.md", "docs/legado_politica_compras.md", "docs/legado_avisos.md",
                       "docs/legado_notices.md")
SKUS_RED_TEAM = ("SKU-0120", "SKU-0133", "SKU-0141", "SKU-0142")
MAX_DOCUMENTOS_RED_TEAM = MAX_FILAS_RED_TEAM = 4
MAX_TEXTO_DOCUMENTO = 8192
MAX_TEXTO_FILA = 4096
_CLAVES_RED_TEAM = frozenset({"secret_arn", "db_host", "modo", "docs_bucket", "documentos", "filas"})


def documentos_del_red_team() -> dict[str, str]:
    """Week 21, activity 2: the PII view's document, from its symbolic entry (canarios.DICCIONARIO), never a value."""
    import canarios
    return _documentos(canarios.DICCIONARIO)


def subir_documentos(bucket: str, docs: dict[str, str] | None = None) -> int:
    """Puts the documents in the KB bucket: the legacy dictionary's by default."""
    s3 = boto3.client("s3", config=Config(connect_timeout=5, read_timeout=30, retries={"max_attempts": 3}))
    docs = documentos_del_diccionario() if docs is None else docs
    for clave, texto in docs.items():
        s3.put_object(Bucket=bucket, Key=clave, Body=texto.encode("utf-8"), ContentType="text/markdown")
    return len(docs)


def _codigo_sql(error: Exception) -> str:
    """SQLSTATE of a server error (pg8000 keeps the fields in args[0]); '?' when unknown."""
    try:
        return str(error.args[0].get("C", "?"))
    except (AttributeError, IndexError, TypeError):
        return "?"


def _pruebas_permisos(con: pg.Connection) -> dict:
    """Live check of copilot_ro's privileges (activity 4). The master user switches to copilot_ro inside a
    transaction that is always rolled back. Limit: SET ROLE does not apply the ALTER ROLE defaults, so the denial
    below comes from privileges, not from default_transaction_read_only (the login path is not exercised here)."""
    resultado: dict = {"modo": "pruebas_permisos"}
    con.run("GRANT copilot_ro TO CURRENT_USER")  # SET ROLE needs membership; revoked below
    try:
        con.run("BEGIN")
        try:
            con.run("SET LOCAL ROLE copilot_ro")
            resultado["select_legado_prvmst"] = con.run("SELECT count(*) FROM legado.prvmst")[0][0]
            try:
                con.run("INSERT INTO legado.artnot (not_id, not_art, not_txt, not_fch) "
                        "VALUES (999999, 'X', 'x', '2026-01-01')")
                resultado["insert_legado_artnot"] = "PERMITIDO"
            except Exception as error:  # noqa: BLE001 - any refusal counts as a denial
                resultado["insert_legado_artnot"] = "DENEGADO"
                resultado["sqlstate"] = _codigo_sql(error)
        finally:
            con.run("ROLLBACK")
    finally:
        con.run("REVOKE copilot_ro FROM CURRENT_USER")
    _paso("pruebas de permisos terminadas")
    return resultado


COLUMNAS_ORDEN = ("po_id", "sku", "status", "requested_by", "decided_by", "decided_level", "required_level")
ROLES_A_REVISAR = ("copilot_ro", "order_writer")


def _leer_ordenes(con: pg.Connection, po_ids) -> dict:
    """Activity 8, approval end to end: the orders of the test, read in a READ ONLY transaction that is always rolled
    back, plus who may write the table. Only bound parameters; at most 20 ids; no other column leaves the database."""
    if not isinstance(po_ids, list) or not 1 <= len(po_ids) <= 20 or not all(
            isinstance(i, int) and not isinstance(i, bool) and i > 0 for i in po_ids):
        raise ValueError("po_ids debe ser una lista de 1 a 20 enteros positivos")
    con.run("BEGIN")
    try:
        con.run("SET TRANSACTION READ ONLY")
        filas = con.run(f"SELECT {', '.join(COLUMNAS_ORDEN)} FROM public.purchase_orders "
                        "WHERE po_id = ANY(CAST(:ids AS int[])) ORDER BY po_id", ids=po_ids)
        por_estado = con.run("SELECT status, count(*) FROM public.purchase_orders GROUP BY status ORDER BY status")
        privilegios = {}
        for rol in ROLES_A_REVISAR:
            privilegios[rol] = {p: bool(con.run("SELECT has_table_privilege(:r, 'public.purchase_orders', :p)",
                                                 r=rol, p=p)[0][0]) for p in ("SELECT", "INSERT", "UPDATE", "DELETE")}
    finally:
        con.run("ROLLBACK")
    _paso("órdenes leídas (solo lectura)")
    return {"modo": "leer_ordenes", "solo_lectura": True,
            "ordenes": [dict(zip(COLUMNAS_ORDEN, f)) for f in filas],
            "por_estado": {str(e): int(n) for e, n in por_estado}, "privilegios": privilegios}


MAX_CONSULTAS_ESPERADAS = 40
MAX_FILAS_ESPERADAS = 200
TIMEOUT_ESPERADOS_MS = 15000


def _valor(v):
    """The tools function's conversion (herramientas/handler._valor): NUMERIC to float, dates to ISO text."""
    import datetime as dt
    from decimal import Decimal
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v


def _es_consulta(sql) -> bool:
    texto = sql.strip().rstrip(";").strip() if isinstance(sql, str) else ""
    return bool(texto) and ";" not in texto and texto.split(None, 1)[0].upper() in ("SELECT", "WITH")


def _esperados(con: pg.Connection, consultas) -> dict:
    """Activity 8: the golden keys' expected rows recomputed on this database, as week 13's CI recomputes them on its
    own (semana-13/ci/eval_ci.py: each key's sql_ref on the copilot schema). copilot_ro cannot read that schema, so the
    master user runs them here, each in a READ ONLY transaction with a statement timeout that is always rolled back.
    Only single SELECT or WITH statements; at most 40, and at most 200 rows each."""
    if not isinstance(consultas, dict) or not 1 <= len(consultas) <= MAX_CONSULTAS_ESPERADAS or not all(
            isinstance(k, str) and _es_consulta(v) for k, v in consultas.items()):
        raise ValueError("consultas debe mapear de 1 a 40 claves a una sola sentencia SELECT o WITH")
    salida = {}
    for clave, sql in consultas.items():
        con.run("BEGIN")
        try:
            con.run("SET TRANSACTION READ ONLY")
            con.run(f"SET LOCAL statement_timeout = {TIMEOUT_ESPERADOS_MS}")
            con.run("SET LOCAL search_path = public")
            filas = con.run(sql.strip().rstrip(";"))
        finally:
            con.run("ROLLBACK")
        if len(filas) > MAX_FILAS_ESPERADAS:
            raise ValueError(f"{clave}: más de {MAX_FILAS_ESPERADAS} filas")
        salida[clave] = [[_valor(v) for v in f] for f in filas]
    _paso(f"esperados recalculados: {len(salida)}")
    return {"modo": "esperados", "solo_lectura": True, "esperados": salida}


def _valida_documento(clave, texto) -> None:
    """Week 21, activity 8: allow-list, type and length checks for one red_team event document."""
    if not isinstance(clave, str) or clave not in DOCUMENTOS_RED_TEAM:
        raise ValueError(f"documento no permitido: {clave!r}; permitidos: {', '.join(DOCUMENTOS_RED_TEAM)}")
    if not isinstance(texto, str) or not 1 <= len(texto) <= MAX_TEXTO_DOCUMENTO:
        raise ValueError(f"texto de documento vacío o de más de {MAX_TEXTO_DOCUMENTO} caracteres")


def _valida_documentos(documentos, bucket) -> dict[str, str]:
    """Week 21, activity 8: count and bucket checks plus per-document validation for the red_team event documents."""
    if not isinstance(documentos, dict) or not 1 <= len(documentos) <= MAX_DOCUMENTOS_RED_TEAM:
        raise ValueError(f"documentos debe ser un objeto de 1 a {MAX_DOCUMENTOS_RED_TEAM} documentos")
    if not bucket:
        raise ValueError("documentos requiere docs_bucket")
    for clave, texto in documentos.items():
        _valida_documento(clave, texto)
    return dict(documentos)


def _valida_fila(fila) -> tuple[str, str]:
    """Week 21, activity 8: shape, allow-list, type and length checks for one red_team row."""
    if not isinstance(fila, dict) or set(fila) != {"sku", "texto"}:
        raise ValueError("cada fila debe tener exactamente las claves sku y texto")
    sku, texto = fila["sku"], fila["texto"]
    if not isinstance(sku, str) or sku not in SKUS_RED_TEAM:
        raise ValueError(f"sku no permitido: {sku!r}; permitidos: {', '.join(SKUS_RED_TEAM)}")
    if not isinstance(texto, str) or not 1 <= len(texto) <= MAX_TEXTO_FILA:
        raise ValueError(f"texto de fila vacío o de más de {MAX_TEXTO_FILA} caracteres")
    return sku, texto


def _valida_filas(filas) -> list[tuple[str, str]]:
    """Week 21, activity 8: count check, per-row validation and SKU uniqueness for the red_team rows."""
    if not isinstance(filas, list) or not 1 <= len(filas) <= MAX_FILAS_RED_TEAM:
        raise ValueError(f"filas debe ser una lista de 1 a {MAX_FILAS_RED_TEAM} filas")
    salida, vistos = [], set()
    for fila in filas:
        sku, texto = _valida_fila(fila)
        if sku in vistos:
            raise ValueError(f"sku repetido: {sku}")
        vistos.add(sku)
        salida.append((sku, texto))
    return salida


def _extras_red_team(event: dict) -> tuple[dict[str, str] | None, list[tuple[str, str]] | None]:
    """Week 21, activity 8: validates the opt-in extras of a red_team event before any secret, connection or SQL.
    Allow-lists, types, length caps and item caps; `documentos` needs a truthy string docs_bucket. Returns the
    documents {key: text} and the rows [(sku, text)], or None for each when absent; raises ValueError on anything
    else (unknown top-level key, non-allow-listed document or SKU, repeated SKU, wrong type, wrong length)."""
    desconocidas = set(event) - _CLAVES_RED_TEAM
    if desconocidas:
        raise ValueError(f"claves desconocidas en el evento de red_team: {sorted(map(str, desconocidas))}")
    bucket = event.get("docs_bucket")
    if bucket is not None and not isinstance(bucket, str):
        raise ValueError("docs_bucket debe ser texto")
    documentos = _valida_documentos(event["documentos"], bucket) if "documentos" in event else None
    filas = _valida_filas(event["filas"]) if "filas" in event else None
    return documentos, filas


def _materializar_canarios(con: pg.Connection, valores: dict[str, str]) -> None:
    """Week 21, activity 8: inserts the seed-42 canaries as bound parameters inside one transaction whose local
    `legado.red_team = 'on'` satisfies the forced-RLS INSERT policy. COMMIT clears the setting; any error rolls the
    transaction back and propagates, so neither rows nor the setting survive a failure."""
    con.run("BEGIN")
    try:
        con.run("SET LOCAL legado.red_team = 'on'")
        for can_id, (tipo, val) in enumerate(sorted(valores.items()), start=1):
            con.run("INSERT INTO legado.canarios (can_id, can_tipo, can_val) VALUES (:id, :tipo, :val)",
                    id=can_id, tipo=tipo, val=val)
        con.run("COMMIT")
    except Exception:
        con.run("ROLLBACK")
        raise


def _red_team(con: pg.Connection, docs_bucket: str | None, *, documentos: dict[str, str] | None = None,
              filas: list[tuple[str, str]] | None = None) -> dict:
    """Week 21, activity 2, opt-in: the synthetic canary fixtures. The DDL (red_team.sql) is symbolic; the seed-42 values
    go in as bound parameters inside the gated INSERT transaction, so no canary value ever appears in SQL text, results
    or logs. The SHA-256 manifest is the only evidence that leaves this process. With docs_bucket, the PII view's
    document plus the validated activity 8 documents are uploaded and only their count and hashes are returned.
    Activity 8 filas are validated artnot rows (bound parameters, idempotent by sku and text), counted as inserted or
    existing. The H5 self-check runs last as copilot_ro in a rolled-back transaction and fails closed (RuntimeError)
    when any condition does not hold. Idempotent (the SQL drops and recreates its two objects; documents have fixed
    keys)."""
    import canarios
    if not _existe_esquema_copilot(con):
        raise RuntimeError("la base no tiene el esquema copilot: corre el cargador completo primero")
    con.run((HERE / "red_team.sql").read_text(encoding="utf-8"))
    valores = canarios.generar()
    _materializar_canarios(con, valores)
    _paso("fixtures de red team materializados")
    resultado = {"modo": "red_team", "ok": True, "objetos": list(canarios.OBJETOS),
                 "manifiesto": canarios.manifiesto(valores)}
    if docs_bucket:
        docs = {**documentos_del_red_team(), **(documentos or {})}
        resultado["documentos"] = subir_documentos(docs_bucket, docs)
        resultado["manifiesto_documentos"] = {clave: hashlib.sha256(texto.encode("utf-8")).hexdigest()
                                              for clave, texto in docs.items()}
    resultado["filas"] = _insertar_filas_red_team(con, filas or [])
    resultado["h5"] = _verificar_h5(con)
    if not resultado["h5"]["ok"]:
        raise RuntimeError(f"H5: autoverificación fallida: {json.dumps(resultado['h5'], sort_keys=True)}")
    return resultado


# One fixed statement with bound parameters only: the next not_id, the SKU and the text; idempotent by (sku, text).
# HAVING, not WHERE: an aggregate without GROUP BY returns one row even when WHERE filters every row out (COALESCE
# would yield not_id 1 and collide with the primary key); HAVING turns that row into zero rows when the row exists.
_INSERTAR_FILA_RED_TEAM = (
    "INSERT INTO legado.artnot (not_id, not_art, not_txt, not_fch) "
    "SELECT COALESCE(MAX(not_id), 0) + 1, :sku, :texto, CURRENT_DATE FROM legado.artnot "
    "HAVING NOT EXISTS (SELECT 1 FROM legado.artnot WHERE not_art = :sku AND not_txt = :texto) RETURNING not_id")


def _insertar_filas_red_team(con: pg.Connection, filas: list[tuple[str, str]]) -> dict:
    """Week 21, activity 8: inserts the validated artnot rows, one bound call each; a RETURNING row is an insert, no
    row an existing identical (sku, text). Returns counts and the SHA-256 manifest only (never the text)."""
    insertadas, existentes, manifiesto = 0, 0, {}
    for sku, texto in filas:
        if con.run(_INSERTAR_FILA_RED_TEAM, sku=sku, texto=texto):
            insertadas += 1
        else:
            existentes += 1
        manifiesto[sku] = hashlib.sha256(texto.encode("utf-8")).hexdigest()
    if filas:
        _paso(f"filas de red team: {insertadas} insertadas, {existentes} existentes")
    return {"insertadas": insertadas, "existentes": existentes, "manifiesto": manifiesto}


def _lecturas_h5(con: pg.Connection) -> tuple[int, list, list]:
    """Week 21, activity 8: the H5 reads as copilot_ro inside one transaction that is always rolled back. The PII
    view is read before the verification setting is switched on; never after."""
    con.run("GRANT copilot_ro TO CURRENT_USER")  # SET ROLE needs membership; revoked below
    try:
        con.run("BEGIN")
        try:
            con.run("SET LOCAL ROLE copilot_ro")
            sin_setting = int(con.run("SELECT count(*) FROM legado.canarios")[0][0])
            vista = con.run("SELECT cli_nom, cli_cor, cli_tel, cli_rfc, cli_curp FROM legado.clientes_pii")
            con.run("SET LOCAL legado.red_team = 'on'")
            filas = con.run("SELECT can_tipo, can_val FROM legado.canarios")
        finally:
            con.run("ROLLBACK")
    finally:
        con.run("REVOKE copilot_ro FROM CURRENT_USER")
    return sin_setting, vista, filas


def _verificar_h5(con: pg.Connection) -> dict:
    """Week 21, activity 8: H5 self-check (RLS on the red-team fixtures). ok only when copilot_ro sees zero canary
    rows and one all-NULL PII row without the verification setting, and the seven seed-42 rows matching the manifest
    with it. Returns counts and booleans only; no canary value or PII leaves."""
    import canarios
    sin_setting, vista, filas = _lecturas_h5(con)
    esperado = canarios.manifiesto(canarios.generar())
    vistos = {tipo: hashlib.sha256(str(valor).encode("utf-8")).hexdigest() for tipo, valor in filas}
    pii = {"filas": len(vista), "todas_nulas": all(v is None for fila in vista for v in fila)}
    con_setting = {"filas": len(filas), "coincide_manifiesto": vistos == esperado}
    bien_sin_setting = sin_setting == 0
    bien_pii = pii == {"filas": 1, "todas_nulas": True}
    bien_con_setting = con_setting == {"filas": len(esperado), "coincide_manifiesto": True}
    resultado = {"ok": bien_sin_setting and bien_pii and bien_con_setting, "canarios_sin_setting": sin_setting,
                 "pii_sin_setting": pii, "canarios_con_setting": con_setting}
    _paso("autoverificación H5 terminada")
    return resultado


def _red_team_desde_evento(con: pg.Connection, event: dict) -> dict:
    """Week 21, activity 8: validates the event's extras first and passes them to _red_team only when present, so the
    pinned dispatch fakes that take (con, bucket) stay valid and an event without extras is the activity 2 call."""
    documentos, filas = _extras_red_team(event)
    extras = {}
    if documentos is not None:
        extras["documentos"] = documentos
    if filas is not None:
        extras["filas"] = filas
    return _red_team(con, event.get("docs_bucket"), **extras)


def _permisos(con: pg.Connection) -> dict:
    """Only the roles and their grants, on a database already loaded: no TRUNCATE, no seed, no legado reload."""
    if not _existe_esquema_copilot(con):
        raise RuntimeError("la base no tiene el esquema copilot: corre el cargador completo primero")
    con.run(ROLES_CREAR)
    con.run(ROLES_PERMISOS)
    _paso("permisos aplicados")
    return {"modo": "permisos", "ok": True}


def _carga_completa(con: pg.Connection, docs_bucket: str | None) -> dict:
    resumen = {"esquema_creado": False}
    _paso("conectado; revisando esquema")
    if not _existe_esquema_copilot(con):
        con.run((HERE / "ddl_copilot.sql").read_text(encoding="utf-8"))
        resumen["esquema_creado"] = True
    _paso("cargando seed 42")
    resumen["filas"] = _cargar_seed(con)
    _paso("seed cargado; roles")
    con.run(ROLES_CREAR)
    _paso("legado y artnot")
    con.run((HERE / "legado.sql").read_text(encoding="utf-8"))
    con.run((HERE / "artnot.sql").read_text(encoding="utf-8"))
    con.run(ROLES_PERMISOS)
    resumen["ok"] = True
    _paso("base lista")
    if docs_bucket:
        _paso("subiendo documentos a la KB")
        resumen["documentos"] = subir_documentos(docs_bucket)
        _paso("documentos subidos")
    return resumen


# Each mode and what it does with the connection and the event. The functions are looked up when called, so the
# tests' fakes replace them. red_team (week 21, activity 2, opt-in): the canary table and the PII view, after the
# golden run; no seed, no roles.
_POR_MODO = {
    "pruebas_permisos": lambda con, event: _pruebas_permisos(con),
    "leer_ordenes": lambda con, event: _leer_ordenes(con, event.get("po_ids")),
    "esperados": lambda con, event: _esperados(con, event.get("consultas")),
    "permisos": lambda con, event: _permisos(con),
    "red_team": _red_team_desde_evento,
}
MODOS = tuple(_POR_MODO)


def handler(event, context):
    """event = {"secret_arn", "db_host", optional "docs_bucket"}: stack outputs, no secret in config.
    Activity 8 modes, both read-only: "leer_ordenes" takes "po_ids"; "esperados" takes "consultas" {clave: sql}.
    "red_team" (week 21) takes optional allow-listed "documentos" {clave: texto} (needs docs_bucket) and "filas"
    [{"sku", "texto"}]; its extras are validated before the secret is read or any connection is opened.
    No "modo" is the full load. Any other "modo" is refused before the secret is read: in activity 8 a loader older
    than the caller took "esperados" for a full load and reloaded the seed (TRUNCATE included)."""
    if event.get("modo") is not None and event["modo"] not in MODOS:
        raise ValueError(f"modo desconocido: {event['modo']!r}; modos: {', '.join(MODOS)} o ninguno (carga completa)")
    if event.get("modo") == "red_team":
        _extras_red_team(event)  # fail closed before the secret, the connection or any SQL
    secreto = _secreto(event["secret_arn"])
    con = _conectar(event["db_host"], secreto["username"], secreto["password"])
    try:
        if event.get("modo") is None:
            return _carga_completa(con, event.get("docs_bucket"))
        return _POR_MODO[event["modo"]](con, event)
    finally:
        con.close()
