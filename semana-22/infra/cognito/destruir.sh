#!/usr/bin/env bash
# Week 22, activity 6: deletes the AWS identity (stack semana22-identidad) and the local files that go with it, then lists
# what semana22 still has in the account (ADR 0024, section 6).
#
#   semana-22/infra/cognito/destruir.sh             simulation: prints the order. No AWS calls.
#   S19_PERFIL=<profile> semana-22/infra/cognito/destruir.sh --si
#                                                   acts: deletes the stack and waits; removes the identity, passwords
#                                                   and tokens files; lists what is left (read only). Prints "nada" only
#                                                   when every listing ran and found nothing.
#
# If the stack does not finish deleting, the local files stay and the script fails. Run it after Manuel's OK.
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
  echo "== Simulation. No AWS calls were made."
  echo "Order:"
  echo "  1) delete the stack semana22-identidad and wait for DELETE_COMPLETE"
  echo "  2) remove the local files: identidad.env, usuarios-prueba.env, tokens (in $CARPETA_CONFIG)"
  echo "  3) list, read only, the semana22 user pools, Lambda functions and log groups that are left"
  echo "To act: S19_PERFIL=<profile> destruir.sh --si, after Manuel's OK."
  exit 0
fi

exigir_perfil
exigir_boto3
ocultar_identificadores
echo "== $(date +%T) Stack, local files and the listing"
"$PYTHON" -B "$NUBE" destruir
