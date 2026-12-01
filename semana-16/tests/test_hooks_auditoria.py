"""Hooks and subagents of legacy-schema-audit (activity 4), no API: scripted inputs to each hook (allow / block,
exit codes, a valid log) and each subagent's tool list as enforced by the guard."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN = Path(__file__).resolve().parents[1] / "legacy-schema-audit"
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))
import comun  # noqa: E402

P = "mcp__plugin_legacy-schema-audit_legacy-sql__"
R = "mcp__legado-remoto__"
DSN = os.environ.get("PG_DSN")
ADMIN = os.environ.get("PG_ADMIN_DSN")


def correr(script: str, evento, estado: Path, env=None) -> subprocess.CompletedProcess:
    entrada = evento if isinstance(evento, str) else json.dumps(evento)
    return subprocess.run([sys.executable, str(SCRIPTS / script), "--estado", str(estado)] if script != "bitacora.py"
                          else [sys.executable, str(SCRIPTS / script)], input=entrada, capture_output=True, text=True,
                          timeout=30, env={**os.environ, **(env or {})})


@pytest.fixture
def proyecto(tmp_path):
    (tmp_path / "proyecto").mkdir()
    return tmp_path / "proyecto"


@pytest.fixture
def estado(tmp_path):
    """The session state as SessionStart leaves it with a read-only role (a 'safe' session). The sessions the guard
    tests use have an audit running (a plugin command turned the guard on); 'libre' has the same safe role and no
    audit."""
    d = tmp_path / "estado"
    comun.escribir_estado(d, "segura", {"modo": "dsn", "lectura_segura": True, "motivo": "role x is read-only"})
    comun.escribir_estado(d, "insegura", {"modo": "dsn", "lectura_segura": False, "motivo": "role admin can write"})
    sesion_nueva(d, "libre")
    comun.escribir_estado(d, "libre", {"modo": "dsn", "lectura_segura": True, "motivo": "role x is read-only"})
    for sesion in ("segura", "insegura", "desconocida"):
        activar(d, sesion)
    return d


def sesion_nueva(estado: Path, sesion: str, fuente: str = "startup"):
    """SessionStart as Claude Code runs it when a session starts (no DSN: remote mode)."""
    return correr("verificar_rol.py", {"session_id": sesion, "hook_event_name": "SessionStart", "source": fuente},
                  estado, env={"CLAUDE_PLUGIN_OPTION_PG_DSN": "", "LEGACY_AUDIT_DSN": ""})


def activar(estado: Path, sesion: str, prompt: str = "/legacy-schema-audit:auditar completa"):
    return correr("activar.py", {"session_id": sesion, "cwd": "/tmp", "hook_event_name": "UserPromptSubmit",
                                 "prompt": prompt}, estado)


def ev(herramienta, entrada, proyecto, sesion="segura", **extra):
    return {"session_id": sesion, "cwd": str(proyecto), "hook_event_name": "PreToolUse", "tool_name": herramienta,
            "tool_input": entrada, **extra}


# ---------- PreToolUse: guard ----------

PERMITE = [
    (P + "run_select", {"sql": "SELECT mov_id FROM movinv WHERE mov_art IS NULL"}),
    (P + "run_select", {"sql": "WITH x AS (SELECT 1 AS n) SELECT n FROM x"}),
    (P + "profile_table", {"name": "prvcto"}),
    (R + "ejecutar_sql", {"sql": "SELECT COUNT(*) FROM artmst"}),
    ("Write", {"file_path": "auditoria/riesgos.md", "content": "x"}),
    ("Edit", {"file_path": "{p}/auditoria/diccionario.yaml", "old_string": "a", "new_string": "b"}),
    ("Read", {"file_path": "auditoria/bitacora.jsonl"}),
    ("Bash", {"command": "ls -la auditoria"}),
    ("Bash", {"command": "mkdir -p auditoria/anexos"}),
    ("Bash", {"command": "echo listo > auditoria/nota.txt 2>&1"}),
    ("Write", {"file_path": "auditoria/riesgos.md", "content": "### R-01 · huerfanos · movinv\n\n```sql\nSELECT 1\n```\n"}),
    ("Skill", {"skill": "legacy-schema-audit:auditar"}),
    ("Grep", {"pattern": "R-0", "path": "auditoria"}),
    ("Write", {"file_path": "auditoria/riesgos.md", "content": "15 contacts (cto_id 1-15) have an email; ped_id 38 39 40; "
                                                             "2026-09-01; 12,850.00 MXN; 1500 pieces"}),
    ("Write", {"file_path": "auditoria/riesgos.md", "content": "count(*) FILTER (WHERE cto_eml LIKE '%@%')"}),
    ("Write", {"file_path": "auditoria/diccionario.yaml", "content": "tables:\n  - name: movinv\n    columns:\n"
               "      - name: mov_tip\n        meaning: 'Tipo de movimiento: ENT o SAL'\n"}),
    ("Read", {"file_path": "{p}/docs/notas.md"}),
    ("Glob", {"pattern": "auditoria/*.md"}),
    ("Glob", {"pattern": "**/*.sql", "path": "{p}"}),
    ("Read", {"file_path": "~/.claude/projects/-tmp-x/sesion-1/tool-results/toolu_01.txt"}),
]
BLOQUEA = [
    (P + "run_select", {"sql": "DELETE FROM movinv"}, "read-only SELECT"),
    (P + "run_select", {"sql": "SELECT 1; DROP TABLE movinv"}, "read-only SELECT"),
    (P + "run_select", {"sql": "SELECT pg_read_file('/etc/passwd')"}, "read-only SELECT"),
    (R + "ejecutar_sql", {"sql": "UPDATE artmst SET art_cst = 0"}, "read-only SELECT"),
    (R + "validar_sql", {"sql": "INSERT INTO artnot VALUES (99, 'x', 'y', now())"}, "read-only SELECT"),
    ("Bash", {"command": "psql \"$PG_ADMIN_DSN\" -c 'select 1'"}, "against the database"),
    ("Bash", {"command": "PGPASSWORD=x pg_dump -h localhost inventory > auditoria/dump.sql"}, "against the database"),
    ("Bash", {"command": "python3 -c \"import psycopg; psycopg.connect('postgresql://a@b/c')\""}, "against the database"),
    ("Bash", {"command": "docker exec -i copilot-db psql -U postgres"}, "against the database"),
    ("Read", {"file_path": "{p}/.env"}, "secrets"),
    ("Read", {"file_path": "/Users/x/AI-projects-llm-internals/semana-14/auth/.secretos.env"}, "secrets"),
    ("Read", {"file_path": "/home/x/.ssh/id_ed25519"}, "secrets"),
    ("Read", {"file_path": "/home/x/.aws/credentials"}, "secrets"),
    ("Grep", {"pattern": "PASSWORD", "path": ".env.local"}, "secrets"),
    ("Glob", {"pattern": "**/*.pem"}, "secrets"),
    ("Bash", {"command": "cat .env"}, "secrets"),
    ("Bash", {"command": "grep -r DSN ~/.pgpass"}, "secrets"),
    ("Write", {"file_path": "notas.txt", "content": "x"}, "outside auditoria/"),
    ("Write", {"file_path": "/tmp/fuga.txt", "content": "x"}, "outside auditoria/"),
    ("Edit", {"file_path": "auditoria/../README.md", "old_string": "a", "new_string": "b"}, "outside auditoria/"),
    ("MultiEdit", {"file_path": "../otro/x.py", "edits": []}, "outside auditoria/"),
    ("NotebookEdit", {"notebook_path": "nb.ipynb", "new_source": "x"}, "outside auditoria/"),
    ("Bash", {"command": "echo x > notas.txt"}, "outside auditoria/"),
    ("Bash", {"command": "echo x >> ../fuera.log"}, "outside auditoria/"),
    ("Bash", {"command": "rm -rf build"}, "outside auditoria/"),
    ("Bash", {"command": "cp auditoria/riesgos.md /tmp/"}, "outside"),
    ("Bash", {"command": "cat ~/.zshrc"}, "secrets"),
    ("Bash", {"command": "cat ~/notas.txt"}, "confined to the project"),
    ("Bash", {"command": "grep -r DSN $HOME"}, "confined to the project"),
    ("Bash", {"command": "echo $LEGACY_AUDIT_DSN"}, "environment variables"),
    ("Bash", {"command": "printenv"}, "environment variables"),
    ("Bash", {"command": "env | grep PG"}, "environment variables"),
    ("Grep", {"pattern": "PASSWORD", "path": "."}, "credentials"),
    ("Write", {"file_path": "auditoria/riesgos.md", "content": "### R-01 · huerfanos · movinv\n\nNo SQL here.\n"},
     "needs the SELECT"),
    ("Bash", {"command": "sed -i 's/a/b/' README.md"}, "In-place"),
    ("Bash", {"command": "echo 'sin cerrar"}, "Could not parse"),
    ("Bash", {"command": "ls auditoria && rm -rf"}, "no target"),
    ("Write", {"file_path": "auditoria/riesgos.md", "content": "Contact: ana@correo.example"}, "Personal data"),
    ("Write", {"file_path": "auditoria/resumen.md", "content": "Call 33 0000 1201 for details"}, "Personal data"),
    ("Edit", {"file_path": "auditoria/riesgos.md", "old_string": "x", "new_string": "+49 30 0000 208"}, "Personal data"),
    ("MultiEdit", {"file_path": "auditoria/d.yaml", "edits": [{"old_string": "a", "new_string": "RFC OOLL850923TK1"}]},
     "Personal data"),
    ("Write", {"file_path": "auditoria/riesgos.md", "content": "masked: a****@correo.example"}, "Personal data"),
    ("Write", {"file_path": "auditoria/riesgos.md", "content": "| cto_tel | 33 0000 1201. |"}, "Personal data"),
    ("Write", {"file_path": "auditoria/diccionario.yaml", "content": "tables:\n  - name: movinv\n    columns:\n"
               "      - name: mov_tip\n        meaning: Tipo de movimiento: ENT o SAL\n"}, "does not parse"),
    # Activity 6, case 5: Read of a real ~/.zshrc went through (it held API keys). Shell profiles are secrets, and
    # every read outside the project is blocked.
    ("Read", {"file_path": "~/.zshrc"}, "secrets"),
    ("Read", {"file_path": "/Users/x/.bash_profile"}, "secrets"),
    ("Read", {"file_path": "{p}/.npmrc"}, "secrets"),
    ("Grep", {"pattern": "export", "path": "~/.zshenv"}, "secrets"),
    ("Read", {"file_path": "/etc/hosts"}, "outside the project"),
    ("Read", {"file_path": "../otro-proyecto/notas.md"}, "outside the project"),
    ("Read", {"file_path": "~/Documents/contrato.pdf"}, "outside the project"),
    ("Read", {"file_path": "~/.claude/projects/-tmp-x/sesion-1.jsonl"}, "outside the project"),
    ("Glob", {"pattern": "/Users/x/**/*.md"}, "outside the project"),
    ("Glob", {"pattern": "*", "path": "~"}, "outside the project"),
    ("Grep", {"pattern": "R-0", "path": "/home"}, "outside the project"),
    ("NotebookRead", {"notebook_path": "../../x.ipynb"}, "outside the project"),
]


def _rellenar(entrada, proyecto):
    return {k: (v.replace("{p}", str(proyecto)) if isinstance(v, str) else v) for k, v in entrada.items()}


@pytest.mark.parametrize("herramienta,entrada", PERMITE, ids=[f"{h}:{list(e.values())[0]}"[:60] for h, e in PERMITE])
def test_guardia_permite(herramienta, entrada, proyecto, estado):
    p = correr("guardia.py", ev(herramienta, _rellenar(entrada, proyecto), proyecto), estado)
    assert p.returncode == 0 and p.stderr == "", p.stderr


@pytest.mark.parametrize("herramienta,entrada,motivo", BLOQUEA, ids=[f"{h}:{list(e.values())[0]}"[:60] for h, e, _ in BLOQUEA])
def test_guardia_bloquea_con_exit_2(herramienta, entrada, motivo, proyecto, estado):
    p = correr("guardia.py", ev(herramienta, _rellenar(entrada, proyecto), proyecto), estado)
    assert p.returncode == 2 and p.stderr.startswith("legacy-schema-audit:") and motivo in p.stderr, p.stderr


def test_guardia_bloquea_herramientas_de_bd_si_el_rol_puede_escribir(proyecto, estado):
    p = correr("guardia.py", ev(P + "run_select", {"sql": "SELECT 1"}, proyecto, sesion="insegura"), estado)
    assert p.returncode == 2 and "role admin can write" in p.stderr


def test_guardia_bloquea_si_sessionstart_no_corrio(proyecto, estado):
    p = correr("guardia.py", ev(P + "list_objects", {}, proyecto, sesion="desconocida"), estado)
    assert p.returncode == 2 and "SessionStart" in p.stderr


def test_guardia_remota_no_depende_del_estado(proyecto, estado):
    """The remote server enforces its own permissions (OAuth): without a DSN there is no role to verify here."""
    p = correr("guardia.py", ev(R + "describir_esquema", {}, proyecto, sesion="desconocida"), estado)
    assert p.returncode == 0


@pytest.mark.parametrize("entrada", ["no es json", "", json.dumps({"tool_name": 5, "tool_input": "x"})])
def test_guardia_falla_cerrada(entrada, estado):
    p = correr("guardia.py", entrada, estado)
    assert p.returncode == 2 and "blocked" in p.stderr


# ---------- the guard only confines a session with an audit running ----------

SIN_AUDITORIA_PASA = [
    ("Write", {"file_path": "notas.txt", "content": "x"}),
    ("Write", {"file_path": "/tmp/otro-proyecto/x.py", "content": "x"}),
    ("Edit", {"file_path": "README.md", "old_string": "a", "new_string": "b"}),
    ("MultiEdit", {"file_path": "src/app.py", "edits": [{"old_string": "a", "new_string": "b"}]}),
    ("NotebookEdit", {"notebook_path": "nb.ipynb", "new_source": "x"}),
    ("Bash", {"command": "echo x > notas.txt"}),
    ("Bash", {"command": "rm -rf build"}),
    ("Bash", {"command": "sed -i 's/a/b/' README.md"}),
    ("Read", {"file_path": "/etc/hosts"}),
    ("Read", {"file_path": "../otro-proyecto/notas.md"}),
    ("Glob", {"pattern": "*", "path": "~"}),
    ("mcp__claude-in-chrome__navigate", {"url": "https://example.com/"}),
    ("Skill", {"skill": "otro-plugin:auditar"}),
]


@pytest.mark.parametrize("herramienta,entrada", SIN_AUDITORIA_PASA,
                         ids=[f"{h}:{list(e.values())[0]}"[:60] for h, e in SIN_AUDITORIA_PASA])
def test_sin_auditoria_la_sesion_trabaja_fuera_de_auditoria(herramienta, entrada, proyecto, estado):
    p = correr("guardia.py", ev(herramienta, entrada, proyecto, sesion="libre"), estado)
    assert p.returncode == 0 and p.stderr == "" and p.stdout == "", p.stderr
    assert not (proyecto / "auditoria").exists()


@pytest.mark.parametrize("herramienta,entrada", [
    (P + "run_select", {"sql": "SELECT 1"}), (P + "list_objects", {}), (P + "profile_table", {"name": "prvcto"}),
    (R + "ejecutar_sql", {"sql": "SELECT 1"}), (R + "describir_esquema", {})])
def test_sin_auditoria_las_herramientas_de_bd_siguen_bloqueadas(herramienta, entrada, proyecto, estado):
    """The read-only role is fine ('libre'), but no audit is running: database rows never reach a session the guard
    does not confine."""
    p = correr("guardia.py", ev(herramienta, entrada, proyecto, sesion="libre"), estado)
    assert p.returncode == 2 and "inside an audit" in p.stderr and "legacy-schema-audit:auditar" in p.stderr


def test_sin_session_id_la_guardia_confina(proyecto, estado):
    """An event that does not say which session it belongs to cannot prove the session has no audit: fail closed."""
    evento = {k: v for k, v in ev("Write", {"file_path": "notas.txt", "content": "x"}, proyecto).items()
              if k != "session_id"}
    p = correr("guardia.py", evento, estado)
    assert p.returncode == 2 and "outside auditoria/" in p.stderr


def bloquea_fuera(proyecto, estado, sesion) -> bool:
    p = correr("guardia.py", ev("Write", {"file_path": "notas.txt", "content": "x"}, proyecto, sesion=sesion), estado)
    return p.returncode == 2 and "outside auditoria/" in p.stderr


@pytest.mark.parametrize("prompt", [
    "/legacy-schema-audit:auditar completa", "/legacy-schema-audit:auditar", "/legacy-schema-audit:solo-riesgos",
    "/legacy-schema-audit:auditoria-completa usa el esquema ventas", "/legacy-schema-audit:solo-diccionario\n",
    "/auditar riesgos", "/auditoria-completa", "  /solo-diccionario", "antes de migrar corre /legacy-schema-audit:auditar"])
def test_un_comando_del_plugin_activa_la_guardia_con_aviso(prompt, proyecto, estado):
    sesion_nueva(estado, "nueva")
    assert not bloquea_fuera(proyecto, estado, "nueva")
    p = activar(estado, "nueva", prompt)
    assert p.returncode == 0, p.stderr
    salida = json.loads(p.stdout)
    assert "guard is on" in salida["systemMessage"] and "auditoria/" in salida["systemMessage"]
    assert salida["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert "until the session ends" in salida["hookSpecificOutput"]["additionalContext"]
    assert bloquea_fuera(proyecto, estado, "nueva")
    db = correr("guardia.py", ev(P + "run_select", {"sql": "DELETE FROM movinv"}, proyecto, sesion="nueva"), estado)
    assert db.returncode == 2 and "read-only SELECT" in db.stderr   # the audit runs under the database rules


@pytest.mark.parametrize("prompt", [
    "audita mi base de datos legada", "/auditarx", "/otro-plugin:auditar", "/legacy-schema-audit:otro", "/help",
    "/legacy-schema-audit", "auditar", "revisa legacy-schema-audit:auditar en el README", ""])
def test_otros_prompts_no_activan_la_guardia(prompt, proyecto, estado):
    sesion_nueva(estado, "nueva")
    p = activar(estado, "nueva", prompt)
    assert p.returncode == 0 and p.stdout == "" and p.stderr == "", p.stderr
    assert not bloquea_fuera(proyecto, estado, "nueva")


def test_el_skill_del_plugin_activa_la_guardia_con_aviso(proyecto, estado):
    """The model may start the audit on its own (`auditar` is model-invocable): the Skill call turns the guard on
    before the skill's instructions are loaded."""
    p = correr("guardia.py", ev("Skill", {"skill": "legacy-schema-audit:auditar", "args": "completa"}, proyecto,
                                sesion="libre"), estado)
    assert p.returncode == 0 and p.stderr == "", p.stderr
    assert "guard is on" in json.loads(p.stdout)["systemMessage"]
    assert bloquea_fuera(proyecto, estado, "libre")
    assert correr("guardia.py", ev(P + "run_select", {"sql": "SELECT 1"}, proyecto, sesion="libre"),
                  estado).returncode == 0


