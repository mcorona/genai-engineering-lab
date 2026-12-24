#!/usr/bin/env bash
# Week 22, activities 4 and 5: tears the Google Cloud module down and checks the inventory (ADR 0024).
#
#   semana-22/infra/destruir.sh              simulation: prints the order. No Google Cloud calls.
#   semana-22/infra/destruir.sh --inventario read-only: runs the inventory.
#   semana-22/infra/destruir.sh --si         acts: terraform destroy, then the inventory. It can be repeated.
#
# Two passes: Cloud Run keeps the subnet's addresses 1 to 2 hours after its services and jobs are gone (docs read
# 2026-12-23), so the first pass leaves the network, which costs nothing, and a second one deletes it.
# The environment is described in comun.sh; S22_CUENTA_FACTURACION is for the budget category of the inventory.
# Firestore gives the name (default) back about 5 minutes after the teardown: a new deployment waits that long.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"
MODO="simulacion"

for argumento in "$@"; do
  case "$argumento" in
    --si|--yes) MODO="si" ;;
    --inventario|--inventory) MODO="inventario" ;;
    *) echo "unrecognized argument: $argumento (use --inventario or --si; with no argument it simulates)" >&2; exit 2 ;;
  esac
done

inventario() { python3 "$RAIZ/semana-22/infra/inventario.py"; }   # it reads S22_CUENTA_FACTURACION itself

if [[ "$MODO" == "simulacion" ]]; then
  echo "== Simulation. No Google Cloud calls were made."
  echo "Order:"
  echo "  1) API Gateway with gcloud (gateway, api configs, api semana22): the pinned provider does not manage it"
  echo "  2) terraform destroy: Cloud Run services and job, Firestore, Cloud SQL, network, secret, the KMS key's versions (scheduled deletion, 24 h window) and accounts"
  echo "  3) inventory (read-only): only what outlives a session at no cost: KMS ring and key without a live version, _Default log bucket, enabled APIs, the budget and the operator account"
  echo "The network stays until a second pass, 2 hours later: Cloud Run keeps its addresses that long. It costs nothing."
  echo "To inspect without destroying: destruir.sh --inventario. To act: destruir.sh --si, with Manuel's OK."
  exit 0
fi

if [[ "$MODO" == "inventario" ]]; then
  inventario
  exit $?
fi

entrar_como_operador

echo "== $(date +%T) API Gateway (gcloud): delete gateway, api configs and api"
if gcloud api-gateway gateways describe semana22 --location="$REGION" --project="$PROYECTO" >/dev/null 2>&1; then
  gcloud api-gateway gateways delete semana22 --location="$REGION" --project="$PROYECTO" --quiet >/dev/null
fi
if gcloud api-gateway apis describe semana22 --project="$PROYECTO" >/dev/null 2>&1; then
  for config in $(gcloud api-gateway api-configs list --api=semana22 --project="$PROYECTO" --format="value(name)" 2>/dev/null |
      awk -F/ '{print $NF}'); do
    gcloud api-gateway api-configs delete "$config" --api=semana22 --project="$PROYECTO" --quiet >/dev/null
  done
  gcloud api-gateway apis delete semana22 --project="$PROYECTO" --quiet >/dev/null
fi

echo "== $(date +%T) Terraform"
"$TF" init -input=false -lockfile=readonly -no-color >/dev/null
completo=1
"$TF" destroy -input=false -no-color -auto-approve -state="$ESTADO" -var-file="$IMAGENES" || completo=0
if [[ "$completo" == 1 ]]; then rm -f "$IMAGENES"; fi   # the repository and its images are gone

echo "== $(date +%T) Inventory"
limpio=1
inventario || limpio=0
if [[ "$completo" == 0 ]]; then
  retenidas="$(gcloud compute addresses list --project="$PROYECTO" --filter="name~^serverless-ipv4" --format="value(name)" || true)"
  if [[ -n "$retenidas" ]]; then
    echo "Cloud Run still holds an address of the subnet: until it is released, Google refuses to delete the network."
  fi
  echo "The teardown is not complete. If only the network is left (redes, subredes), run it again in 2 hours; anything else, review now." >&2
  exit 3
fi
if [[ "$limpio" == 0 ]]; then
  echo "The inventory found something outside the allowed list. Review 'inesperados' (unexpected) before calling it done." >&2
  exit 1
fi
echo "== Clean inventory: only the allowed leftovers."
