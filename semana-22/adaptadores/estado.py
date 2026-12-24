"""Week 22, activity 4: the state store adapter behind the callables of consultas/api.py and consultas/worker.py.

`PROVEEDOR_ESTADO`: "aws" (default) keeps DynamoDB in the handlers of week 19; "firestore" is the Google Cloud state
store of ADR 0024: collection `consultas`, document id = question id, the same fields as the table (id, dueno,
estado, creada, expira, respuesta, motivo, decisiones_json, resultados_json). A document whose `expira` has passed is
read as missing (Firestore's TTL process deletes it later). Conditional writes and the per-route token bucket run in
a transaction that reads first: the Standard edition has no precondition on a field value (ADR 0024 §4).
"""
from __future__ import annotations

import re
import time
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any, Callable

from .opciones import opcion

PROVEEDOR_ESTADO = "PROVEEDOR_ESTADO"
PROVEEDORES = ("aws", "firestore")
POR_OMISION = "aws"
TASAS = {"POST /consultas": {"tasa": 0.066, "rafaga": 4.0}, "GET /consultas/{id}": {"tasa": 8.0, "rafaga": 16.0}}
_NO_SEGURO = re.compile(r"[^a-z0-9]+")


def proveedor(entorno: Mapping[str, str]) -> str:
    return opcion(entorno, PROVEEDOR_ESTADO, PROVEEDORES, POR_OMISION)


def reponer(estado: dict | None, *, tasa: float, rafaga: float, ahora: float) -> tuple[bool, dict]:
    """(allowed, new state) for one token: refill `tasa` per second up to `rafaga`, then spend one if there is one."""
    tokens, marca = (rafaga, ahora) if estado is None else (float(estado.get("tokens", rafaga)),
                                                             float(estado.get("marca", ahora)))
    disponibles = min(rafaga, tokens + tasa * max(0.0, ahora - marca))
    if disponibles >= 1.0:
        return True, {"tokens": disponibles - 1.0, "marca": ahora}
    return False, {"tokens": disponibles, "marca": ahora}


def _id_documento(clave: str) -> str:
    """A Firestore document id from a route name: lower-case letters and digits, never a slash or a dot."""
    limpio = _NO_SEGURO.sub("_", str(clave).lower()).strip("_")[:200]
    if not limpio:
        raise ValueError("empty rate-limit key")
    return limpio


def _ejecutar_en_transaccion(cliente: Any, cuerpo: Callable[[Any], Any]) -> Any:
    """Runs `cuerpo(transaction)` with the client library's transactional decorator (begin, run, commit)."""
    from google.cloud import firestore
    return firestore.transactional(cuerpo)(cliente.transaction())


class _Coleccion:
    """The documents of one Firestore collection, with the clock and the transaction runner that tests replace."""
    COLECCION: str

    def __init__(self, cliente: Any, *, ahora: Callable[[], float] = time.time,
                 transaccion: Callable[[Any, Callable[[Any], Any]], Any] = _ejecutar_en_transaccion):
        self._db, self._ahora, self._transaccion = cliente, ahora, transaccion

    def _doc(self, id_documento: str):
        return self._db.collection(self.COLECCION).document(id_documento)


class EstadoFirestore(_Coleccion):
    """`guardar`, `obtener` and `actualizar` are the callables week 19's api.py and worker.py already take."""
    COLECCION = "consultas"

    def guardar(self, item: dict) -> None:
        """`expira` is stored as a date and time: Firestore's TTL ignores a document that holds any other type there."""
        documento = dict(item)
        if "expira" in documento:
            documento["expira"] = datetime.fromtimestamp(documento["expira"], timezone.utc)
        self._doc(item["id"]).set(documento)

    def obtener(self, id_consulta: str) -> dict | None:
        """The document, or None when it does not exist or its `expira` has passed."""
        instantanea = self._doc(id_consulta).get()
        if not instantanea.exists:
            return None
        datos = dict(instantanea.to_dict() or {})
        if isinstance(datos.get("expira"), datetime):
            datos["expira"] = datos["expira"].timestamp()      # the handlers read week 19's epoch number
            if datos["expira"] <= float(self._ahora()):
                return None
        return datos

    def actualizar(self, id_consulta: str, campos: dict) -> None:
        self._doc(id_consulta).update(dict(campos))

    def actualizar_estado(self, id_consulta: str, estado: str, motivo: str) -> None:
        self.actualizar(id_consulta, {"estado": estado, "motivo": motivo})

    def actualizar_si_en_curso(self, id_consulta: str, campos: dict) -> bool:
        """Write `campos` only when the document exists and is still `en_curso`: read and update in one transaction."""
        documento = self._doc(id_consulta)

        def cuerpo(tx: Any) -> bool:
            instantanea = documento.get(transaction=tx)
            if not instantanea.exists or instantanea.to_dict().get("estado") != "en_curso":
                return False
            tx.update(documento, dict(campos))
            return True

        return bool(self._transaccion(self._db, cuerpo))


    def tomar(self, id_consulta: str) -> dict | None:
        """The question for the one worker that takes it, or None when there is nothing to run: no document, a terminal
        state, or another delivery that took it first. Cloud Tasks delivers at least once, and each run is paid."""
        documento = self._doc(id_consulta)

        def cuerpo(tx: Any) -> dict | None:
            instantanea = documento.get(transaction=tx)
            datos = instantanea.to_dict() if instantanea.exists else {}
            if datos.get("estado") != "en_curso" or "tomada" in datos:
                return None
            tx.update(documento, {"tomada": float(self._ahora())})
            return datos

        return self._transaccion(self._db, cuerpo)


class LimiteTasa(_Coleccion):
    """The per-route token bucket of ADR 0024 §3, one document per key, read and written in one transaction."""
    COLECCION = "limites"

    def permitir(self, clave: str, *, tasa: float, rafaga: float, ahora: float | None = None) -> bool:
        momento = float(self._ahora() if ahora is None else ahora)
        documento = self._doc(_id_documento(clave))

        def cuerpo(tx: Any) -> bool:
            instantanea = documento.get(transaction=tx)
            permitido, nuevo = reponer(instantanea.to_dict(), tasa=tasa, rafaga=rafaga, ahora=momento)
            tx.set(documento, nuevo)
            return permitido

        return bool(self._transaccion(self._db, cuerpo))

    def permitir_ruta(self, ruta: str, *, ahora: float | None = None) -> bool:
        """The bucket and limits of a route of ADR 0017 (POST 0.066/s burst 4; GET 8/s burst 16)."""
        if ruta not in TASAS:
            raise ValueError(f"route without a rate limit: {ruta}")
        return self.permitir(ruta, ahora=ahora, **TASAS[ruta])


def crear(proveedor: str, *, cliente: Any = None, **opciones):
    """The Firestore state store, or None for "aws" (its DynamoDB callables stay in the handlers)."""
    if proveedor == "aws":
        return None
    if proveedor == "firestore":
        if cliente is None:
            raise ValueError("firestore needs a client")
        return EstadoFirestore(cliente, **opciones)
    raise ValueError(f"unknown state store provider: {proveedor}")
