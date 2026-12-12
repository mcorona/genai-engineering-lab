"""The local target must stay on loopback, including when its server redirects."""
from __future__ import annotations

import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).absolute().parents[1] / "arnes"))
import local as L


@pytest.fixture
def servidor():
    visitas = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            visitas.append(self.path)
            if self.path == "/api/tags":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/escape")
            else:
                self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    try:
        yield srv.server_port, visitas
    finally:
        srv.shutdown()
        srv.server_close()
        hilo.join(timeout=5)


def test_disponibilidad_no_sigue_redirecciones(servidor):
    puerto, visitas = servidor
    assert L.disponible(puerto=puerto) is False
    assert visitas == ["/api/tags"]


@pytest.mark.parametrize("puerto", [True, 0, -1, 65536, "11434", None])
def test_puerto_invalido_se_rechaza_antes_de_conectar(puerto):
    with pytest.raises(ValueError):
        L.disponible(puerto=puerto)
