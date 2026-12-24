#!/usr/bin/env bash
# Week 22, activity 6: mints the tokens of the two test users (analista, comprador) with ADMIN_USER_PASSWORD_AUTH and
# writes them to a 0600 file outside the repository, as `usuario:token` lines (the format semana-21's reader accepts).
#
#   semana-22/infra/cognito/emitir_tokens.sh        simulation: prints the plan. No AWS calls.
#   S19_PERFIL=<profile> semana-22/infra/cognito/emitir_tokens.sh --si
#                                                   acts: signs both users in and writes the token file.
#
# The tokens last 60 minutes. They are never printed and never put on a command line. Run it after desplegar.sh --si.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"
MODO="simulacion"

for argumento in "$@"; do
  case "$argumento" in
    --si|--yes) MODO="si" ;;
    *) echo "unrecognized argument: $argumento (use --si; with no argument it simulates)" >&2; exit 2 ;;
  esac
done

if [[ "$MODO" == "simulacion" ]]; then
  echo "== Plan"
  echo "  1) sign analista-prueba and comprador-prueba in with ADMIN_USER_PASSWORD_AUTH (passwords from the 0600 file)"
  echo "  2) write analista:<token> and comprador:<token> to $CARPETA_CONFIG/tokens (mode 0600). Lifetime: 60 minutes."
  echo
  echo "Simulation. No AWS calls were made. To act: S19_PERFIL=<profile> emitir_tokens.sh --si, after Manuel's OK."
  exit 0
fi

exigir_perfil
exigir_boto3
ocultar_identificadores
echo "== $(date +%T) Tokens"
"$PYTHON" -B "$NUBE" tokens
