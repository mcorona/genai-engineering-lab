"""Week 22, activity 6: the Cloud SQL connector's connection, as the code of week 19 reads it.

It comes from the loader of activity 5, because the tools service needs it too.
"""
from __future__ import annotations

from typing import Any

import pg8000.native


class Conexion:
    """The connector's connection with the `run` that week 19's loader and tools call: the connector returns pg8000's DB-API
    class, and `run` belongs to its native one. Both share the protocol underneath."""

    def __init__(self, con: Any):
        self._con = con

    def run(self, sql: str, **parametros: Any) -> Any:
        return pg8000.native.Connection.run(self._con, sql, **parametros)

    def close(self) -> None:
        self._con.close()