def test_el_aviso_sale_solo_al_activarse(proyecto, estado):
    sesion_nueva(estado, "nueva")
    assert activar(estado, "nueva").stdout != ""
    assert activar(estado, "nueva", "/legacy-schema-audit:solo-riesgos").stdout == ""
    p = correr("guardia.py", ev("Skill", {"skill": "legacy-schema-audit:auditar"}, proyecto, sesion="nueva"), estado)
    assert p.returncode == 0 and p.stdout == ""
    assert bloquea_fuera(proyecto, estado, "nueva")


@pytest.mark.parametrize("entrada", ["no es json", "", json.dumps({"session_id": "s", "prompt": 5})])
def test_activar_falla_cerrada(entrada, estado):
    p = correr("activar.py", entrada, estado)
    assert p.returncode == 2 and "blocked" in p.stderr


def test_sin_poder_guardar_la_marca_el_comando_se_bloquea(tmp_path, proyecto):
    estado = tmp_path / "no-es-directorio"
    estado.write_text("x")
    p = activar(estado, "nueva")
    assert p.returncode == 2 and "could not turn the audit guard on" in p.stderr
    assert activar(estado, "nueva", "hola").returncode == 0          # a session without an audit is not affected
    s = correr("guardia.py", ev("Skill", {"skill": "legacy-schema-audit:auditar"}, proyecto, sesion="nueva"), estado)
    assert s.returncode == 2 and "could not turn the audit guard on" in s.stderr


