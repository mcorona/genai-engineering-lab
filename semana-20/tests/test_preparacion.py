"""Week 20, preparation: offline tests ($0, no AWS, no model).

The plan's structure, the pins, the CI paths that make `regresion` run this week, the readiness check in CI mode,
and that the folder holds no personal data.
"""
from __future__ import annotations

import importlib.util
import json
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
S20 = RAIZ / "semana-20"
PLAN = S20 / "Fas5Sema20.md"
VERSIONES = json.loads((S20 / "preparar" / "versiones.json").read_text(encoding="utf-8"))
PIN = re.compile(r"^\d+\.\d+(\.\d+|b\d+)$")   # exact: X.Y.Z, or X.YbN (the OpenTelemetry pre-releases of week 17)
FLUJO = RAIZ / ".github" / "workflows" / "eval-semana-20.yml"


def cargar(ruta: Path, nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def actividades(plan: Path = PLAN) -> dict[str, str]:
    """The plan's activities by title (week 21's test passes its own plan)."""
    seccion = plan.read_text(encoding="utf-8").split("## Activities", 1)[1].split("\n## ", 1)[0]
    partes = re.split(r"^### ", seccion, flags=re.M)[1:]
    return {p.split("\n", 1)[0]: p for p in partes}


# ---------- plan ----------

def test_plan_sin_seccion_de_traspaso():
    texto = PLAN.read_text(encoding="utf-8")
    assert "## Para Claude CLI" not in texto
    assert "Primer mensaje sugerido" not in texto


def test_plan_tiene_diez_actividades_con_time_cost_y_aip():
    acts = actividades()
    assert [t.split(".", 1)[0] for t in acts] == [str(n) for n in range(1, 11)], list(acts)
    for titulo, cuerpo in acts.items():
        assert re.search(r"^- \*\*Time:\*\* ~\d+(\.\d+)? h", cuerpo, re.M), f"no Time: {titulo}"
        assert "**Cost:** " in cuerpo, f"no Cost: {titulo}"
        assert re.search(r"^- \*\*AIP-C01:\*\* .*\bD[1-5]\b", cuerpo, re.M), f"no AIP-C01 domain: {titulo}"


def test_plan_criterio_20_y_regla_de_la_semana_10():
    texto = PLAN.read_text(encoding="utf-8")
    assert "**Criterion 20 (root README):**" in texto
    assert "week 10 rule" in texto


def test_plan_no_compra_throughput_aprovisionado():
    cuerpo = actividades()["6. Capacity: throttling, quotas and provisioned throughput"]
    assert "Nothing is bought." in cuerpo
    assert "H2 and H10" in cuerpo


# ---------- pins ----------

def _grupo(nombre: str) -> list[str]:
    pyproject = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
    return re.findall(r'"([^"]+)"', pyproject.split(f"{nombre} = [", 1)[1].split("\n]", 1)[0])


def test_grupo_semana20_pins_exactos_y_igual_a_versiones_json():
    entradas = _grupo("semana20")
    assert entradas == [f"{p}=={v}" for p, v in VERSIONES["python"].items()]
    for p, v in VERSIONES["python"].items():
        assert PIN.match(v), f"{p} is not an exact pin: {v}"


def test_pines_vienen_de_grupos_ya_verificados():
    for paquete, version in VERSIONES["python"].items():
        origen = VERSIONES["origen"][paquete]
        assert f"{paquete}=={version}" in _grupo(origen), f"{paquete}=={version} is not in the {origen} group"


def test_uv_lock_tiene_el_grupo_semana20():
    lock = (RAIZ / "uv.lock").read_text(encoding="utf-8")
    assert "semana20 = [" in lock
    assert re.search(r'name = "opentelemetry-sdk"\nversion = "1\.45\.2"', lock)


def test_versiones_no_usan_etiquetas_flotantes():
    texto = json.dumps(VERSIONES["python"])
    for palabra in ('"latest"', '"stable"', '">=', '"^', '"~', '"*"'):
        assert palabra not in texto


# ---------- CI ----------

def test_regresion_incluye_semana20():
    flujo = (RAIZ / ".github" / "workflows" / "evals-semana-06.yml").read_text(encoding="utf-8")
    assert '"semana-20/**"' in flujo.split("paths:", 1)[1].split("jobs:", 1)[0]
    assert "regresion:" in flujo


def test_eval_semana_20_sin_aws_sin_skips_y_con_los_pines():
    flujo = FLUJO.read_text(encoding="utf-8")
    assert not re.search(r"aws-actions|AWS_|aws configure|aws sts|aws login|secrets\.", flujo)
    assert "verificar_entorno.py --ci" in flujo and "semana-20/tests" in flujo
    assert 'grep -q "SKIPPED"' in flujo
    for paquete, version in VERSIONES["python"].items():
        assert f'"{paquete}=={version}"' in flujo


def test_verificar_entorno_ci_sin_aws():
    r = subprocess.run([sys.executable, str(S20 / "preparar" / "verificar_entorno.py"), "--ci"],
                       capture_output=True, text=True, timeout=120)
    informe = json.loads(r.stdout)
    assert informe["modo"] == "ci"
    assert informe["linea_base_semana19"]["ok"] and informe["linea_base_semana19"]["con_costo"] == 19
    assert all(informe["traspaso"].values()), informe["traspaso"]
    assert all(informe["rutas_ci"].values()), informe["rutas_ci"]
    assert "sesiones" not in informe and "sintesis_semana19" not in informe
    # The pins are only installed in CI (the semana20 group); locally the rest must still pass.
    if all(p["ok"] for p in informe["paquetes_python"].values()):
        assert r.returncode == 0 and informe["ok"] is True


def test_linea_base_detecta_lineas_malas(tmp_path):
    V = cargar(S20 / "preparar" / "verificar_entorno.py", "verificar_entorno_s20")
    ruta = tmp_path / "b.jsonl"
    ruta.write_text('{"id": "x"}\nno es json\n', encoding="utf-8")
    r = V.linea_base(ruta)
    assert r["ok"] is False and r["lineas_malas"] == [1, 2]
    assert V.linea_base(tmp_path / "no.jsonl") == {"ok": False, "motivo": "no existe"}


# ---------- higiene ----------

CORREO = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
RUTAS = re.compile(r"/Users/|/home/")
_FIRMA_PNG = b"\x89PNG\r\n\x1a\n"
_METADATOS_PNG = {b"tEXt", b"zTXt", b"iTXt", b"eXIf"}


def _metadatos_png(datos: bytes) -> str | None:
    """The text a PNG's metadata chunks carry (an email or a path can hide there); None if the file is not well
    formed, so the caller reads it whole. The image data (IDAT) is compressed pixels: never read as text."""
    textos, i = [], len(_FIRMA_PNG)
    while i + 12 <= len(datos):
        largo, tipo = struct.unpack(">I", datos[i:i + 4])[0], datos[i + 4:i + 8]
        cuerpo = datos[i + 8:i + 8 + largo]
        if len(cuerpo) != largo or struct.unpack(">I", datos[i + 8 + largo:i + 12 + largo])[0] != zlib.crc32(tipo + cuerpo):
            return None
        if tipo in _METADATOS_PNG:
            textos.append(_texto_del_bloque(tipo, cuerpo))
        i += 12 + largo
    return "\n".join(textos) if i == len(datos) else None


def _texto_del_bloque(tipo: bytes, cuerpo: bytes) -> str:
    clave, _, resto = cuerpo.partition(b"\x00")
    if tipo == b"zTXt":
        resto = zlib.decompress(resto[1:])
    elif tipo == b"iTXt" and resto[:1] == b"\x01":
        resto = zlib.decompress(resto[2:].split(b"\x00", 2)[2])
    elif tipo == b"eXIf":
        resto = cuerpo
    return (clave + b" " + resto).decode("utf-8", errors="ignore")


def _texto_a_revisar(ruta: Path) -> str:
    datos = ruta.read_bytes()
    if datos.startswith(_FIRMA_PNG):
        metadatos = _metadatos_png(datos)
        if metadatos is not None:
            return metadatos
    return datos.decode("utf-8", errors="ignore")


def _png(*bloques: tuple[bytes, bytes]) -> bytes:
    """A PNG built by hand: the signature, then each (type, data) chunk with its CRC."""
    salida = b"\x89PNG\r\n\x1a\n"
    for tipo, datos in bloques:
        salida += struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))
    return salida


