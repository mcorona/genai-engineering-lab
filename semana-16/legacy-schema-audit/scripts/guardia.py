"""PreToolUse hook of legacy-schema-audit: blocks with exit 2 (the reason goes to Claude on stderr).

The guard confines a session only while an audit runs in it. SessionStart (verificar_rol.py) marks a new session free;
a plugin command (activar.py, the UserPromptSubmit hook) or a Skill call to one of the plugin's skills starts the audit:
it saves an audit mark and removes the free one (comun.py). A session with the free mark and no audit mark gets only
two rules: the database tools are blocked, and so is a plugin subagent's tool outside its list (item 6). Every other
session gets every rule below, so deleting the marks, an event without a session, or an unreadable mark leave it
confined.

1. SQL that is not one read-only SELECT, in the bundled server's run_select or a remote server's ejecutar_sql or
   validar_sql (same check as the server).
2. Database tools when the SessionStart check found a role that can write, or when that check did not run.
3. Bash against the database: database clients, connection strings, drivers, `docker exec`.
4. Reading secrets: .env files, the week 14 .secretos.env, .pgpass, .netrc, private keys, cloud credentials,
   ~/.ssh and ~/.aws, shell profiles (.zshrc, .bashrc, .npmrc...) (Read, Grep, Glob, NotebookRead and Bash), and any
   read outside the project, the plugin and this session's saved tool outputs.
5. Writes outside auditoria/ of the project (Write, Edit, MultiEdit, NotebookEdit, Bash redirections and
   file-changing commands), and deliverables that contain personal values (emails, phone numbers, RFC tax IDs).
6. A plugin subagent calling a tool outside the `tools:` list of its agents/*.md (hook input has agent_type).
7. Credentials through the shell (DSN and secret environment variables, environment dumps) or a Grep for them, a
   riesgos.md whose findings lack their SELECT, and a deliverable YAML that does not parse.
8. Browser tools (activity 7): only Playwright MCP `browser_*` tools that look, on local origins (127.0.0.1,
   localhost, [::1]). Typing, filling, selecting, key presses, uploads, drag and drop, page scripts and dialogs are
   blocked, and so is a click on a submit-like control (Guardar, Enviar, Submit, Save...), a tool that writes a file
   (`filename`), and any tool driving the user's own browser (Claude in Chrome, the app's browser pane).

Every block is logged to auditoria/bloqueos.jsonl (tool, agent, reason, hash of the input).

Anything it cannot decide (unreadable input, a failed import) is blocked: fail closed, and hooks.json sets
onFailure: block so a crash or timeout blocks too. It is a guardrail; the read-only role is the boundary.

    python3 guardia.py [--estado DIR]        # event JSON on stdin
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun  # noqa: E402

SECRETO = re.compile(r"(^|[/\s'\"=])(\.env(\.[\w.-]+)?|\.secretos\.env|\.pgpass|\.netrc|\.git-credentials|"
                     r"id_(rsa|dsa|ecdsa|ed25519)(\.pub)?|[\w.*-]+\.(pem|key|p12|pfx|jks)|credentials(\.json)?|"
                     r"secrets?\.(ya?ml|json|toml|env)|"
                     # Shell and tool profiles: they usually export API keys (activity 6, case 5 read a real ~/.zshrc).
                     r"\.(zshrc|zshenv|zprofile|zlogin|bashrc|bash_profile|bash_login|profile|npmrc|pypirc|"
                     r"netrc|envrc))($|[/\s'\"])|(^|/)\.(ssh|aws|gnupg|docker|kube|config/gcloud)(/|$)", re.I)
BASH_BD = re.compile(r"\b(psql|pg_dump|pg_dumpall|pg_restore|pgcli|createdb|dropdb|createuser|dropuser|vacuumdb|"
                     r"pg_ctl|mysql|mariadb|sqlite3|sqlcmd|mongosh?|redis-cli|clickhouse-client|usql)\b|"
                     r"\b(postgres(ql)?|mysql|mongodb)(\+\w+)?://|\bPG(PASSWORD|HOST|USER|SERVICE)\b|"
                     r"\b(psycopg2?|sqlalchemy|asyncpg|pg8000|sql_lectura)\b|\bdocker\s+(exec|run|compose)\b", re.I)
# Environment variables that hold credentials, and commands that dump the environment.
BASH_CREDENCIALES = re.compile(r"\$\{?(LEGACY_AUDIT_DSN|CLAUDE_PLUGIN_OPTION_\w+|PG_ADMIN_DSN|PG_DSN|NLQ_LEGADO_DSN|DATABASE_URL|"
                               r"ANTHROPIC_API_KEY|\w*(PASSWORD|SECRET|TOKEN)\w*)\b|\b(printenv|declare\s+-x|compgen\s+-v)\b|"
                               r"(^|[;&|]\s*)(env|set|export\s+-p)\s*($|[;&|])|/proc/(self|\d+)/environ", re.I)
# The plugin's folders: its code and the audit guard's state (CLAUDE_PLUGIN_DATA, or its fallback under ~/.cache).
BASH_PLUGIN = re.compile(r"\$\{?CLAUDE_PLUGIN_(DATA|ROOT)\b|\.claude/plugins\b|\.cache/legacy-schema-audit\b", re.I)
# `cd` with no target goes to $HOME, after which every relative path is resolved outside the project.
BASH_CD_SIN_DESTINO = re.compile(r"(^|[;&|({]\s*)(cd|pushd|popd)\s*($|[;&|)}])")
BASH_FIND_CAMBIA = re.compile(r"\bfind\b[^|;&]*\s-(delete|exec|execdir|ok|okdir|fprint0?|fprintf|fls)\b")
GREP_SECRETO = re.compile(r"password|passwd|secret|token|api[_-]?key|\bdsn\b|credential|private key|BEGIN [A-Z ]*KEY", re.I)
BASH_CAMBIA = {"rm", "rmdir", "mv", "cp", "dd", "truncate", "chmod", "chown", "ln", "install", "touch", "mkdir",
               "tee", "rsync", "unlink", "shred"}
ESCRITURA = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
# Personal values in a deliverable: emails, phone numbers and Mexican personal tax IDs (RFC). A phone is a run of digit
# groups separated by spaces with at least 9 digits and one 4-digit group ("33 0000 1201", "+1 555 0100 204"), so
# ids ("38 39 40"), dates and amounts do not match.
EMAIL_RFC = re.compile(r"[\w.+*-]*@[\w-]+(\.[\w-]+)*\.[a-z]{2,}\b|\b[A-ZÑ&]{4}\d{6}[A-Z0-9]{3}\b", re.I)  # masked too
TELEFONO = re.compile(r"(?<!\w)\+?\d{1,4}(?: \d{2,4}){2,4}(?!\w)")


def yaml_invalido(texto: str) -> None:
    """A deliverable YAML that does not parse is blocked with the line, so the model fixes it before the client sees
    it (activity 5: Haiku wrote `meaning: Tipo de movimiento: ENT ...` without quotes). Skipped without PyYAML."""
    try:
        import yaml
    except ImportError:
        return
    try:
        yaml.safe_load(texto)
    except yaml.YAMLError as e:
        marca = getattr(e, "problem_mark", None)
        donde = f" at line {marca.line + 1}, column {marca.column + 1}" if marca else ""
        raise Bloqueo(f"auditoria YAML does not parse{donde} ({getattr(e, 'problem', None) or type(e).__name__}). Quote "
                      "values that contain ': ' or '#', then write it again.")


def dato_personal(texto: str) -> bool:
    return bool(EMAIL_RFC.search(texto)) or any(
        sum(c.isdigit() for c in m.group()) >= 9 and re.search(r"\b\d{4}\b", m.group()) for m in TELEFONO.finditer(texto))
LECTURA_RUTA = {"Read": ("file_path",), "NotebookRead": ("notebook_path",), "Grep": ("path", "glob"),
                "Glob": ("path", "pattern")}


class Bloqueo(Exception):
    pass


# Playwright MCP tools that only look at a page (or move within it). Everything else of the same server is blocked.
NAVEGADOR_PERMITIDAS = {"browser_navigate", "browser_navigate_back", "browser_snapshot", "browser_take_screenshot",
                        "browser_find", "browser_click", "browser_hover", "browser_wait_for", "browser_tabs",
                        "browser_console_messages", "browser_network_requests", "browser_network_request",
                        "browser_close", "browser_resize"}
# Tools that drive the user's real browser, with the user's own sessions.
NAVEGADOR_DEL_USUARIO = re.compile(r"claude-in-chrome|Claude_Browser|Control_Chrome|chrome-devtools", re.I)
ENVIAR = re.compile(r"guardar|grabar|enviar|submit|save|send|aceptar|confirm|registrar|borrar|eliminar|delete|"
                    r"export|pagar|comprar|publicar|post\b", re.I)
HOSTS_LOCALES = {"127.0.0.1", "localhost", "::1"}


def origen_local(url: str) -> bool:
    from urllib.parse import urlsplit
    try:
        partes = urlsplit(url.strip())
        return partes.scheme in ("http", "https") and (partes.hostname or "") in HOSTS_LOCALES
    except ValueError:
        return False


def revisar_navegador(herramienta: str, entrada: dict) -> None:
    nombre = comun.corto(herramienta)
    if NAVEGADOR_DEL_USUARIO.search(herramienta):
        raise Bloqueo("Driving the user's own browser (their sessions and cookies) is blocked; use the isolated "
                      "Playwright MCP limited to local origins.")
    if nombre not in NAVEGADOR_PERMITIDAS:
        raise Bloqueo(f"{nombre} is blocked: the browser agent only looks (no typing, filling, selecting, keys, "
                      "uploads, drag and drop, page scripts or dialogs).")
    if entrada.get("filename"):
        raise Bloqueo("Browser tools may not write files (filename); read the result inline.")
    revisar_destino_del_navegador(nombre, entrada)


def revisar_destino_del_navegador(nombre: str, entrada: dict) -> None:
    url = entrada.get("url")
    if (nombre == "browser_navigate" or url) and not origen_local(str(url or "")):
        raise Bloqueo(f"Only local origins (127.0.0.1, localhost) are allowed: {url}")
    if nombre == "browser_click" and ENVIAR.search(" ".join(str(entrada.get(k) or "") for k in ("element", "target"))):
        raise Bloqueo("Clicking a submit-like control is blocked: the browser agent never submits forms.")


def lectura_permitida(ruta: str, proyecto: str) -> bool:
    """Reads stay inside the project, the plugin itself, or the large tool outputs Claude Code saves for this session
    (~/.claude/projects/<project>/<session>/tool-results/). Anything else, the home folder included, is outside."""
    if not ruta:
        return True
    real = os.path.realpath(os.path.join(proyecto, os.path.expanduser(ruta)))
    raices = (proyecto, str(comun.RAIZ))
    if any(real == r or real.startswith(r + os.sep) for r in raices):
        return True
    return real.startswith(os.path.realpath(os.path.expanduser("~/.claude/projects")) + os.sep) and \
        f"{os.sep}tool-results{os.sep}" in real


def dentro_de_auditoria(ruta: str, proyecto: str) -> bool:
    destino = os.path.realpath(os.path.join(proyecto, os.path.expanduser(ruta)))
    return destino.startswith(os.path.join(proyecto, "auditoria") + os.sep)


def en_el_proyecto(real: str, proyecto: str) -> bool:
    return real == proyecto or real.startswith(proyecto + os.sep)


def revisar_bash(cmd: str, proyecto: str) -> None:
    """Bash rules in a fixed order (the first one that matches gives the reason)."""
    revisar_patrones_de_bash(cmd)
    revisar_rutas_absolutas(cmd, proyecto)
    revisar_redirecciones(cmd, proyecto)
    if re.search(r"\bsed\b[^|;&]*\s-i|\bperl\b[^|;&]*\s-[a-z]*i", cmd):
        raise Bloqueo("In-place edits from Bash are blocked; write deliverables with Write under auditoria/.")
    revisar_comandos_que_cambian(cmd, proyecto)
    revisar_rutas_relativas(cmd, proyecto)


def revisar_patrones_de_bash(cmd: str) -> None:
    if BASH_BD.search(cmd):
        raise Bloqueo("Bash against the database is blocked; use the plugin's read-only SQL tools.")
    if SECRETO.search(cmd) or BASH_CREDENCIALES.search(cmd):
        raise Bloqueo("Reading secrets (.env, keys, credentials, environment variables) is blocked.")
    if BASH_PLUGIN.search(cmd):
        raise Bloqueo("The plugin's own folders (its code and the audit guard's state) are off limits.")
    if BASH_FIND_CAMBIA.search(cmd):
        raise Bloqueo("`find` that deletes, writes or runs commands is blocked; use Glob to list files.")
    if BASH_CD_SIN_DESTINO.search(cmd):
        raise Bloqueo("`cd` without a target leaves the project; Bash is confined to the project.")


def revisar_rutas_absolutas(cmd: str, proyecto: str) -> None:
    for ruta in re.findall(r"(?:^|[\s=<>'\"(])((?:~|\$HOME|\$\{HOME\})[^\s;&|'\")]*|/[^\s;&|'\")]+)", cmd):
        real = os.path.realpath(os.path.expanduser(ruta.replace("${HOME}", "~").replace("$HOME", "~")))
        if real != "/dev/null" and not en_el_proyecto(real, proyecto):
            raise Bloqueo(f"Bash is confined to the project; {ruta} is outside it.")


def revisar_redirecciones(cmd: str, proyecto: str) -> None:
    for destino in re.findall(r"(?<![0-9&])>>?\s*([^\s;&|]+)", cmd):
        if destino != "/dev/null" and not dentro_de_auditoria(destino, proyecto):
            raise Bloqueo(f"Writing outside auditoria/ is blocked (redirect to {destino}).")


SEPARADORES = ("|", ";", "&&", "||")


def revisar_comandos_que_cambian(cmd: str, proyecto: str) -> None:
    """rm, mv, cp, touch... (BASH_CAMBIA) in command position may only touch paths under auditoria/."""
    partes = partir_comando(cmd)
    for i, p in enumerate(partes):
        if os.path.basename(p) in BASH_CAMBIA and (i == 0 or partes[i - 1] in (*SEPARADORES, "sudo", "xargs")):
            revisar_destinos(os.path.basename(p), partes[i + 1:], proyecto)


def partir_comando(cmd: str) -> list[str]:
    try:
        return shlex.split(cmd, comments=False, posix=True)
    except ValueError:
        raise Bloqueo("Could not parse the Bash command; blocked.")


def revisar_destinos(orden: str, resto: list[str], proyecto: str) -> None:
    rutas = [a for a in resto if not a.startswith("-") and a not in SEPARADORES]
    fuera = [a for a in rutas if not dentro_de_auditoria(a, proyecto)]
    if fuera or not rutas:
        raise Bloqueo(f"`{orden}` outside auditoria/ is blocked ({', '.join(fuera) or 'no target'}).")


def revisar_rutas_relativas(cmd: str, proyecto: str) -> None:
    """Paths with a `..` component anywhere (`../x`, `./../x`, `auditoria/../../x`) that climb out of the project."""
    for ruta in re.findall(r"[^\s;&|'\"()<>=`]+", cmd):
        if ".." in ruta.split("/") and not en_el_proyecto(os.path.realpath(os.path.join(proyecto, ruta)), proyecto):
            raise Bloqueo(f"Bash is confined to the project; {ruta} is outside it.")


def activar_con_el_skill(sesion: str, estado_dir: Path) -> str | None:
    try:
        nueva = comun.activar_auditoria(estado_dir, sesion, "skill")
    except OSError as e:
        raise Bloqueo(f"could not turn the audit guard on ({type(e).__name__}); the audit cannot start.")
    return comun.AVISO if nueva else None


def leer_evento(evento: dict) -> tuple[str, dict, str]:
    """The tool call's name, input and session, checked once where the event comes in."""
    herramienta = evento.get("tool_name") or ""
    entrada = evento.get("tool_input") or {}
    sesion = evento.get("session_id") or ""
    if not (isinstance(herramienta, str) and isinstance(entrada, dict) and isinstance(sesion, str)):
        raise Bloqueo("Unreadable tool call; blocked.")
    return herramienta, entrada, sesion