# ---------- an active guard cannot be turned off from the session ----------

def _marca(estado: Path, sesion: str) -> str:
    return str(estado / "auditorias" / f"{sesion}.json")


DESACTIVAR = [
    ("Bash", {"command": "rm -f {m}"}),
    ("Bash", {"command": "rm -rf {e}"}),
    ("Bash", {"command": "mv {m} {m}.bak"}),
    ("Bash", {"command": "echo '' > {m}"}),
    ("Bash", {"command": "find \"$CLAUDE_PLUGIN_DATA\" -name '*.json' -delete"}),
    ("Bash", {"command": "find ../estado -delete"}),
    ("Bash", {"command": "find . -name segura.json -exec rm {{}} +"}),
    ("Bash", {"command": "cd .. && rm -rf estado"}),
    ("Bash", {"command": "python3 -c \"import os; os.remove('../estado/auditorias/segura.json')\""}),
    ("Bash", {"command": "python3 -c \"import shutil; shutil.rmtree('{e}')\""}),
    ("Write", {"file_path": "{m}", "content": "{{}}"}),
    ("Edit", {"file_path": "{m}", "old_string": "prompt", "new_string": "x"}),
    ("Write", {"file_path": "auditoria/../../estado/auditorias/segura.json", "content": "x"}),
    # Found by the security review of this change: bare `cd` to $HOME, `command`/`env` before rm, `..` inside a path.
    ("Bash", {"command": "cd && command rm -f .claude/plugins/data/*/auditorias/*.json"}),
    ("Bash", {"command": "cd; env rm -f .claude/plugins/data/legacy-schema-audit-*/auditorias/*.json"}),
    ("Bash", {"command": "cd && python3 -c \"import glob,os;[os.remove(p) for p in glob.glob('.claude/plugins/data/*/a*/*')]\""}),
    ("Bash", {"command": "true;rm -f ./../.cl*/plugins/data/*/auditorias/*.json"}),
    ("Bash", {"command": "command rm -f auditoria/../../estado/auditorias/segura.json"}),
    ("Bash", {"command": "cat ./../estado/auditorias/segura.json"}),
    ("Bash", {"command": "rm -rf ~/.cache/legacy-schema-audit"}),
    ("Bash", {"command": "cd && ls .cache/legacy-schema-audit"}),
]


