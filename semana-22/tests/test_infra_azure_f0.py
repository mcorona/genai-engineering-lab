"""Week 22, activity 8: azure_f0.sh with a fake Azure CLI ($0, no cloud).

It simulates by default, creates only free-tier resources, deletes only the group it tagged, purges what Azure keeps after a
deletion, and never prints an identifier.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

GUION = Path(__file__).absolute().parents[2] / "semana-22" / "infra" / "azure_f0.sh"
SUSCRIPCION = "11111111-2222-3333-4444-555555555555"
PERSONA = "99999999-8888-7777-6666-555555555555"

# The fake records its arguments and answers from the files of $ESTADO. A file named "falla" makes the matching command fail.
AZ = r"""#!/usr/bin/env bash
echo "$*" >> "$ESTADO/llamadas"
if [[ -f "$ESTADO/falla" && "$*" == *"$(cat "$ESTADO/falla")"* ]]; then echo "error in $SUSCRIPCION" >&2; exit 1; fi
case "$*" in
  "account show"*) echo "$SUSCRIPCION" ;;
  "ad signed-in-user show"*) echo "$PERSONA" ;;
  "group exists"*) if [[ -f "$ESTADO/grupo" ]]; then echo true; else echo false; fi ;;
  "group show"*) cat "$ESTADO/grupo" ;;
  "group create"*) echo semana22 > "$ESTADO/grupo" ;;
  "group delete"*) rm "$ESTADO/grupo"; if [[ -f "$ESTADO/cuentas" ]]; then mv "$ESTADO/cuentas" "$ESTADO/borradas"; fi ;;
  "cognitiveservices account create"*) echo "$*" | sed -E 's/.*--name ([^ ]+).*/\1/' >> "$ESTADO/cuentas" ;;
  "cognitiveservices account list-deleted"*) cat "$ESTADO/borradas" 2>/dev/null || true ;;
  "cognitiveservices account list"*) cat "$ESTADO/cuentas" 2>/dev/null || true ;;
  "cognitiveservices account purge"*) n="$(echo "$*" | sed -E 's/.*--name ([^ ]+).*/\1/')"
     grep -v "^$n$" "$ESTADO/borradas" > "$ESTADO/b2" || true; mv "$ESTADO/b2" "$ESTADO/borradas" ;;
esac
"""


@pytest.fixture
def correr(tmp_path):
    binarios = tmp_path / "bin"
    binarios.mkdir()
    falso = binarios / "az"
    falso.write_text(AZ, encoding="utf-8")
    falso.chmod(0o700)

    def _correr(*argumentos):
        entorno = {**os.environ, "PATH": f"{binarios}:{os.environ['PATH']}", "ESTADO": str(tmp_path),
                   "SUSCRIPCION": SUSCRIPCION, "PERSONA": PERSONA, "S22_ESPERA_S": "0"}
        return subprocess.run(["bash", str(GUION), *argumentos], env=entorno, capture_output=True, text=True, timeout=60)

    _correr.estado = tmp_path
    return _correr


def _llamadas(correr) -> str:
    ruta = correr.estado / "llamadas"
    return ruta.read_text(encoding="utf-8") if ruta.exists() else ""


@pytest.mark.parametrize("argumentos", [(), ("--borrar",)])
def test_sin_si_no_llama_a_azure(correr, argumentos):
    r = correr(*argumentos)
    assert r.returncode == 0 and "Simulation" in r.stdout and _llamadas(correr) == ""


def test_un_argumento_desconocido_se_rechaza(correr):
    assert correr("--todo").returncode == 2 and _llamadas(correr) == ""


def test_crea_dos_recursos_gratuitos_y_el_permiso_sin_leer_llaves(correr):
    r = correr("--si")
    llamadas = _llamadas(correr)
    creadas = [x for x in llamadas.splitlines() if x.startswith("cognitiveservices account create")]
    assert r.returncode == 0, r.stderr
    assert len(creadas) == 2 and all("--sku F0" in x and "--custom-domain" in x for x in creadas)
    assert ["ContentSafety" in x for x in creadas] == [True, False] and "TextAnalytics" in creadas[1]
    assert "role assignment create" in llamadas and "Cognitive Services User" in llamadas and "/resourceGroups/" in llamadas
    assert "keys" not in llamadas and "ready" in r.stdout


def test_se_puede_repetir_sin_crear_otros(correr):
    correr("--si")
    assert correr("--si").returncode == 0
    assert len((correr.estado / "cuentas").read_text(encoding="utf-8").splitlines()) == 2


def test_no_toca_un_grupo_que_no_es_suyo(correr):
    (correr.estado / "grupo").write_text("otro\n", encoding="utf-8")
    for argumentos in (("--si",), ("--borrar", "--si")):
        assert correr(*argumentos).returncode == 1
    assert "group delete" not in _llamadas(correr) and "account create" not in _llamadas(correr)


def test_borra_el_grupo_y_purga_lo_que_azure_guarda(correr):
    correr("--si")
    r = correr("--borrar", "--si")
    assert r.returncode == 0, r.stderr
    assert not (correr.estado / "grupo").exists() and (correr.estado / "borradas").read_text(encoding="utf-8") == ""
    assert _llamadas(correr).count("account purge") == 2 and '"quedan": "nada"' in r.stdout


def test_repetir_el_borrado_termina_en_nada(correr):
    r = correr("--borrar", "--si")
    assert r.returncode == 0 and '"quedan": "nada"' in r.stdout and "group delete" not in _llamadas(correr)


def test_si_la_purga_falla_no_dice_nada(correr):
    correr("--si")
    (correr.estado / "falla").write_text("account purge", encoding="utf-8")
    r = correr("--borrar", "--si")
    assert r.returncode == 1 and '"nada"' not in r.stdout


def test_si_una_lectura_falla_no_concluye_que_no_queda_nada(correr):
    (correr.estado / "falla").write_text("list-deleted", encoding="utf-8")
    r = correr("--borrar", "--si")
    assert r.returncode == 1 and '"nada"' not in r.stdout


def test_ningun_identificador_llega_a_la_consola(correr):
    (correr.estado / "falla").write_text("role assignment", encoding="utf-8")
    fallo = correr("--si")
    (correr.estado / "falla").unlink()
    bien, borrado = correr("--si"), correr("--borrar", "--si")
    assert fallo.returncode != 0
    for r in (fallo, bien, borrado):
        assert SUSCRIPCION not in r.stdout + r.stderr and PERSONA not in r.stdout + r.stderr
