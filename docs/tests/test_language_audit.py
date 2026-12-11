"""docs/language_audit.py measures the repository, not its own output. Offline, $0, standard library only.

The generated inventory of docs/language-audit.md quotes the Spanish the audit found in other files, and the TSV next
to it lists their Spanish flags. Measured as prose, they made the audit list itself as a file to translate, and the
inventory needed two runs to stop changing. Each test builds a small repository in a temporary folder.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs"))
import language_audit as la  # noqa: E402  (standard library only)

SPANISH = "El inventario se cuenta en el almacén y la tienda lo revisa cada semana."
FILES = {
    "notas.md": f"# Notes\n\n{SPANISH}\n",
    # A script that names the inventory markers: it is code, and its Spanish comment between them is still measured.
    # Its flags: two Spanish ones, and the English ones of docs/check_figures.py and docs/language_audit.py.
    "herramienta.py": (
        "import argparse\n"
        f"BEGIN = {la.BEGIN!r}\n"
        f"# {SPANISH}\n"
        f"END = {la.END!r}\n"
        + "".join(f'argparse.ArgumentParser().add_argument("{f}")\n'
                  for f in ("--si", "--todo", "--base", "--head", "--check", "--markdown"))
    ),
    # Spanish evaluation data and recorded evidence, each folder described by an English README, and a data guide.
    "corpus/preguntas.jsonl": '{"pregunta": "' + SPANISH + '"}\n',
    "corpus/README.md": "# Corpus\n\nEvery file in this folder is a question that the agent answers.\n",
    "corridas/corrida.json": '{"answer": "ok"}\n',
    "corridas/README.md": "# Runs\n\nEach file is one recorded run, as it was written.\n",
    "docs/data/semana-01.md": "# Week 1 data\n\nThe data of week 1, described in English.\n",
    "docs/language-audit.md": f"# Language audit\n\nEvery file is listed below, by class.\n\n{la.BEGIN}\n{la.END}\n",
    "docs/language-audit-files.tsv": "",
    # Test code that takes flags, in a tests/ folder and by its name: still test code, not a command.
    "tests/ayudante.py": "import argparse\n",
    "test_herramienta.py": "import argparse\n",
    # Binary files outside any data or evidence folder: a PDF (not UTF-8, as real ones are) and an image.
    "informe.pdf": b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n",
    "logo.png": b"\x89PNG\r\n\x1a\n",
}


def a_repository(tmp_path: Path) -> Path:
    for name, content in FILES.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    for argv in (["git", "init", "-q"], ["git", "add", "."]):
        subprocess.run(argv, cwd=tmp_path, check=True, capture_output=True)
    return tmp_path


def audit(repo: Path, flag: str, monkeypatch, capsys) -> int:
    """Run the CLI on the small repository, as `python3 docs/language_audit.py <flag> docs/language-audit.md`."""
    monkeypatch.setattr(la, "ROOT", repo)
    monkeypatch.setattr(sys, "argv", ["language_audit.py", flag, str(repo / "docs" / "language-audit.md")])
    code = la.main()
    capsys.readouterr()
    return code


def tsv_column(repo: Path, column: int) -> dict[str, str]:
    rows = (repo / "docs" / "language-audit-files.tsv").read_text(encoding="utf-8").splitlines()[1:]
    return {r.split("\t")[0]: r.split("\t")[column] for r in rows}


def listed_with_spanish_prose(repo: Path) -> list[str]:
    doc = (repo / "docs" / "language-audit.md").read_text(encoding="utf-8")
    table = doc.split("### Class A and D files with Spanish prose", 1)[1].split("\n### ", 1)[0]
    return re.findall(r"^\| `([^`]+)` \|", table, re.M)


def test_one_run_brings_the_inventory_up_to_date(tmp_path, monkeypatch, capsys):
    repo = a_repository(tmp_path)
    assert audit(repo, "--check", monkeypatch, capsys) == 1      # the empty inventory is out of date
    assert audit(repo, "--markdown", monkeypatch, capsys) == 0
    assert audit(repo, "--check", monkeypatch, capsys) == 0      # one run is enough


def test_the_audit_does_not_list_its_own_output_as_spanish_prose(tmp_path, monkeypatch, capsys):
    repo = a_repository(tmp_path)
    for _ in range(2):   # the second run reads what the first one wrote
        audit(repo, "--markdown", monkeypatch, capsys)
    assert listed_with_spanish_prose(repo) == ["herramienta.py", "notas.md"]


def test_only_spanish_flags_are_marked_as_spanish(tmp_path, monkeypatch, capsys):
    repo = a_repository(tmp_path)
    audit(repo, "--markdown", monkeypatch, capsys)
    assert tsv_column(repo, 6)["herramienta.py"] == "--si --todo"


def test_documentation_is_class_a_even_inside_a_data_or_evidence_folder(tmp_path, monkeypatch, capsys):
    repo = a_repository(tmp_path)
    audit(repo, "--markdown", monkeypatch, capsys)
    cls = tsv_column(repo, 2)
    assert {f: cls[f] for f in ("corpus/README.md", "corridas/README.md", "docs/data/semana-01.md",
                                "corpus/preguntas.jsonl", "corridas/corrida.json")} == {
        "corpus/README.md": "A", "corridas/README.md": "A", "docs/data/semana-01.md": "A",
        "corpus/preguntas.jsonl": "B", "corridas/corrida.json": "C"}


def test_test_code_is_class_a_even_when_it_takes_flags(tmp_path, monkeypatch, capsys):
    repo = a_repository(tmp_path)
    audit(repo, "--markdown", monkeypatch, capsys)
    cls = tsv_column(repo, 2)
    assert {f: cls[f] for f in ("herramienta.py", "tests/ayudante.py", "test_herramienta.py")} == {
        "herramienta.py": "D", "tests/ayudante.py": "A", "test_herramienta.py": "A"}


def test_a_pdf_is_evidence_wherever_it_lives_and_a_loose_image_has_no_class(tmp_path, monkeypatch, capsys):
    repo = a_repository(tmp_path)
    audit(repo, "--markdown", monkeypatch, capsys)
    cls = tsv_column(repo, 2)
    assert {f: cls[f] for f in ("informe.pdf", "logo.png")} == {"informe.pdf": "C", "logo.png": "-"}
