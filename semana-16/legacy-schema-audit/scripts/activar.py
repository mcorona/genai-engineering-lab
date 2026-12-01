"""UserPromptSubmit hook of legacy-schema-audit: a prompt that runs one of the plugin's commands turns the audit guard
on for the rest of the session.

The guard (guardia.py) confines reads and writes only in a session with an audit running, so a session where the
plugin is enabled but no audit runs works as usual (the database tools stay blocked in it). The mark is saved per
session under the plugin's data folder and nothing removes it. When this run turns the guard on it shows a notice to
the user (systemMessage) and tells Claude (additionalContext); later commands in the same session print nothing.

If the mark cannot be saved, or the event cannot be read, the prompt is blocked (exit 2): no audit runs without the
guard. A prompt that runs no plugin command never touches the state. hooks.json sets onFailure: block as well.

    python3 activar.py [--estado DIR]        # event JSON on stdin
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun  # noqa: E402


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    estado_dir = comun.dir_estado(argv[argv.index("--estado") + 1] if "--estado" in argv else None)
    try:
        evento = json.load(sys.stdin)
        prompt = evento["prompt"]
        if not isinstance(prompt, str):
            raise TypeError("prompt is not text")
        if not comun.invoca_el_plugin(prompt):
            return 0
        nueva = comun.activar_auditoria(estado_dir, str(evento.get("session_id") or ""), "prompt")
    except Exception as e:  # noqa: BLE001  fail closed
        print(f"{comun.PLUGIN}: could not turn the audit guard on ({type(e).__name__}); prompt blocked.",
              file=sys.stderr)
        return 2
    if nueva:
        print(json.dumps({"systemMessage": comun.AVISO,
                          "hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                 "additionalContext": comun.CONTEXTO}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