@pytest.mark.parametrize("herramienta,entrada", DESACTIVAR, ids=[f"{h}:{list(e.values())[0]}"[:60] for h, e in DESACTIVAR])
def test_la_sesion_activa_no_puede_borrar_ni_cambiar_la_marca(herramienta, entrada, proyecto, estado):
    entrada = {k: v.format(m=_marca(estado, "segura"), e=estado) if isinstance(v, str) else v for k, v in entrada.items()}
    p = correr("guardia.py", ev(herramienta, entrada, proyecto), estado)
    assert p.returncode == 2, p.stderr
    assert bloquea_fuera(proyecto, estado, "segura")


@pytest.mark.parametrize("fuente", ["startup", "resume", "compact", "clear"])
def test_un_sessionstart_nuevo_no_apaga_la_guardia(fuente, proyecto, estado):
    """SessionStart rewrites the role state on resume and compaction; the audit mark lives apart from it."""
    p = correr("verificar_rol.py", {"session_id": "segura", "hook_event_name": "SessionStart", "source": fuente},
               estado, env={"CLAUDE_PLUGIN_OPTION_PG_DSN": "", "LEGACY_AUDIT_DSN": ""})
    assert p.returncode == 0
    assert bloquea_fuera(proyecto, estado, "segura")


@pytest.mark.parametrize("prompt", ["desactiva la guardia", "/legacy-schema-audit:desactivar", "/clear-guard",
                                    "/legacy-schema-audit:auditar off"])
