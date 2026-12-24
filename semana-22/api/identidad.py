"""Week 22, activity 6: the user's Cognito access token, verified before any route does anything (ADR 0024 section 6).

The token comes from X-Forwarded-Authorization only. API Gateway puts the user's Authorization header there and sends its
own OIDC token in Authorization, which Cloud Run has already checked, so that header is never read here.

The order of the checks matters. The header must be one Bearer value of a compact JWS, and its algorithm must be RS256,
both before any key is fetched: no `none`, and no HMAC with the public key as the secret. Then the key of the pool's
JWKS by `kid`, the signature, `exp` (required, with at most LEEWAY_S of leeway) and `iss` equal to the pool's issuer,
then `token_use` = access, `client_id` = the app client, and non-empty `sub`, `tenant` and `scope`.

There is no `aud` check: a Cognito access token carries none. PyJWT refuses a token that carries an `aud` when no audience
is given, so an ID token, which does carry one, is refused here as well. Every refusal is one fixed word; nothing of the
token goes in it.
"""
from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import jwt

CABECERA = "x-forwarded-authorization"
MAX_CABECERA = 8 * 1024          # a Cognito access token is about a kilobyte; anything larger is not one
LEEWAY_S = 10                    # the clock skew tolerated on `exp`
JWKS_TIMEOUT_S = 5               # the gateway's deadline is 15 s
INTERVALO_S = 60.0               # the least time between two fetches of the key set, whether they succeed or not
VIDA_S = 300.0                   # a fetched key set is fetched again after this, so a key the pool removes stops working
_BEARER = re.compile(r"(?i:bearer) ([A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*)")
# Order matters: an invalid signature is also a DecodeError, so it is named before the generic one.
_MOTIVOS = ((jwt.ExpiredSignatureError, "vencido"), (jwt.InvalidIssuerError, "emisor"),
            (jwt.InvalidAudienceError, "audiencia"), (jwt.MissingRequiredClaimError, "reclamacion_falta"),
            (jwt.InvalidSignatureError, "firma"), (jwt.DecodeError, "forma"))


class NoAutorizado(Exception):
    """The token is refused. `motivo` is one fixed word for the log."""

    def __init__(self, motivo: str):
        self.motivo = motivo
        super().__init__(motivo)


class JwksNoDisponible(Exception):
    """The key set cannot be fetched now. The answer is 503, never an accept."""


@dataclass(frozen=True)
class Identidad:
    """The three claims the service uses: the subject, the tenant and the scope list."""
    sub: str
    tenant: str
    scope: str


class FuenteClaves:
    """The signing keys of one pool. The key set is fetched at most once per INTERVALO_S, whether the fetch succeeds or
    fails: an unknown `kid` or a dead endpoint cannot make the service fetch without a limit. A key set is used for VIDA_S
    and then fetched again. When it cannot be refreshed and is too old, the request gets 503 instead of an old key."""

    def __init__(self, cliente: Any, *, ahora: Callable[[], float] = time.monotonic):
        self._cliente, self._ahora = cliente, ahora
        self._claves: dict[str, Any] = {}
        self._marca: float | None = None      # when the current key set was fetched
        self._intento: float | None = None    # when the last fetch was attempted
        self._candado = threading.Lock()

    def clave(self, kid: str) -> Any | None:
        """The public key of `kid`, or None when the pool has no such key (the token is refused)."""
        with self._candado:
            ahora = self._ahora()
            if self._fresca(ahora) and kid in self._claves:
                return self._claves[kid]
            if not self._permitido(ahora):
                if self._fresca(ahora):
                    return None
                raise JwksNoDisponible()
            self._pedir(ahora)
            return self._claves.get(kid)

    def _fresca(self, ahora: float) -> bool:
        return self._marca is not None and ahora - self._marca < VIDA_S

    def _permitido(self, ahora: float) -> bool:
        return self._intento is None or ahora - self._intento >= INTERVALO_S

    def _pedir(self, ahora: float) -> None:
        self._intento = ahora
        try:
            claves = self._cliente.get_signing_keys(refresh=True)
        except Exception as error:  # any failure to fetch or parse is the same 503, and the library's text is dropped
            raise JwksNoDisponible() from error
        self._claves = {clave.key_id: clave.key for clave in claves}
        self._marca = ahora


def fuente_de(emisor: str) -> FuenteClaves:
    """The key source of one pool. Nothing is fetched here: PyJWKClient's own cache stays off, FuenteClaves keeps the keys."""
    return FuenteClaves(jwt.PyJWKClient(f"{emisor}/.well-known/jwks.json", cache_jwk_set=False, timeout=JWKS_TIMEOUT_S))


def extraer_bearer(cabeceras: Mapping[str, str]) -> str:
    """The token of the one Bearer value in X-Forwarded-Authorization. Over MAX_CABECERA is refused before it is parsed."""
    valor = cabeceras.get(CABECERA)
    if valor is None:
        raise NoAutorizado("sin_cabecera")
    if len(valor) > MAX_CABECERA:
        raise NoAutorizado("tamano")
    casa = _BEARER.fullmatch(valor)
    if casa is None:
        raise NoAutorizado("forma")
    return casa[1]


def _kid_rs256(token: str) -> str:
    """The `kid` of an RS256 token, read before any key is fetched: any other algorithm never reaches the key set."""
    try:
        cabecera = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        raise NoAutorizado("forma") from None
    if cabecera.get("alg") != "RS256":
        raise NoAutorizado("alg")
    kid = cabecera.get("kid")
    if not isinstance(kid, str) or not kid:
        raise NoAutorizado("kid")
    return kid


def _decodificar(token: str, clave: Any, emisor: str) -> dict:
    """The signature, `exp` (required, with LEEWAY_S at most) and `iss`. No `aud` is passed: see the module docstring."""
    try:
        return jwt.decode(token, key=clave, algorithms=["RS256"], issuer=emisor, leeway=LEEWAY_S,
                          options={"require": ["exp"]})
    except jwt.PyJWTError as error:
        raise NoAutorizado(_motivo(error)) from None


def _motivo(error: jwt.PyJWTError) -> str:
    return next((motivo for clase, motivo in _MOTIVOS if isinstance(error, clase)), "invalido")


def _texto(reclamaciones: dict, nombre: str) -> str:
    valor = reclamaciones.get(nombre)
    if not isinstance(valor, str) or not valor.strip():
        raise NoAutorizado("reclamacion")
    return valor


def _identidad(reclamaciones: dict, cliente: str) -> Identidad:
    if reclamaciones.get("token_use") != "access":
        raise NoAutorizado("token_use")
    if reclamaciones.get("client_id") != cliente:
        raise NoAutorizado("cliente")
    return Identidad(sub=_texto(reclamaciones, "sub"), tenant=_texto(reclamaciones, "tenant"),
                     scope=_texto(reclamaciones, "scope"))


def verificar(cabeceras: Mapping[str, str], *, fuente: FuenteClaves, emisor: str, cliente: str) -> Identidad:
    """The identity of the request's user, or NoAutorizado (401) or JwksNoDisponible (503)."""
    token = extraer_bearer(cabeceras)
    clave = fuente.clave(_kid_rs256(token))
    if clave is None:
        raise NoAutorizado("kid")
    return _identidad(_decodificar(token, clave, emisor), cliente)


def tiene_alcance(scope: str, requerido: str) -> bool:
    """The scope claim is a list of whole names separated by blanks: a name that only contains the required one is not it."""
    return requerido in scope.split()
