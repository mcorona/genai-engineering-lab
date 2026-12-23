"""Week 21, activity 10: the week's total from Cost Explorer, in one call, only after Manuel's explicit approval.

    .venv/bin/python semana-21/cierre/costo_semana.py          simulation: prints the request, no AWS call
    .venv/bin/python semana-21/cierre/costo_semana.py --si     the one call (semana19-lectura, 0.01 USD)

Week 19's script (`semana-19/costos/costo_semana.py`) run over week 21's window, ledger and output: the whole
account, MONTHLY, UnblendedCost, grouped by SERVICE and RECORD_TYPE. Usage is the gross, credits are reported apart,
and gross plus credits is the net.

The window starts on 2026-12-11 UTC, where week 20's call ended, so no day is counted twice. It covers week 21's
deploy days (2026-12-19 and 2026-12-21, each reported from its own call's ledger) and the activity 10 close on
2026-12-22; it ends after 2026-12-22.

Only the literal `--si` makes the call: no `--yes` and no abbreviations. The client is fixed to the read-only profile
`semana19-lectura` with one attempt (the SDK does not retry a billed request). `resultados/costo_semana_cierre_llamadas.json`
is the ledger: the call is recorded before it is made, and the script refuses to run once one is recorded. A lock
next to the ledger serializes local callers, and a paginated response (NextPageToken) is refused without writing a
partial total. The result goes to `resultados/costo_semana_cierre.json`, and is refused if it holds a 12-digit number
(an account ID must not reach the repository).
"""
from __future__ import annotations

import fcntl
import sys
from pathlib import Path

S21 = Path(__file__).resolve().parents[1]
if str(S21.parent / "semana-19") not in sys.path:
    sys.path.append(str(S21.parent / "semana-19"))   # last, for comun (shared): never ahead of what is already there

from comun.cargar import cargar  # noqa: E402

SALIDA = S21 / "resultados" / "costo_semana_cierre.json"
REGISTRO = S21 / "resultados" / "costo_semana_cierre_llamadas.json"
PERFIL = "semana19-lectura"
REINTENTOS = {"total_max_attempts": 1, "mode": "standard"}
USO = "Usage: costo_semana.py [--si | --help]; only the literal --si makes the call."

# The call, the summary, the one-call ledger and the account-ID guard.
S19 = cargar("costo_semana_19_cierre_s21", S21.parent / "semana-19" / "costos" / "costo_semana.py")
INICIO, FIN = "2026-12-11", "2026-12-23"   # [2026-12-11, 2026-12-23): all of week 21 through 2026-12-22 UTC


class _SinPaginar:
    """Refuses a paginated response (NextPageToken): its summary would be partial, so nothing is written."""

    def __init__(self, cliente):
        self._cliente = cliente

    def get_cost_and_usage(self, **pedido):
        respuesta = self._cliente.get_cost_and_usage(**pedido)
        if respuesta.get("NextPageToken"):
            raise SystemExit("Cost Explorer returned a NextPageToken: the response is partial; no total is written.")
        return respuesta


def _cliente_ce():
    """The one call's client: fixed read-only profile and one attempt; S19_PERFIL is never read. The credentials are
    resolved here, so an expired session fails before the ledger records a call that was never sent."""
    import boto3
    from botocore.config import Config
    sesion = boto3.Session(profile_name=PERFIL, region_name="us-east-1")
    sesion.get_credentials().get_frozen_credentials()
    return sesion.client("ce", config=Config(retries=REINTENTOS))


def _con_candado(registro: Path):
    """An exclusive non-blocking lock next to the ledger: two local callers cannot both pass the one-call check."""
    archivo = open(registro.with_name(registro.name + ".lock"), "a+", encoding="utf-8")
    try:
        fcntl.flock(archivo.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        archivo.close()
        raise SystemExit("Another call holds the ledger lock: no call is made.")
    return archivo


def main(argv=None, cliente=None, registro: Path = REGISTRO, salida: Path = SALIDA) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    descripcion = __doc__.split("\n\n")[0]
    if args in (["--help"], ["-h"]):
        print(f"{descripcion}\n\n{USO}")
        return 0
    if args not in ([], ["--si"]):
        raise SystemExit(USO)
    if args == []:
        return S19.main([], cliente, inicio=INICIO, fin=FIN, registro=registro, salida=salida, descripcion=descripcion)
    candado = _con_candado(registro)
    try:
        if cliente is None:
            cliente = _cliente_ce()
        return S19.main(["--si"], _SinPaginar(cliente), inicio=INICIO, fin=FIN, registro=registro, salida=salida,
                        descripcion=descripcion)
    finally:
        candado.close()


if __name__ == "__main__":
    raise SystemExit(main())