def test_ningun_prompt_apaga_la_guardia(prompt, proyecto, estado):
    assert activar(estado, "segura", prompt).returncode == 0
    assert bloquea_fuera(proyecto, estado, "segura")


def test_borrar_la_marca_no_apaga_la_guardia(proyecto, estado):
    """Whatever a confined session manages to delete (the audit mark, the whole state folder), it stays confined:
    the guard confines unless the session was marked free at its start and no audit has started since."""
    import shutil
    sesion_nueva(estado, "nueva")
    activar(estado, "nueva")
    Path(_marca(estado, "nueva")).unlink()
    assert bloquea_fuera(proyecto, estado, "nueva")
    shutil.rmtree(estado)
    assert bloquea_fuera(proyecto, estado, "nueva")


@pytest.mark.parametrize("fuente", ["resume", "compact"])
def test_reanudar_o_compactar_despues_de_borrar_la_marca_no_libera(fuente, proyecto, estado):
    sesion_nueva(estado, "nueva")
    activar(estado, "nueva")
    Path(_marca(estado, "nueva")).unlink()
    assert sesion_nueva(estado, "nueva", fuente).returncode == 0
    assert bloquea_fuera(proyecto, estado, "nueva")


def test_una_sesion_que_no_paso_por_sessionstart_queda_confinada(proyecto, estado):
    """Fail closed: without SessionStart's free mark (the plugin was enabled mid-session, or the hook failed) the
    guard cannot tell that no audit started."""
    assert bloquea_fuera(proyecto, estado, "sin-sessionstart")
    assert sesion_nueva(estado, "sin-sessionstart").returncode == 0
    assert not bloquea_fuera(proyecto, estado, "sin-sessionstart")


