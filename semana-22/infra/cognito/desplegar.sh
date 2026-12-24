#!/usr/bin/env bash
# Week 22, activity 6: the AWS identity that issues the users' tokens (ADR 0024, section 6). A Cognito pool in us-east-1
# with the pre-token trigger V2 of semana-19 (ADR 0009). Lab only; no bootstrap, nothing else left in the account.
#
#   semana-22/infra/cognito/desplegar.sh            simulation: checks the template and prints the steps. No AWS calls.
#   S19_PERFIL=<profile> semana-22/infra/cognito/desplegar.sh --si
#                                                   acts: creates or updates the stack, writes the identity file
#                                                   (mode 0600, outside the repository) and creates the two test users.
#
# Only after Manuel's OK. It can be repeated: an update with no changes is not an error. emitir_tokens.sh mints the
# tokens afterwards. The pool id is not printed; nothing secret is printed at all.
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
  echo "== Template: the resources it creates, read locally"
  "$PYTHON" -B "$NUBE" plantilla
  echo
  echo "== Steps:"
  echo "  1) check the template: the resources above, read locally"
  echo "  2) stack semana22-identidad in us-east-1, with CAPABILITY_IAM and the tag proyecto=semana22 (create or update)"
  echo "  3) identity file $IDENTIDAD (mode 0600): EMISOR_JWT and CLIENTE_JWT; a new pool drops the old passwords and tokens"
  echo "  4) the test users analista-prueba and comprador-prueba (passwords to a 0600 file, never printed)"
  echo
  echo "Simulation. No AWS calls were made. To act: S19_PERFIL=<profile> desplegar.sh --si, after Manuel's OK."
  exit 0
fi

exigir_perfil
exigir_boto3
ocultar_identificadores
echo "== $(date +%T) Template"
"$PYTHON" -B "$NUBE" plantilla
echo "== $(date +%T) Stack and identity file"
"$PYTHON" -B "$NUBE" desplegar
echo "== $(date +%T) Test users"
"$PYTHON" -B "$NUBE" usuarios
echo "== $(date +%T) Done. Next: emitir_tokens.sh (mints the tokens, mode 0600)."
