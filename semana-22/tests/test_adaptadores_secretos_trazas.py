"""Week 22, activity 4: the secret and trace adapters, with doubles ($0, no cloud, no model).

The mounted-file secret is one printable value; the trace adapter posts the same week 20 OTLP/JSON request to the
Telemetry API with a Bearer token from Application Default Credentials, keeps the week 20 caps and counters, never
raises, and sends no prompt or answer text (only the locked shape's kept attributes).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))

from adaptadores import credenciales, https, secretos, trazas  # noqa: E402
from agente import exportador, otlp  # noqa: E402

ROOT = "5759e988bd862e3fe1be46a994272793"
RECURSO = {"service.name": "legacybridge"}


class ClienteSecreto:
    def __init__(self, texto):
        self.texto, self.pedidos = texto, []

    def get_secret_value(self, **kw):
        self.pedidos.append(kw)
        return {"SecretString": self.texto}


# ---------- secretos ----------

def test_archivo_da_la_clave_de_postgres_sin_salto_de_linea(tmp_path):
    ruta = tmp_path / "password"
    ruta.write_text("clave-de-prueba\n", encoding="utf-8")
    assert secretos.leer_archivo(str(ruta)) == "clave-de-prueba"
    assert secretos.crear("archivo", ruta=str(ruta))() == {"username": "postgres", "password": "clave-de-prueba"}
    ruta.write_text("sin-salto", encoding="utf-8")
    assert secretos.leer_archivo(str(ruta)) == "sin-salto"
    ruta.write_text("x" * secretos.MAX_BYTES, encoding="utf-8")
    assert len(secretos.leer_archivo(str(ruta))) == secretos.MAX_BYTES


@pytest.mark.parametrize("contenido", [b"", b"a b", b"a\x7fb",b"\n", b"a\nb", b"a\rb", b"a\x00b", b"a\x1fb", b"\xff\xfe",
                                       b"x" * (secretos.MAX_BYTES + 1)])
def test_archivo_un_valor_vacio_multilinea_o_demasiado_grande_se_rechaza(tmp_path, contenido):
    ruta = tmp_path / "password"
    ruta.write_bytes(contenido)
    with pytest.raises(ValueError):
        secretos.leer_archivo(str(ruta))


def test_archivo_inexistente_falla(tmp_path):
    with pytest.raises(OSError):
        secretos.leer_archivo(str(tmp_path / "no-existe"))


def test_aws_lee_el_json_de_secrets_manager_como_la_semana_19():
    cliente = ClienteSecreto(json.dumps({"username": "copilot_ro", "password": "p"}))
    leer = secretos.crear("aws", cliente=cliente, arn="arn:secreto")
    assert leer() == {"username": "copilot_ro", "password": "p"}
    assert cliente.pedidos == [{"SecretId": "arn:secreto"}]


def test_crear_valida_lo_que_cada_proveedor_necesita():
    with pytest.raises(ValueError):
        secretos.crear("aws", cliente=ClienteSecreto("{}"))
    with pytest.raises(ValueError):
        secretos.crear("archivo")
    with pytest.raises(ValueError):
        secretos.crear("otro")


# ---------- trazas ----------

def _span(attrs=None, span="00f067aa0ba902b7", padre=None):
    return {"name": "invoke_agent legacybridge", "tipo": "invoke_agent",
            "attrs": attrs if attrs is not None else {"gen_ai.operation.name": "invoke_agent", "lab.run.steps": 3},
            "trace": ROOT, "span": span, "padre": padre, "inicio_ns": 1_765_000_000_000_000_000,
            "fin_ns": 1_765_000_001_500_000_000}


class Transporte:
    def __init__(self, estado=200, error=None):
        self.estado, self.error, self.llamadas = estado, error, []

    def __call__(self, direccion, cuerpo, cabeceras, timeout):
        self.llamadas.append({"url": direccion, "cuerpo": cuerpo, "cabeceras": cabeceras, "timeout": timeout})
        if self.error:
            raise self.error
        return self.estado


def _envio(transporte=None, token=lambda: "tok-fijo", **kw):
    return trazas.EnvioOtlpGcp(token=token, post=transporte or Transporte(), proyecto="proyecto-prueba", **kw)


def test_el_proveedor_por_omision_es_aws_y_aws_sigue_siendo_envio_otlp():
    assert trazas.proveedor({}) == "aws"
    assert trazas.proveedor({"PROVEEDOR_TRAZAS": "gcp"}) == "gcp"
    with pytest.raises(RuntimeError):
        trazas.proveedor({"PROVEEDOR_TRAZAS": "otro"})
    from botocore.credentials import Credentials
    envio = trazas.crear("aws", region="us-east-1", credenciales=lambda: Credentials("a", "b"))
    assert isinstance(envio, otlp.EnvioOtlp)
    assert isinstance(trazas.crear("gcp", token=lambda: "t", post=Transporte()), trazas.EnvioOtlpGcp)
    with pytest.raises(ValueError):
        trazas.crear("otro")


def test_la_url_es_la_de_telemetria_o_su_base_regional():
    assert trazas.url() == "https://telemetry.googleapis.com/v1/traces"
    assert trazas.url("us-central1") == "https://telemetry.us-central1.rep.googleapis.com/v1/traces"
    for mala in ("", "us-central1.evil.com/x", "US-CENTRAL1", "us-central1/", "localhost"):
        with pytest.raises(ValueError):
            trazas.url(mala)


def test_cabeceras_llevan_bearer_y_proyecto_de_cuota_y_rechazan_tokens_raros():
    assert credenciales.cabeceras("tok", "proyecto-prueba") == {
        "Content-Type": "application/json", "Authorization": "Bearer tok", "x-goog-user-project": "proyecto-prueba"}
    assert "x-goog-user-project" not in credenciales.cabeceras("tok")
    for malo in ("", "tok con espacio", "tok\r\nX: y", None):
        with pytest.raises(ValueError):
            credenciales.cabeceras(malo)


def test_el_envio_posta_el_mismo_otlp_json_con_bearer_y_tope_de_tiempo():
    t = Transporte()
    envio = _envio(t)
    assert envio.enviar([_span()], recurso=RECURSO) is True
    [llamada] = t.llamadas
    assert llamada["url"] == trazas.URL and llamada["timeout"] == trazas.TIMEOUT_S == 3
    assert llamada["cabeceras"]["Authorization"] == "Bearer tok-fijo"
    assert llamada["cabeceras"]["x-goog-user-project"] == "proyecto-prueba"
    cuerpo = json.loads(llamada["cuerpo"])
    [rs] = cuerpo["resourceSpans"]
    # The Telemetry API stores a trace in the project its resource names.
    assert {a["key"]: a["value"]["stringValue"] for a in rs["resource"]["attributes"]} == {
        **RECURSO, "gcp.project_id": "proyecto-prueba"}
    assert RECURSO == {"service.name": "legacybridge"}
    [span] = rs["scopeSpans"][0]["spans"]
    assert span["traceId"] == ROOT and span["name"] == "invoke_agent legacybridge"
    assert envio.enviados == 1 and not envio.descartes


def test_los_spans_filtrados_no_llevan_pregunta_ni_respuesta():
    sucios = [{"name": "invoke_agent legacybridge", "tipo": "invoke_agent",
               "attrs": {"gen_ai.operation.name": "invoke_agent", "lab.task.id": "consulta-x",
                         "gen_ai.prompt": "pregunta muy secreta", "gen_ai.completion": "respuesta privada"},
               "trace": ROOT, "span": "00f067aa0ba902b7", "padre": None,
               "inicio_ns": 1_765_000_000_000_000_000, "fin_ns": 1_765_000_001_500_000_000}]
    limpios = exportador.limpios(sucios)
    t = Transporte()
    assert _envio(t).enviar(limpios, recurso=RECURSO) is True
    texto = t.llamadas[0]["cuerpo"].decode("utf-8")
    assert "pregunta muy secreta" not in texto and "respuesta privada" not in texto
    assert "consulta-x" in texto


@pytest.mark.parametrize("transporte, motivo", [
    (Transporte(estado=500), "http_500"),
    (Transporte(estado=300), "http_300"),
    (Transporte(estado=403), "http_403"),
    (Transporte(error=TimeoutError("tarde")), "TimeoutError"),
])
def test_un_fallo_del_envio_nunca_sube_y_se_cuenta_sin_reintento(transporte, motivo):
    envio = _envio(transporte)
    assert envio.enviar([_span()], recurso=RECURSO) is False
    assert envio.descartes[motivo] == 1 and len(transporte.llamadas) == 1 and envio.enviados == 0


def test_sin_token_o_con_un_fallo_de_credenciales_no_se_envia():
    t = Transporte()
    vacio = _envio(t, token=lambda: "")
    assert vacio.enviar([_span()], recurso=RECURSO) is False and vacio.descartes["sin_credenciales"] == 1

    def sin_credenciales():
        raise RuntimeError("sin metadatos")

    roto = _envio(t, token=sin_credenciales)
    assert roto.enviar([_span()], recurso=RECURSO) is False and roto.descartes["sin_credenciales"] == 1
    assert t.llamadas == []


def test_topes_de_spans_y_bytes_y_span_invalido():
    t = Transporte()
    a = _envio(t, max_spans=0)
    assert a.enviar([_span()], recurso=RECURSO) is False and a.descartes == {"spans": 1}
    b = _envio(t, max_bytes=10)
    assert b.enviar([_span()], recurso=RECURSO) is False and b.descartes == {"bytes": 1}
    invalido = _span(attrs={"x": ["lista"]})
    envio = _envio(t)
    assert envio.enviar([invalido], recurso=RECURSO) is False and envio.descartes == {"span_invalido": 1}
    assert t.llamadas == []
    assert envio.enviar([], recurso=RECURSO) is True
    # Exactly at the caps, it is sent.
    completo = {**RECURSO, "gcp.project_id": "proyecto-prueba"}
    justo = len(json.dumps(otlp.peticion([_span()], recurso=completo), separators=(",", ":")).encode("utf-8"))
    assert _envio(t, max_spans=1, max_bytes=justo).enviar([_span()], recurso=RECURSO) is True
    assert _envio(t, max_bytes=justo - 1).enviar([_span()], recurso=RECURSO) is False


def test_token_de_servicio_refresca_las_credenciales_por_omision(monkeypatch):
    class Credenciales:
        token = None

        def refresh(self, request):
            self.token = "tok-refrescado"

    import google.auth
    monkeypatch.setattr(google.auth, "default", lambda: (Credenciales(), "proyecto-prueba"))
    assert credenciales.token_de_servicio() == "tok-refrescado"

    class Vacias(Credenciales):
        def refresh(self, request):
            self.token = None

    monkeypatch.setattr(google.auth, "default", lambda: (Vacias(), "proyecto-prueba"))
    with pytest.raises(RuntimeError):
        credenciales.token_de_servicio()


def test_la_credencial_de_servicio_no_trae_el_sdk_de_aws():
    """The api signs its calls to Cloud Tasks with it, and its image has no botocore."""
    orden = "import sys; from adaptadores import credenciales; sys.exit('botocore' in sys.modules)"
    r = subprocess.run([sys.executable, "-B", "-c", orden], cwd=RAIZ / "semana-22", timeout=60)
    assert r.returncode == 0


def test_el_transporte_real_solo_acepta_https():
    with pytest.raises(ValueError):
        trazas.post_https("http://ejemplo.test/v1/traces", b"{}", {}, 1.0)


def test_el_transporte_real_no_sigue_una_redireccion_con_el_token(monkeypatch):
    """A local server stands in for the endpoint: a redirect is reported as its status, and the token goes nowhere else."""
    import http.server
    import threading
    recibidas = []

    class Servidor(http.server.BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 — the standard library's name
            recibidas.append((self.path, self.headers["Authorization"]))
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(200 if self.path == "/bien" else 307)
            self.send_header("Location", "/otro-destino")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *_):
            pass

    servidor = http.server.HTTPServer(("127.0.0.1", 0), Servidor)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    original = https.urllib.request.Request
    # The scheme check runs on the https address; only the connection goes to the local server.
    monkeypatch.setattr(https.urllib.request, "Request", lambda direccion, **kw: original(
        direccion.replace("https://telemetria.test", f"http://127.0.0.1:{servidor.server_port}"), **kw))
    try:
        cabeceras = {"Authorization": "Bearer tok"}
        assert trazas.post_https("https://telemetria.test/bien", b"{}", cabeceras, 5) == 200
        assert trazas.post_https("https://telemetria.test/mal", b"{}", cabeceras, 5) == 307
    finally:
        servidor.shutdown()
        servidor.server_close()
    assert recibidas == [("/bien", "Bearer tok"), ("/mal", "Bearer tok")]