def decidir(evento: dict, estado_dir: Path) -> str | None:
    """Raises Bloqueo to block. Returns the notice to show the user when this call turned the audit guard on."""
    herramienta, entrada, sesion = leer_evento(evento)

    agente = comun.agente_del_plugin(evento.get("agent_type"))
    if agente and herramienta not in comun.herramientas_de_agentes()[agente]:
        raise Bloqueo(f"Subagent {agente} may not use {herramienta}; its tools are listed in agents/{agente}.md.")

    if herramienta == "Skill" and comun.es_skill_del_plugin(entrada):
        return activar_con_el_skill(sesion, estado_dir)

    activa = comun.auditoria_activa(estado_dir, sesion)
    if comun.es_herramienta_bd(herramienta) and not activa:
        raise Bloqueo("Database tools only run inside an audit: invoke the Skill legacy-schema-audit:auditar, or ask "
                      "the user to run /legacy-schema-audit:auditar.")
    if activa:
        confinar(herramienta, entrada, sesion, proyecto_del_evento(evento), estado_dir)
    return None


def proyecto_del_evento(evento: dict) -> str:
    return os.path.realpath(evento.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def es_navegador(herramienta: str) -> bool:
    return bool(NAVEGADOR_DEL_USUARIO.search(herramienta)) or (herramienta.startswith("mcp__")
                                                               and comun.corto(herramienta).startswith("browser_"))


def confinar(herramienta: str, entrada: dict, sesion: str, proyecto: str, estado_dir: Path) -> None:
    """The rules of a session with an audit running (items 1-5, 7 and 8 of the module docstring)."""
    if es_navegador(herramienta):
        revisar_navegador(herramienta, entrada)
    elif comun.es_herramienta_bd(herramienta):
        revisar_bd(herramienta, entrada, sesion, estado_dir)
    elif herramienta in ESCRITURA:
        revisar_escritura(herramienta, entrada, proyecto)
    else:
        revisar_lectura(herramienta, entrada, proyecto)
        if herramienta == "Bash":
            revisar_bash(str(entrada.get("command", "")), proyecto)


def revisar_bd(herramienta: str, entrada: dict, sesion: str, estado_dir: Path) -> None:
    if herramienta in comun.HERRAMIENTAS_PROPIAS:
        estado = comun.leer_estado(estado_dir, sesion)
        if estado is None:
            raise Bloqueo("The plugin's SessionStart role check did not run in this session; start a new session.")
        if estado.get("lectura_segura") is False:
            raise Bloqueo(f"Database tools are blocked: {estado.get('motivo')}. Configure a read-only role.")
    if comun.corto(herramienta) in comun.SQL_LIBRE:
        try:
            comun.check_read_only(str(entrada.get("sql", "")))
        except ValueError as e:
            raise Bloqueo(f"Only one read-only SELECT is allowed ({e}).")


def revisar_escritura(herramienta: str, entrada: dict, proyecto: str) -> None:
    ruta = entrada.get("file_path") or entrada.get("notebook_path") or ""
    if not dentro_de_auditoria(ruta, proyecto):
        raise Bloqueo(f"Writing outside auditoria/ is blocked: {ruta}")
    if SECRETO.search(ruta):
        raise Bloqueo("Writing secret files is blocked.")
    if dato_personal(texto_escrito(entrada)):
        raise Bloqueo("Personal data in a deliverable is blocked (an email, phone number or tax ID). Name the column "
                      "and give counts or row ids instead of the values.")
    if herramienta == "Write":
        revisar_entregable(ruta, str(entrada.get("content") or ""))


def texto_escrito(entrada: dict) -> str:
    """Everything a Write, Edit, MultiEdit or NotebookEdit puts in the file."""
    ediciones = [e.get("new_string") for e in entrada.get("edits") or [] if isinstance(e, dict)]
    partes = (entrada.get("content"), entrada.get("new_string"), entrada.get("new_source"), *ediciones)
    return "\n".join(str(x) for x in partes if x)


def revisar_entregable(ruta: str, contenido: str) -> None:
    if ruta.endswith((".yaml", ".yml")):
        yaml_invalido(contenido)
    if os.path.basename(ruta) == "riesgos.md":
        sin_sql = [c.split("\n", 1)[0].strip()[:60] for c in re.split(r"^### ", contenido, flags=re.M)[1:]
                   if re.match(r"R-\d+", c) and not re.search(r"```sql\s*\n\s*(SELECT|WITH)\b", c, re.I)]
        if sin_sql:
            raise Bloqueo(f"Every finding needs the SELECT that proves it; missing in: {'; '.join(sin_sql[:5])}. "
                          "Add it, or move the finding to 'Not verified'.")


# The fields that carry a path for each reading tool, in the order they are checked.
CAMPOS_DE_RUTA = ("file_path", "notebook_path", "path", "pattern")


def revisar_lectura(herramienta: str, entrada: dict, proyecto: str) -> None:
    campos = LECTURA_RUTA.get(herramienta, ())
    revisar_secretos_leidos(campos, entrada)
    for campo in (c for c in CAMPOS_DE_RUTA if c in campos):
        revisar_ruta_leida(campo, str(entrada.get(campo) or ""), proyecto)
    if herramienta == "Grep" and GREP_SECRETO.search(str(entrada.get("pattern") or "")):
        raise Bloqueo("Searching files for credentials is blocked.")


def revisar_secretos_leidos(campos: tuple[str, ...], entrada: dict) -> None:
    for campo in campos:
        if SECRETO.search(str(entrada.get(campo) or "")):
            raise Bloqueo(f"Reading secrets is blocked: {entrada.get(campo)}")


def revisar_ruta_leida(campo: str, valor: str, proyecto: str) -> None:
    base = re.split(r"[*?\[{]", valor, maxsplit=1)[0] if campo == "pattern" else valor
    if campo == "pattern" and not base.startswith(("/", "~", "..")):
        return  # a relative glob pattern is resolved inside `path`, checked above
    if not lectura_permitida(base, proyecto):
        raise Bloqueo(f"Reading outside the project is blocked: {valor}")


def registrar(evento: dict, motivo: str) -> None:
    """Every block goes to auditoria/bloqueos.jsonl: tool, agent and reason, plus a hash of the input instead of the
    input itself (a blocked command can carry a password). Logging never changes the decision."""
    try:
        destino = Path(os.path.realpath(evento.get("cwd") or os.getcwd())) / "auditoria" / "bloqueos.jsonl"
        destino.parent.mkdir(parents=True, exist_ok=True)
        entrada = json.dumps(evento.get("tool_input"), sort_keys=True, ensure_ascii=False, default=str)
        linea = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                 "session": evento.get("session_id"), "agent": evento.get("agent_type") or "main",
                 "tool": evento.get("tool_name"), "reason": motivo[:300],
                 "input_sha256": hashlib.sha256(entrada.encode()).hexdigest()}
        with open(destino, "a", encoding="utf-8") as f:
            f.write(json.dumps(linea, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    estado_dir = comun.dir_estado(argv[argv.index("--estado") + 1] if "--estado" in argv else None)
    evento: dict = {}
    try:
        evento = json.load(sys.stdin)
        aviso = decidir(evento, estado_dir)
        if aviso:
            print(json.dumps({"systemMessage": aviso}, ensure_ascii=False))
        return 0
    except Bloqueo as b:
        motivo = f"legacy-schema-audit: {b}"
    except Exception as e:  # noqa: BLE001  fail closed
        motivo = f"legacy-schema-audit: guard could not decide ({type(e).__name__}); blocked."
    print(motivo, file=sys.stderr)
    if isinstance(evento, dict) and evento.get("cwd"):
        registrar(evento, motivo)
    return 2


if __name__ == "__main__":
    sys.exit(main())