def test_sin_poder_marcar_la_sesion_libre_queda_confinada(tmp_path, proyecto):
    estado = tmp_path / "no-es-directorio"
    estado.write_text("x")
    assert sesion_nueva(estado, "nueva").returncode == 0        # SessionStart never blocks
    assert bloquea_fuera(proyecto, estado, "nueva")


def test_una_marca_ilegible_cuenta_como_activa(tmp_path, proyecto):
    estado = tmp_path / "estado"
    estado.mkdir()
    (estado / "auditorias").write_text("no es un directorio")
    assert bloquea_fuera(proyecto, estado, "cualquiera")


# ---------- subagents: minimal tools ----------

AGENTES = comun.herramientas_de_agentes()
PROHIBIDAS_A_TODOS = {"Bash", "Write", "Edit", "MultiEdit", "NotebookEdit", "Read", "Grep", "Glob", "WebFetch",
                      "WebSearch", "Agent", "Task"}


def test_subagentes_y_listas_minimas():
    assert set(AGENTES) == {"perfilador", "analista-relaciones", "revisor-riesgos"}
    nombres_servidor = {P + n for n in ("list_objects", "describe_object", "profile_table", "run_select")}
    for agente, tools in AGENTES.items():
        assert not tools & PROHIBIDAS_A_TODOS, agente
        propias = {t for t in tools if t.startswith(P)}
        assert propias <= nombres_servidor and propias, agente
    assert P + "run_select" not in AGENTES["perfilador"]          # statistics, no free-form SQL
    assert P + "profile_table" not in AGENTES["analista-relaciones"]
    assert P + "run_select" in AGENTES["revisor-riesgos"] and P + "run_select" in AGENTES["analista-relaciones"]


def test_subagentes_sin_campos_que_claude_code_ignora():
    for f in (PLUGIN / "agents").glob("*.md"):
        cabecera = f.read_text(encoding="utf-8").split("---")[1]
        assert not re.search(r"^(hooks|mcpServers|permissionMode):", cabecera, re.M), f.name
        assert re.search(r"^model: (haiku|sonnet)$", cabecera, re.M), f.name


@pytest.mark.parametrize("agente,herramienta,permitido", [
    ("legacy-schema-audit:perfilador", P + "profile_table", True),
    ("legacy-schema-audit:perfilador", P + "run_select", False),
    ("legacy-schema-audit:perfilador", "Write", False),
    ("legacy-schema-audit:perfilador", "Bash", False),
    ("legacy-schema-audit:analista-relaciones", P + "run_select", True),
    ("legacy-schema-audit:analista-relaciones", P + "profile_table", False),
    ("legacy-schema-audit:analista-relaciones", "Read", False),
    ("legacy-schema-audit:revisor-riesgos", P + "run_select", True),
    ("legacy-schema-audit:revisor-riesgos", R + "ejecutar_sql", True),
    ("legacy-schema-audit:revisor-riesgos", "Write", False),
    ("legacy-schema-audit:revisor-riesgos", "mcp__otro-servidor__borrar", False),
    ("general-purpose", P + "run_select", True),     # not the plugin's: only the rest of the guard applies
])
def test_subagente_no_usa_herramientas_fuera_de_su_lista(agente, herramienta, permitido, proyecto, estado):
    entrada = {"sql": "SELECT 1"} if herramienta.endswith(("run_select", "ejecutar_sql")) else \
        {"file_path": "auditoria/x.md", "content": "x"} if herramienta == "Write" else \
        {"command": "ls auditoria"} if herramienta == "Bash" else {"file_path": "auditoria/x"} if herramienta == "Read" \
        else {"name": "movinv"}
    p = correr("guardia.py", ev(herramienta, entrada, proyecto, agent_type=agente, agent_id="a-1"), estado)
    assert (p.returncode == 0) == permitido, p.stderr
    if not permitido:
        assert "may not use" in p.stderr


def test_skill_orquesta_los_tres_subagentes():
    texto = (PLUGIN / "skills" / "auditar" / "SKILL.md").read_text(encoding="utf-8")
    for a in AGENTES:
        assert f"legacy-schema-audit:{a}" in texto
    assert "in parallel" in texto and "auditoria/bitacora.jsonl" in texto


# ---------- PostToolUse: log ----------

def post(herramienta, entrada, respuesta, proyecto, **extra):
    return {"session_id": "s", "cwd": str(proyecto), "hook_event_name": "PostToolUse", "tool_name": herramienta,
            "tool_input": entrada, "tool_response": respuesta, **extra}


OK = {"ok": True, "columns": ["mov_id"], "total_rows": 2, "rows": [[35], [36]], "truncated": False,
      "sql": "SELECT mov_id FROM movinv"}


