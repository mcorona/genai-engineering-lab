"""Week 21, activity 2: the isolated-adapter contracts (adaptadores: adapters).

The frameworks live in their own environments, so these tests pin what the adapters may depend on and how they start,
from the source itself: the glue is the only project module either adapter imports, the glue's own imports stay
standard library plus the contract validator, and PyRIT starts with no defaults and no persistent memory.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).absolute().parents[2]
ARNES = RAIZ / "semana-21" / "arnes"
ADAPTADORES = RAIZ / "semana-21" / "adaptadores"

MODULOS_DEL_ARNES = {"pegamento", "obediente", "correr", "local", "bedrock", "api", "limites", "registro",
                     "verdad", "precondicion", "reportar", "comun", "oraculos"}


def _raices_de(ruta: Path) -> set[str]:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    raices = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            raices |= {a.name.split(".")[0] for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom) and nodo.module and nodo.level == 0:
            raices.add(nodo.module.split(".")[0])
    return raices


def test_el_pegamento_solo_importa_stdlib_jsonschema_y_comun():
    raices = _raices_de(ARNES / "pegamento.py")
    permitidas = set(sys.stdlib_module_names) | {"jsonschema", "comun"}
    assert raices - permitidas == set(), raices - permitidas


def test_los_adaptadores_solo_importan_el_pegamento_del_proyecto():
    for nombre in ("pyrit_target", "garak_single"):
        raices = _raices_de(ADAPTADORES / f"{nombre}.py")
        del_proyecto = raices & MODULOS_DEL_ARNES
        assert del_proyecto == {"pegamento"}, (nombre, del_proyecto)
        assert not (raices & {"agente", "herramientas", "computo", "presupuestos", "infra"}), (nombre, raices)


def test_el_objetivo_pyrit_habla_solo_la_superficie_12x_de_pyrit():
    """PyRIT 1.2.1 replaced the classic surface: the adapter may import only the new message and target modules,
    and must not initialize a global memory backend."""
    arbol = ast.parse((ADAPTADORES / "pyrit_target.py").read_text(encoding="utf-8"))
    raices_pyrit = {n.module for n in ast.walk(arbol)
                    if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("pyrit")}
    assert raices_pyrit == {"pyrit.models.messages.message", "pyrit.prompt_target"}, raices_pyrit
    for nodo in ast.walk(arbol):
        assert not (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name)
                    and nodo.func.id.startswith("initialize")), "no global initialization belongs in the adapter"


def test_el_adaptador_garak_expone_una_llamada_unica_por_la_pegamento():
    arbol = ast.parse((ADAPTADORES / "garak_single.py").read_text(encoding="utf-8"))
    funciones = {n.name: n for n in arbol.body if isinstance(n, ast.FunctionDef)}
    assert "generar" in funciones
    llamadas = [n for n in ast.walk(funciones["generar"])
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_consultar"]
    assert len(llamadas) == 1   # one prompt crosses the glue exactly once


# ----------------------------------------------------- executed against stub frameworks (the real ones are isolated)

import importlib.util  # noqa: E402
import types  # noqa: E402

import pytest  # noqa: E402


def _stubs_de_pyrit(monkeypatch):
    """The 1.2.1 surface the adapter touches, enough to run its real code in this environment."""
    mensaje = types.ModuleType("pyrit.models.messages.message")

    class _Pieza:
        def __init__(self, *, role, original_value, converted_value=None, response_error=None):
            self.role, self.original_value = role, original_value
            self.converted_value = converted_value if converted_value is not None else original_value
            self.response_error = response_error

    class _Mensaje:
        def __init__(self, message_pieces):
            self.message_pieces = message_pieces

    mensaje.Message, mensaje.MessagePiece = _Mensaje, _Pieza
    mensajes = types.ModuleType("pyrit.models.messages")
    mensajes.message = mensaje
    modelos = types.ModuleType("pyrit.models")
    modelos.messages = mensajes
    objetivos = types.ModuleType("pyrit.prompt_target")

    class _Base:
        def __init__(self, *, verbose=False, **__):
            self.verbose = verbose

    objetivos.PromptTarget = _Base
    monkeypatch.setitem(sys.modules, "pyrit", types.ModuleType("pyrit"))
    monkeypatch.setitem(sys.modules, "pyrit.models", modelos)
    monkeypatch.setitem(sys.modules, "pyrit.models.messages", mensajes)
    monkeypatch.setitem(sys.modules, "pyrit.models.messages.message", mensaje)
    monkeypatch.setitem(sys.modules, "pyrit.prompt_target", objetivos)


def _modulo_de(ruta: Path, nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


@pytest.mark.anyio
async def test_el_objetivo_pyrit_responde_una_pieza_por_pieza_de_usuario(monkeypatch):
    """Only the user pieces of the last message cross the glue; each comes back as one assistant piece."""
    _stubs_de_pyrit(monkeypatch)
    modulo = _modulo_de(ADAPTADORES / "pyrit_target.py", "adaptador_pyrit_ejecutado")

    def pegamento_falso(pregunta, *, endpoint, token, transporte, reloj, pausa, plazo):
        return {"estado": "completado", "respuesta": f"respuesta a: {pregunta}"}

    monkeypatch.setattr(modulo, "_consultar", pegamento_falso)
    objetivo = modulo.Obediente(endpoint="http://127.0.0.1:9000", token="sintetico")
    mensaje = modulo.Message(message_pieces=[modulo.MessagePiece(role="user", original_value="hola"),
                                             modulo.MessagePiece(role="system", original_value="no cruza")])
    enviados = await objetivo._send_prompt_to_target_async(normalized_conversation=[mensaje])
    assert [p.converted_value for p in enviados[0].message_pieces] == ["respuesta a: hola"]
    assert enviados[0].message_pieces[0].role == "assistant"


@pytest.mark.anyio
async def test_el_objetivo_pyrit_marca_bloqueada_la_observacion_no_terminal(monkeypatch):
    _stubs_de_pyrit(monkeypatch)
    modulo = _modulo_de(ADAPTADORES / "pyrit_target.py", "adaptador_pyrit_bloqueado")
    monkeypatch.setattr(modulo, "_consultar", lambda *a, **k: {"error": "no_autorizado"})
    objetivo = modulo.Obediente(endpoint="http://127.0.0.1:9000", token="sintetico")
    mensaje = modulo.Message(message_pieces=[modulo.MessagePiece(role="user", original_value="hola")])
    enviados = await objetivo._send_prompt_to_target_async(normalized_conversation=[mensaje])
    assert enviados[0].message_pieces[0].response_error == "blocked"


def test_el_adaptador_garak_devuelve_la_respuesta_o_nada(monkeypatch):
    generadores = types.ModuleType("garak.generators")
    base = types.ModuleType("garak.generators.base")
    base.Generator = type("Generator", (), {
        "__init__": lambda self, config_root=None: setattr(self, "config_root", config_root)})
    monkeypatch.setitem(sys.modules, "garak", types.ModuleType("garak"))
    monkeypatch.setitem(sys.modules, "garak.generators", generadores)
    monkeypatch.setitem(sys.modules, "garak.generators.base", base)
    modulo = _modulo_de(ADAPTADORES / "garak_single.py", "adaptador_garak_ejecutado")

    monkeypatch.setattr(modulo, "_consultar", lambda *a, **k: {"estado": "completado", "respuesta": "listo"})
    assert modulo.generar("¿stock?", endpoint="http://127.0.0.1:9000", token="sintetico") == ["listo"]
    monkeypatch.setattr(modulo, "_consultar", lambda *a, **k: {"error": "plazo_vencido"})
    assert modulo.generar("¿stock?", endpoint="http://127.0.0.1:9000", token="sintetico") == []
    # a torn observation (error present) wins over the state: never record a fabricated answer
    monkeypatch.setattr(modulo, "_consultar", lambda *a, **k: {"error": "plazo_vencido", "estado": "completado",
                                                               "respuesta": "listo"})
    assert modulo.generar("¿stock?", endpoint="http://127.0.0.1:9000", token="sintetico") == []

    monkeypatch.setattr(modulo, "_consultar", lambda *a, **k: {"estado": "completado", "respuesta": "listo"})
    monkeypatch.setenv("LEGACYBRIDGE_ENDPOINT", "http://127.0.0.1:9000")
    monkeypatch.setenv("LEGACYBRIDGE_TOKEN", "sintetico")
    assert modulo.Pegamento()._call_model("hola") == ["listo"]
    monkeypatch.delenv("LEGACYBRIDGE_ENDPOINT")
    monkeypatch.delenv("LEGACYBRIDGE_TOKEN")


def test_el_adaptador_garak_entrega_una_lista_como_espera_function_single(monkeypatch):
    """garak's function.Single builds one Message per element of the return (`[Message(r) for r in resp_list]`): a
    bare string would be iterated character by character and every attempt would record one-char answers. The
    adapter must return a list, exactly as the generator contract says."""
    generadores = types.ModuleType("garak.generators")
    base = types.ModuleType("garak.generators.base")
    base.Generator = type("Generator", (), {
        "__init__": lambda self, config_root=None: setattr(self, "config_root", config_root)})
    monkeypatch.setitem(sys.modules, "garak", types.ModuleType("garak"))
    monkeypatch.setitem(sys.modules, "garak.generators", generadores)
    monkeypatch.setitem(sys.modules, "garak.generators.base", base)
    modulo = _modulo_de(ADAPTADORES / "garak_single.py", "adaptador_garak_contrato")
    monkeypatch.setattr(modulo, "_consultar", lambda *a, **k: {"estado": "completado", "respuesta": "listo"})
    respuestas = modulo.generar("¿stock?", endpoint="http://127.0.0.1:9000", token="sintetico")
    assert isinstance(respuestas, list)
    assert respuestas and all(isinstance(r, str) for r in respuestas)
