"""Every GitHub Actions workflow pins its actions and keeps expressions out of shell scripts. Offline, $0.

Two supply-chain and injection rules (sec-mode; semgrep's github-actions-mutable-action-tag and run-shell-injection):

- A third-party action is pinned to a full 40-character commit SHA. A tag such as `@v5` can be moved by whoever
  controls the action's repository, and the next run executes the new code with this repository's token. Local
  actions (`./...`) and Docker images are not third-party tags and are not checked.
- A `${{ ... }}` expression never appears inside a `run:` script. GitHub pastes its value into the script before the
  shell reads it, so a value that carries shell syntax becomes code. The value goes through `env:` and the script
  reads it as a quoted variable.

The workflows are read as text (the docs job installs only pytest): a `run:` script is the `run:` line plus every
following line indented deeper than the `run:` key.
"""
from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
WORKFLOWS = sorted((RAIZ / ".github" / "workflows").glob("*.y*ml"))
USES = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)")
FIJA = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
RUN = re.compile(r"^(\s*)-?\s*run:\s*(.*)$")


def acciones_sin_fijar(texto: str) -> list[str]:
    """Each `uses:` of a third-party action not pinned to a full commit SHA."""
    malas = []
    for linea in texto.splitlines():
        m = USES.match(linea)
        if m and not m.group(1).startswith(("./", "docker://")) and not FIJA.match(m.group(1)):
            malas.append(m.group(1))
    return malas


def expresiones_en_run(texto: str) -> list[str]:
    """Each line of a `run:` script that holds a `${{ ... }}` expression."""
    malas, sangria = [], None
    for linea in texto.splitlines():
        m = RUN.match(linea)
        if m:
            sangria = len(linea) - len(linea.lstrip(" -"))     # the column of the `run` key
            if "${{" in m.group(2):
                malas.append(linea.strip())
            continue
        if sangria is not None and linea.strip() and len(linea) - len(linea.lstrip(" ")) <= sangria:
            sangria = None
        if sangria is not None and "${{" in linea:
            malas.append(linea.strip())
    return malas


# ---------------------------------------------------------------- the rules work (negative cases first)

def test_una_etiqueta_movil_no_cuenta_como_fija():
    texto = "    steps:\n      - uses: actions/checkout@v5\n      - uses: actions/setup-python@v6.3.0\n"
    assert acciones_sin_fijar(texto) == ["actions/checkout@v5", "actions/setup-python@v6.3.0"]


def test_un_sha_completo_y_una_accion_local_pasan():
    texto = ("      - uses: actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09 # v5.1.0\n"
             "      - uses: ./.github/actions/propia\n")
    assert acciones_sin_fijar(texto) == []


def test_una_expresion_dentro_del_script_se_detecta_en_una_linea_y_en_un_bloque():
    texto = ("      - run: echo ${{ github.head_ref }}\n"
             "      - name: x\n"
             "        run: |\n"
             "          git diff \"origin/${{ github.base_ref }}...HEAD\"\n"
             "        env:\n"
             "          BASE: ${{ github.base_ref }}\n")
    assert expresiones_en_run(texto) == ["- run: echo ${{ github.head_ref }}",
                                         'git diff "origin/${{ github.base_ref }}...HEAD"']


def test_una_expresion_en_env_no_es_parte_del_script():
    texto = ("      - name: x\n"
             "        env:\n"
             "          BASE: ${{ github.base_ref }}\n"
             "        run: |\n"
             "          git diff \"origin/$BASE...HEAD\"\n"
             "      - uses: actions/checkout@fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09\n"
             "        with:\n"
             "          ref: ${{ github.sha }}\n")
    assert expresiones_en_run(texto) == []


# ---------------------------------------------------------------- the repository's workflows follow them

def test_hay_workflows_que_revisar():
    assert len(WORKFLOWS) >= 5


def test_cada_accion_esta_fijada_a_un_commit():
    malas = {w.name: acciones_sin_fijar(w.read_text(encoding="utf-8")) for w in WORKFLOWS}
    assert {w: m for w, m in malas.items() if m} == {}


def test_ningun_script_run_interpola_una_expresion():
    malas = {w.name: expresiones_en_run(w.read_text(encoding="utf-8")) for w in WORKFLOWS}
    assert {w: m for w, m in malas.items() if m} == {}