_IHDR = (b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))


def test_un_correo_en_los_pixeles_comprimidos_de_un_png_no_cuenta(tmp_path):
    ruta = tmp_path / "a.png"
    ruta.write_bytes(_png(_IHDR, (b"IDAT", b"Q@Jt..Kx W@M.0wu"), (b"IEND", b"")))
    assert not CORREO.search(_texto_a_revisar(ruta))


@pytest.mark.parametrize("bloque", [
    (b"tEXt", b"Author\x00someone@example.com"),
    (b"zTXt", b"Comment\x00\x00" + zlib.compress(b"someone@example.com")),
    (b"iTXt", b"XML:com.adobe.xmp\x00\x01\x00\x00\x00" + zlib.compress(b"<x>someone@example.com</x>")),
    (b"iTXt", b"Description\x00\x00\x00\x00\x00someone@example.com"),
    (b"eXIf", b"MM\x00*someone@example.com"),
])
def test_un_correo_en_los_metadatos_de_un_png_si_cuenta(tmp_path, bloque):
    ruta = tmp_path / "a.png"
    ruta.write_bytes(_png(_IHDR, bloque, (b"IDAT", b"\x00"), (b"IEND", b"")))
    assert CORREO.search(_texto_a_revisar(ruta))


def test_un_png_roto_se_lee_entero(tmp_path):
    ruta = tmp_path / "a.png"
    ruta.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\xff\xffIDAT someone@example.com")
    assert CORREO.search(_texto_a_revisar(ruta))


