"""Week 22, activities 6 and 7: the spend ledger of the paid question runs, kept outside the repository (libro_gasto).

Each question reserves the most it may cost before its POST is sent. The reservation becomes the real cost once its spans
were read; without them the bound stays. Entries are never dropped by a run, so a second run, or a run after a crash,
starts from what was already spent. The file is 0600 and is replaced atomically. A file that cannot be read, that has
another mode, or whose entries have another shape stops the caller: an unreadable ledger is never taken as an empty one.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import secrets
import stat
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

TECHO_USD = Decimal("1.00")          # the whole of activity 6, in USD (ADR 0024 section 8 and the plan's D3)
TECHO_TOKENS = 3_000_000             # the whole of activity 6, in tokens
LIBRO_A7 = Path.home() / ".config" / "semana22" / "gasto_a7.json"      # activity 7: the twenty tasks and the attacks
TECHO_USD_A7 = Decimal("3.00")       # the whole of activity 7, in USD (its plan's E2)
TECHO_TOKENS_A7 = 3_000_000          # the whole of activity 7, in tokens
ESTADOS = ("reservado", "medido", "sin_medir")
CAMPOS = frozenset({"clave", "tarea", "run", "estado", "usd", "tokens"})
_CLAVE = re.compile(r"[0-9a-f]{32}")
_TAREA = re.compile(r"[a-z0-9-]{1,16}")
_RUN = re.compile(r"[0-9a-f]{12}")


class LibroIlegible(Exception):
    """The ledger cannot be trusted: unreadable, another mode, or entries outside their shape. The text names no value."""


class LibroOcupado(Exception):
    """Another paid run holds the ledger."""


def _usd_valido(valor) -> bool:
    if not isinstance(valor, str):
        return False
    try:
        cifra = Decimal(valor)
    except InvalidOperation:
        return False
    return cifra.is_finite() and cifra >= 0


def _texto_de(valor, forma: re.Pattern) -> bool:
    return isinstance(valor, str) and forma.fullmatch(valor) is not None


def _run_valido(run) -> bool:
    return run is None or _texto_de(run, _RUN)


def _cantidades_validas(entrada: dict) -> bool:
    return _usd_valido(entrada["usd"]) and type(entrada["tokens"]) is int and entrada["tokens"] >= 0


def _entrada_valida(entrada) -> bool:
    if not isinstance(entrada, dict) or set(entrada) != CAMPOS:
        return False
    return (_texto_de(entrada["clave"], _CLAVE) and _texto_de(entrada["tarea"], _TAREA)
            and _run_valido(entrada["run"]) and entrada["estado"] in ESTADOS and _cantidades_validas(entrada))


def _nueva(clave: str, tarea: str, usd: Decimal, tokens: int) -> dict:
    return {"clave": clave, "tarea": tarea, "run": None, "estado": "reservado", "usd": str(usd), "tokens": tokens}


def _cifras(usd: Decimal, tokens: int) -> None:
    if not isinstance(usd, Decimal) or not usd.is_finite() or usd < 0:
        raise ValueError("the spend is a finite, non-negative Decimal")
    if type(tokens) is not int or tokens < 0:
        raise ValueError("the tokens are a non-negative integer")


def _tomar(descriptor: int) -> None:
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise LibroOcupado("another run holds the ledger") from None


class Libro:
    """The ledger file: reservations, their closing and the sum that every cap is checked against."""

    def __init__(self, ruta: Path, *, tope_usd: Decimal = TECHO_USD, tope_tokens: int = TECHO_TOKENS):
        self.ruta, self.tope_usd, self.tope_tokens = Path(ruta), tope_usd, tope_tokens

    @contextlib.contextmanager
    def exclusivo(self):
        """One paid run at a time: two would each see room under the cap and pass it together. The system drops the lock
        when the process ends, so a crash leaves nothing to clean."""
        self._crear_carpeta()
        descriptor = os.open(f"{self.ruta}.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            _tomar(descriptor)
            yield
        finally:
            os.close(descriptor)

    def _crear_carpeta(self) -> None:
        self.ruta.parent.mkdir(mode=0o700, parents=True, exist_ok=True)

    def entradas(self) -> list[dict]:
        try:
            estado = os.lstat(self.ruta)
        except FileNotFoundError:
            return []
        except OSError:
            raise LibroIlegible("the ledger cannot be read") from None
        if not stat.S_ISREG(estado.st_mode) or stat.S_IMODE(estado.st_mode) != 0o600:
            raise LibroIlegible("the ledger must be a regular file with mode 0600")
        try:
            datos = json.loads(self.ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise LibroIlegible("the ledger is not readable JSON") from None
        if not isinstance(datos, dict) or not isinstance(datos.get("entradas"), list):
            raise LibroIlegible("the ledger has no entry list")
        if not all(_entrada_valida(e) for e in datos["entradas"]):
            raise LibroIlegible("a ledger entry is outside its shape")
        return datos["entradas"]

    def gastado(self) -> tuple[Decimal, int]:
        entradas = self.entradas()
        usd = sum((Decimal(e["usd"]) for e in entradas), Decimal("0"))
        return usd, sum(e["tokens"] for e in entradas)

    def cabe(self, usd: Decimal, tokens: int) -> bool:
        gastado_usd, gastado_tokens = self.gastado()
        return gastado_usd + usd <= self.tope_usd and gastado_tokens + tokens <= self.tope_tokens

    def reservar(self, tarea: str, usd: Decimal, tokens: int) -> str:
        if not isinstance(tarea, str) or _TAREA.fullmatch(tarea) is None:
            raise ValueError("the task id is outside its shape")
        _cifras(usd, tokens)
        clave = secrets.token_hex(16)
        entradas = self.entradas()
        entradas.append(_nueva(clave, tarea, usd, tokens))
        self._escribir(entradas)
        return clave

    def asociar_run(self, clave: str, run: str) -> None:
        if not isinstance(run, str) or _RUN.fullmatch(run) is None:
            raise ValueError("the run id is 12 hex digits")
        self._cambiar(clave, lambda e: e.update(run=run))

    def cerrar(self, clave: str, usd: Decimal, tokens: int, estado: str) -> None:
        if estado not in ESTADOS:
            raise ValueError("unknown ledger state")
        _cifras(usd, tokens)
        self._cambiar(clave, lambda e: e.update(usd=str(usd), tokens=tokens, estado=estado))

    def liberar(self, clave: str) -> None:
        entradas = self.entradas()
        restantes = [e for e in entradas if e["clave"] != clave]
        if len(restantes) == len(entradas):
            raise KeyError("no reservation with that key")
        self._escribir(restantes)

    def _cambiar(self, clave: str, cambio) -> None:
        entradas = self.entradas()
        for entrada in entradas:
            if entrada["clave"] == clave:
                cambio(entrada)
                self._escribir(entradas)
                return
        raise KeyError("no reservation with that key")

    def _escribir(self, entradas: list[dict]) -> None:
        self._crear_carpeta()
        descriptor, temporal = tempfile.mkstemp(dir=self.ruta.parent, prefix=".gasto_", suffix=".tmp")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as f:
                json.dump({"entradas": entradas}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temporal, self.ruta)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(temporal)
            raise


def libro_a7(ruta: Path | None = None) -> Libro:
    """Activity 7's ledger with its caps. Its two paid runs, the twenty tasks and the attacks, open it with this function:
    one file and one pair of caps for both, and `exclusivo()` keeps them from running at the same time."""
    return Libro(LIBRO_A7 if ruta is None else ruta, tope_usd=TECHO_USD_A7, tope_tokens=TECHO_TOKENS_A7)