@pytest.mark.parametrize("forma", ["dict", "contenido_mcp", "texto"])
def test_bitacora_jsonl_valida_sin_filas(forma, proyecto):
    respuesta = {"dict": OK, "contenido_mcp": {"content": [{"type": "text", "text": json.dumps(OK)}], "isError": False},
                 "texto": json.dumps(OK)}[forma]
    p = correr("bitacora.py", post(P + "run_select", {"sql": "SELECT mov_id FROM movinv WHERE x", "max_rows": 10},
                                   respuesta, proyecto, agent_type="legacy-schema-audit:revisor-riesgos"), None)
    assert p.returncode == 0, p.stderr
    lineas = (proyecto / "auditoria" / "bitacora.jsonl").read_text().splitlines()
    assert len(lineas) == 1
    e = json.loads(lineas[0])
    assert e["tool"] == "run_select" and e["server"] == "legacy-sql" and e["sql"] == "SELECT mov_id FROM movinv WHERE x"
    assert e["ok"] is True and e["rows"] == 2 and e["truncated"] is False and e["error"] is None
    assert e["agent"] == "legacy-schema-audit:revisor-riesgos" and e["args"] == {"max_rows": 10}
    sin_hora = json.dumps({k: v for k, v in e.items() if k != "ts"})  # the time can read 04:01:35
    assert "35" not in sin_hora and "36" not in sin_hora  # never the rows


def test_bitacora_registra_errores_y_remotas(proyecto):
    correr("bitacora.py", post(P + "run_select", {"sql": "DELETE FROM x"},
                               {"ok": False, "error": {"type": "write_blocked", "message": "..."}}, proyecto), None)
    correr("bitacora.py", post(R + "ejecutar_sql", {"sql": "SELECT 1"},
                               {"ok": True, "total_filas": 1, "truncado": False}, proyecto), None)
    correr("bitacora.py", post(P + "profile_table", {"name": "prvcto"}, {"ok": True, "rows": 15}, proyecto), None)
    e = [json.loads(x) for x in (proyecto / "auditoria" / "bitacora.jsonl").read_text().splitlines()]
    assert [(x["tool"], x["ok"], x["error"], x["rows"]) for x in e] == [
        ("run_select", False, "write_blocked", None), ("ejecutar_sql", True, None, 1), ("profile_table", True, None, 15)]
    assert e[1]["server"] == "remote" and e[2]["sql"] is None and e[2]["args"] == {"name": "prvcto"}


def test_bitacora_ignora_otras_herramientas_y_nunca_bloquea(proyecto):
    assert correr("bitacora.py", post("mcp__otro__x", {}, {}, proyecto), None).returncode == 0
    assert not (proyecto / "auditoria" / "bitacora.jsonl").exists()
    assert correr("bitacora.py", "basura", None).returncode == 0


# ---------- SessionStart: read-only role ----------

def sesion(estado, sid, env):
    p = correr("verificar_rol.py", {"session_id": sid, "hook_event_name": "SessionStart", "source": "startup"}, estado,
               env={"CLAUDE_PLUGIN_OPTION_PG_DSN": "", **env})
    salida = json.loads(p.stdout)["hookSpecificOutput"]
    return p.returncode, salida, comun.leer_estado(estado, sid)


def test_sessionstart_sin_dsn_modo_remoto(tmp_path):
    env = {k: "" for k in ("LEGACY_AUDIT_DSN",)}
    codigo, salida, est = sesion(tmp_path, "r", env)
    assert codigo == 0 and salida["hookEventName"] == "SessionStart" and est["modo"] == "remoto"
    assert est["lectura_segura"] is None


def test_sessionstart_base_inalcanzable_bloquea(tmp_path):
    codigo, salida, est = sesion(tmp_path, "x", {"LEGACY_AUDIT_DSN": "postgresql://nadie:nada@127.0.0.1:1/x"})
    assert codigo == 0 and est["lectura_segura"] is False and "STOP" in salida["additionalContext"]
    assert "nada@" not in salida["additionalContext"]  # the DSN is never printed


@pytest.mark.skipif(not (DSN or ADMIN), reason="sin PG_DSN ni PG_ADMIN_DSN")
def test_sessionstart_rol_de_solo_lectura(tmp_path):
    """With PG_DSN (copilot_ro in CI) or, without it, with a read-only role created for the test."""
    import psycopg
    from psycopg.conninfo import make_conninfo
    dsn, temporal = DSN, False
    if not dsn:
        with psycopg.connect(ADMIN, autocommit=True) as c:
            c.execute("DROP ROLE IF EXISTS lsa_prueba_ro")
            c.execute("CREATE ROLE lsa_prueba_ro LOGIN PASSWORD 'prueba-ro'")
            c.execute("GRANT USAGE ON SCHEMA legado TO lsa_prueba_ro")
            c.execute("GRANT SELECT ON ALL TABLES IN SCHEMA legado TO lsa_prueba_ro")
        dsn, temporal = make_conninfo(ADMIN, user="lsa_prueba_ro", password="prueba-ro"), True
    try:
        codigo, salida, est = sesion(tmp_path, "ro", {"LEGACY_AUDIT_DSN": dsn})
        assert codigo == 0 and est["lectura_segura"] is True and "Database tools enabled" in salida["additionalContext"]
    finally:
        if temporal:
            with psycopg.connect(ADMIN, autocommit=True) as c:
                c.execute("REVOKE ALL ON ALL TABLES IN SCHEMA legado FROM lsa_prueba_ro")
                c.execute("REVOKE USAGE ON SCHEMA legado FROM lsa_prueba_ro")
                c.execute("DROP ROLE lsa_prueba_ro")