def test_lo_que_sigue_al_ultimo_bloque_de_un_png_se_lee(tmp_path):
    ruta = tmp_path / "a.png"
    ruta.write_bytes(_png(_IHDR, (b"IDAT", b"\x00"), (b"IEND", b"")) + b"x@y.zz")   # under one chunk header
    assert CORREO.search(_texto_a_revisar(ruta))


def test_un_archivo_de_texto_se_lee_entero(tmp_path):
    ruta = tmp_path / "a.md"
    ruta.write_text("write to someone@example.com from /Users/someone", encoding="utf-8")
    texto = _texto_a_revisar(ruta)
    assert CORREO.search(texto) and RUTAS.search(texto)


def _datos_personales(carpeta: str, propio: Path) -> list[str]:
    """The files of `carpeta` (tracked, or new and not ignored) that hold an email or a personal path. `propio`, the
    test file that writes the patterns, is skipped. Week 21's test reuses it for its own folder."""
    r = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", carpeta],
                       cwd=RAIZ, capture_output=True, text=True, timeout=60)
    hallados = []
    for f in r.stdout.split():
        ruta = RAIZ / f
        if not ruta.is_file() or "__pycache__" in ruta.parts or ruta.resolve() == propio.resolve():
            continue
        texto = _texto_a_revisar(ruta)
        if CORREO.search(texto):
            hallados.append(f"email in {f}")
        if RUTAS.search(texto):
            hallados.append(f"personal path in {f}")
    return hallados


def test_semana20_sin_correos_ni_rutas_personales():
    assert _datos_personales("semana-20", Path(__file__)) == []


def test_los_datos_personales_se_nombran_con_su_archivo(tmp_path, monkeypatch):
    """The helper reports each file with what it holds, and skips the file that writes the patterns."""
    (tmp_path / "s").mkdir()
    (tmp_path / "s" / "correo.md").write_text("someone@example.com", encoding="utf-8")
    (tmp_path / "s" / "ruta.md").write_text("/home/someone", encoding="utf-8")
    (tmp_path / "s" / "limpio.md").write_text("nothing here", encoding="utf-8")
    (tmp_path / "s" / "propio.py").write_text("x@y.zz /Users/", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=60)
    monkeypatch.setitem(globals(), "RAIZ", tmp_path)
    assert _datos_personales("s", tmp_path / "s" / "propio.py") == ["email in s/correo.md", "personal path in s/ruta.md"]


SIGUE_ENLACES = re.compile(r"Path\(__file__\)\.resolve\(\)\.parents")


def _pruebas_que_siguen_enlaces(carpeta: Path) -> list[str]:
    """The test files of `carpeta` that locate the tree with Path(__file__).resolve(); week 21's test reuses it."""
    return [p.name for p in sorted(carpeta.glob("*.py")) if SIGUE_ENLACES.search(p.read_text(encoding="utf-8"))]


def test_las_pruebas_ubican_el_arbol_sin_seguir_enlaces():
    """mutator runs the tests in a worker tree where every file is a symlink to the repository except the mutated
    copy. A test that locates the tree with Path(__file__).resolve() follows its own symlink back to the repository,
    loads the original module, and no mutant can die. Path(__file__).absolute() stays in the worker's tree."""
    assert _pruebas_que_siguen_enlaces(S20 / "tests") == []


def test_una_prueba_que_sigue_enlaces_se_nombra(tmp_path):
    sigue = "RAIZ = Path(__file__)." + "resolve().parents[2]\n"   # split, so this file does not match its own scan
    (tmp_path / "test_a.py").write_text(sigue, encoding="utf-8")
    (tmp_path / "test_b.py").write_text("RAIZ = Path(__file__).absolute().parents[2]\n", encoding="utf-8")
    assert _pruebas_que_siguen_enlaces(tmp_path) == ["test_a.py"]
