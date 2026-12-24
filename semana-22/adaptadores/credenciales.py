"""Week 22, activity 6: the service account's access token and the headers that carry it, for the calls without an SDK
(the Telemetry API and Cloud Tasks). Apart from trazas.py, whose AWS sender brings botocore, which the api does not need.
"""
from __future__ import annotations


def cabeceras(token: str, proyecto: str | None = None) -> dict[str, str]:
    """The request's headers. A token with blanks or line breaks is refused before it reaches a header."""
    if not isinstance(token, str) or not token or any(ord(c) <= 32 or ord(c) == 127 for c in token):
        raise ValueError("invalid access token")
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    if proyecto:
        headers["x-goog-user-project"] = proyecto
    return headers


def token_de_servicio() -> str:
    """An OAuth access token from the runtime's Application Default Credentials (metadata server on Cloud Run)."""
    import google.auth
    from google.auth.transport.requests import Request
    credenciales, _ = google.auth.default()
    credenciales.refresh(Request())
    if not credenciales.token:
        raise RuntimeError("no access token")
    return credenciales.token