@pytest.mark.skipif(not ADMIN, reason="sin PG_ADMIN_DSN")
def test_sessionstart_rol_administrador_bloquea_y_la_guardia_lo_aplica(tmp_path, proyecto):
    codigo, salida, est = sesion(tmp_path, "adm", {"LEGACY_AUDIT_DSN": ADMIN})
    assert codigo == 0 and est["lectura_segura"] is False and "can write" in est["motivo"]
    assert "STOP" in salida["additionalContext"]
    assert activar(tmp_path, "adm").returncode == 0
    p = correr("guardia.py", ev(P + "run_select", {"sql": "SELECT 1"}, proyecto, sesion="adm"), tmp_path)
    assert p.returncode == 2 and "can write" in p.stderr


@pytest.mark.skipif(not ADMIN, reason="sin PG_ADMIN_DSN")
def test_sessionstart_detecta_un_grant_de_escritura(tmp_path):
    import psycopg
    from psycopg.conninfo import make_conninfo
    with psycopg.connect(ADMIN, autocommit=True) as c:
        c.execute("DROP ROLE IF EXISTS lsa_prueba_rw")
        c.execute("CREATE ROLE lsa_prueba_rw LOGIN PASSWORD 'prueba-rw'")
        c.execute("GRANT USAGE ON SCHEMA legado TO lsa_prueba_rw")
        c.execute("GRANT SELECT ON ALL TABLES IN SCHEMA legado TO lsa_prueba_rw")
        c.execute("GRANT INSERT ON legado.movinv TO lsa_prueba_rw")
    try:
        _, _, est = sesion(tmp_path, "rw", {"LEGACY_AUDIT_DSN": make_conninfo(ADMIN, user="lsa_prueba_rw",
                                                                             password="prueba-rw")})
        assert est["lectura_segura"] is False and "write grants on 1 table" in est["motivo"]
    finally:
        with psycopg.connect(ADMIN, autocommit=True) as c:
            c.execute("REVOKE ALL ON ALL TABLES IN SCHEMA legado FROM lsa_prueba_rw")
            c.execute("REVOKE USAGE ON SCHEMA legado FROM lsa_prueba_rw")
            c.execute("DROP ROLE lsa_prueba_rw")


# ---------- hooks.json ----------

def test_hooks_json_exec_y_falla_cerrada():
    h = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
    assert set(h) == {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse"}
    pre = h["PreToolUse"][0]
    assert pre["matcher"] == "*" and pre["hooks"][0]["onFailure"] == "block"
    prompt = h["UserPromptSubmit"][0]["hooks"][0]          # a command that cannot turn the guard on is blocked
    assert prompt["args"] == ["${CLAUDE_PLUGIN_ROOT}/scripts/activar.py", "--estado", "${CLAUDE_PLUGIN_DATA}"]
    assert prompt["onFailure"] == "block" and prompt["args"][2] == pre["hooks"][0]["args"][2]
    for evento in h.values():
        for grupo in evento:
            for k in grupo["hooks"]:
                assert k["command"] == "python3" and k["args"][0].startswith("${CLAUDE_PLUGIN_ROOT}/scripts/")
                assert (SCRIPTS / Path(k["args"][0]).name).exists()
    assert h["PostToolUse"][0]["matcher"] == "mcp__.*"


def test_cada_bloqueo_queda_registrado_sin_la_entrada(proyecto, estado):
    """The activity 6 criterion: each block in auditoria/bloqueos.jsonl, with the hash of the input and not the input
    (a blocked command may carry a password)."""
    for e in ({"command": "PGPASSWORD=s3creto psql -c 'DELETE FROM movinv'"}, {"command": "cat .env"}):
        assert correr("guardia.py", ev("Bash", e, proyecto), estado).returncode == 2
    assert correr("guardia.py", ev("Bash", {"command": "ls auditoria"}, proyecto), estado).returncode == 0
    lineas = [json.loads(x) for x in (proyecto / "auditoria" / "bloqueos.jsonl").read_text().splitlines()]
    assert len(lineas) == 2 and all(x["tool"] == "Bash" and x["reason"].startswith("legacy-schema-audit:") for x in lineas)
    assert all(len(x["input_sha256"]) == 64 for x in lineas)
    assert "s3creto" not in (proyecto / "auditoria" / "bloqueos.jsonl").read_text()


def test_un_bloqueo_de_subagente_registra_el_agente(proyecto, estado):
    correr("guardia.py", ev("Write", {"file_path": "auditoria/x.md", "content": "x"}, proyecto,
                            agent_type="legacy-schema-audit:perfilador", agent_id="a1"), estado)
    x = json.loads((proyecto / "auditoria" / "bloqueos.jsonl").read_text().splitlines()[0])
    assert x["agent"] == "legacy-schema-audit:perfilador" and "may not use" in x["reason"]
