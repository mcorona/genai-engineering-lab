#!/usr/bin/env bash
# Week 22, activity 4: tears the Google Cloud module down and checks the inventory (ADR 0024).
#
#   semana-22/infra/destruir.sh              simulation: prints the order. No Google Cloud calls.
#   semana-22/infra/destruir.sh --inventario read-only: runs the inventory.
#   semana-22/infra/destruir.sh --si         acts: terraform destroy, then the inventory.
#
# Environment: the same as desplegar.sh (S22_TF_BIN, S22_TFVARS, S22_OPERADOR, S22_ESTADO) and
# S22_CUENTA_FACTURACION for the budget category of the inventory. The project id is never printed: <project>.
# Firestore gives the name (default) back about 5 minutes after the teardown: a new deployment waits that long.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TF_DIR="$RAIZ/semana-22/infra/terraform"
TF="${S22_TF_BIN:-terraform}"
TFVARS="${S22_TFVARS:-$TF_DIR/lab.tfvars}"
ESTADO="${S22_ESTADO:-${XDG_CONFIG_HOME:-$HOME/.config}/semana22/terraform.tfstate}"
CUENTA="${S22_CUENTA_FACTURACION:-}"
MODO="simulacion"

for argumento in "$@"; do
  case "$argumento" in
    --si|--yes) MODO="si" ;;
    --inventario|--inventory) MODO="inventario" ;;
    *) echo "unrecognized argument: $argumento (use --inventario or --si; with no argument it simulates)" >&2; exit 2 ;;
  esac
done

inventario() {
  local extra=()
  if [[ -n "$CUENTA" ]]; then extra=(--cuenta-facturacion "$CUENTA"); fi
  python3 "$RAIZ/semana-22/infra/inventario.py" ${extra[@]+"${extra[@]}"}
}

if [[ "$MODO" == "simulacion" ]]; then
  echo "== Simulation. No Google Cloud calls were made."
  echo "Order:"
  echo "  1) API Gateway with gcloud (gateway, api configs, api semana22): the pinned provider does not manage it"
  echo "  2) terraform destroy -var-file=lab.tfvars -state=\$S22_ESTADO: Cloud Run services and job, Firestore, Cloud SQL, network, secret, the KMS key's versions (scheduled deletion, 24 h window) and accounts"
  echo "  3) inventory (read-only): only what outlives a session at no cost: KMS ring and key without a live version, _Default log bucket, enabled APIs, the budget and the operator account"
  echo "To inspect without destroying: destruir.sh --inventario. To act: destruir.sh --si, with Manuel's OK."
  exit 0
fi

if [[ "$MODO" == "inventario" ]]; then
  inventario
  exit $?
fi

if [[ ! -f "$TFVARS" ]]; then
  echo "missing $TFVARS (or S22_TFVARS): the module needs proyecto and the four image digests." >&2
  exit 2
fi
if ! command -v "$TF" >/dev/null 2>&1; then
  echo "terraform is not installed (expected $TF); the pin is in semana-22/preparar/versiones.json" >&2
  exit 2
fi

PROYECTO="$(gcloud config get-value project 2>/dev/null || true)"
if ! [[ "$PROYECTO" =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ ]]; then
  echo "no active Google Cloud project with a project id format" >&2
  exit 2
fi
OPERADOR="${S22_OPERADOR:-semana22-operador@${PROYECTO}.iam.gserviceaccount.com}"
echo "== Project: <project> (resolved at run time, not printed)"
NUMERO="$(gcloud projects describe "$PROYECTO" --format="value(projectNumber)")"
export TF_VAR_numero_proyecto="$NUMERO"
ocultar() { awk -v ids="$PROYECTO|$NUMERO" '{ gsub(ids, "<project>"); print; fflush() }'; }
exec > >(ocultar) 2>&1   # from here on, everything any tool prints, its warnings and errors included
export CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT="$OPERADOR"   # every gcloud call below acts as the operator
umask 077   # Terraform rewrites the state, which holds the project's identifiers
TOKEN="$(gcloud auth print-access-token)"
export GOOGLE_OAUTH_ACCESS_TOKEN="$TOKEN"
unset TOKEN

echo "== API Gateway (gcloud): delete gateway, api configs and api"
if gcloud api-gateway gateways describe semana22 --location=us-central1 --project="$PROYECTO" >/dev/null 2>&1; then
  gcloud api-gateway gateways delete semana22 --location=us-central1 --project="$PROYECTO" --quiet >/dev/null
fi
if gcloud api-gateway apis describe semana22 --project="$PROYECTO" >/dev/null 2>&1; then
  for config in $(gcloud api-gateway api-configs list --api=semana22 --project="$PROYECTO" --format="value(name)" 2>/dev/null |
      awk -F/ '{print $NF}'); do
    gcloud api-gateway api-configs delete "$config" --api=semana22 --project="$PROYECTO" --quiet >/dev/null
  done
  gcloud api-gateway apis delete semana22 --project="$PROYECTO" --quiet >/dev/null
fi

cd "$TF_DIR"
"$TF" destroy -input=false -no-color -auto-approve -state="$ESTADO" -var-file="$TFVARS"

set +e
inventario
codigo=$?
set -e
if [[ "$codigo" -ne 0 ]]; then
  echo "The inventory found something outside the allowed list. Review 'inesperados' (unexpected) before calling it done." >&2
  exit "$codigo"
fi
echo "== Clean inventory: only the allowed leftovers."
