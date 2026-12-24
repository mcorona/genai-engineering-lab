#!/usr/bin/env bash
# Week 22, activity 4: deploys LegacyBridge on Google Cloud from the Mac (ADR 0024).
#
#   semana-22/infra/desplegar.sh            simulation: counts the module and prints the steps. No Google Cloud calls.
#   semana-22/infra/desplegar.sh --plan     read-only: the real plan against the project. Nothing is applied.
#   semana-22/infra/desplegar.sh --si       acts. Only after Manuel's OK for the exact plan --plan showed.
#
# Before the first --plan (activity 5): the operator account exists with its roles, and Manuel can impersonate it.
#
# Environment:
#   S22_TF_BIN     terraform binary (default: terraform); the pin is in semana-22/preparar/versiones.json
#   S22_TFVARS     variables: proyecto, cuenta_facturacion and the four image digests (default:
#                  semana-22/infra/terraform/lab.tfvars; ignored by git)
#   S22_OPERADOR   operator account to impersonate (default: semana22-operador@<project>.iam.gserviceaccount.com)
#   S22_ESTADO     local state file outside the repository (default: ${XDG_CONFIG_HOME:-$HOME/.config}/semana22/terraform.tfstate)
#
# Container images are built locally on the Mac with Docker and pushed by digest to Artifact Registry `semana22`
# (Cloud Build is not priced in activity 1, so it is not used). The project id is never printed: <project>.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TF_DIR="$RAIZ/semana-22/infra/terraform"
TF="${S22_TF_BIN:-terraform}"
TFVARS="${S22_TFVARS:-$TF_DIR/lab.tfvars}"
ESTADO="${S22_ESTADO:-${XDG_CONFIG_HOME:-$HOME/.config}/semana22/terraform.tfstate}"
MODO="simulacion"

for argumento in "$@"; do
  case "$argumento" in
    --si|--yes) MODO="si" ;;
    --plan) MODO="plan" ;;
    *) echo "unrecognized argument: $argumento (use --plan or --si; with no argument it simulates)" >&2; exit 2 ;;
  esac
done

resumen_recursos() {
  # Resource blocks by type, counted from the module's .tf files: no cloud, no Terraform.
  awk '/^resource "/ { c[$2]++ } END { for (t in c) printf "   %3d  %s\n", c[t], t }' \
    "$TF_DIR"/*.tf | sed 's/"//g' | sort -k2
}

if [[ "$MODO" == "simulacion" ]]; then
  echo "== Module: semana-22/infra/terraform (region us-central1)"
  resumen_recursos
  echo
  echo "== Steps:"
  echo "  1) terraform init (local state at \$S22_ESTADO, mode 600, outside the repository)"
  echo "  2) terraform plan -var-file=lab.tfvars, then apply of the saved plan: APIs, KMS, accounts, network, Cloud SQL, Firestore, queue, secret, Model Armor, Cloud Run, logs, budget"
  echo "  3) API Gateway with gcloud (the pinned provider has no API Gateway resources): api semana22, config from openapi.yaml.tftpl, gateway us-central1, signing as semana22-gateway"
  echo "  4) post-apply: generate the postgres password (never printed), gcloud sql users set-password, Secret Manager version semana22-bd-admin"
  echo "  5) gcloud run jobs execute semana22-cargador --wait (seed 42, legado views, red-team fixtures with RLS)"
  echo "  6) inventory (read-only): python semana-22/infra/inventario.py"
  echo
  echo "Simulation. No Google Cloud calls were made. To act: desplegar.sh --si, only after Manuel's OK on the plan."
  exit 0
fi

if [[ ! -f "$TFVARS" ]]; then
  echo "missing $TFVARS (or S22_TFVARS): the module needs proyecto, cuenta_facturacion and the four image digests." >&2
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
echo "== Operator: <operator> (impersonated, no key file)"
NUMERO="$(gcloud projects describe "$PROYECTO" --format="value(projectNumber)")"
export TF_VAR_numero_proyecto="$NUMERO"
ocultar() { awk -v ids="$PROYECTO|$NUMERO" '{ gsub(ids, "<project>"); print; fflush() }'; }
exec > >(ocultar) 2>&1   # from here on, everything any tool prints, its warnings and errors included
export CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT="$OPERADOR"   # every gcloud call below acts as the operator
umask 077  # the state and the saved plan hold the project and the billing account
mkdir -p "$(dirname "$ESTADO")"
touch "$ESTADO"
chmod 600 "$ESTADO"

# Terraform authenticates with the operator's short-lived token; it stays in this process and is never printed.
TOKEN="$(gcloud auth print-access-token)"
export GOOGLE_OAUTH_ACCESS_TOKEN="$TOKEN"
unset TOKEN

cd "$TF_DIR"
"$TF" init -input=false -lockfile=readonly -no-color
"$TF" plan -input=false -no-color -state="$ESTADO" -var-file="$TFVARS" -out="$ESTADO.plan"
if [[ "$MODO" == "plan" ]]; then
  rm -f "$ESTADO.plan"
  echo "== Plan only: nothing was applied. To act: desplegar.sh --si, only after Manuel's OK on this plan."
  exit 0
fi

echo "== Service agents that use the KMS key (the pinned provider has no resource for them)"
for servicio in sqladmin firestore secretmanager; do
  gcloud services enable "$servicio.googleapis.com" --project="$PROYECTO" >/dev/null
  gcloud beta services identity create --service="$servicio.googleapis.com" --project="$PROYECTO" >/dev/null
done
"$TF" apply -input=false -no-color -state="$ESTADO" "$ESTADO.plan"
rm -f "$ESTADO.plan"

echo "== API Gateway (gcloud: the pinned provider has no API Gateway resources)"
URL_API="$("$TF" output -state="$ESTADO" -raw url_servicio_api)"
OPENAPI="$(mktemp "${TMPDIR:-/tmp}/semana22-openapi.XXXXXX")"
sed "s|\${url_api}|$URL_API|g" "$TF_DIR/openapi.yaml.tftpl" > "$OPENAPI"
CONFIG="semana22-$(date +%Y%m%d%H%M%S)"
if ! gcloud api-gateway apis describe semana22 --project="$PROYECTO" >/dev/null 2>&1; then
  gcloud api-gateway apis create semana22 --project="$PROYECTO" >/dev/null
fi
gcloud api-gateway api-configs create "$CONFIG" --api=semana22 --openapi-spec="$OPENAPI" --project="$PROYECTO" \
  --backend-auth-service-account="semana22-gateway@${PROYECTO}.iam.gserviceaccount.com" >/dev/null
if gcloud api-gateway gateways describe semana22 --location=us-central1 --project="$PROYECTO" >/dev/null 2>&1; then
  gcloud api-gateway gateways update semana22 --api-config="$CONFIG" --location=us-central1 --project="$PROYECTO" >/dev/null
else
  gcloud api-gateway gateways create semana22 --api=semana22 --api-config="$CONFIG" --location=us-central1 \
    --project="$PROYECTO" >/dev/null
fi
rm -f "$OPENAPI"

echo "== Post-apply: the postgres password and its Secret Manager version (never printed)"
CLAVE="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
# gcloud keeps each command's arguments in its own log files: not for this one.
CLOUDSDK_CORE_DISABLE_FILE_LOGGING=1 gcloud sql users set-password postgres --instance=semana22-bd --password="$CLAVE" --project="$PROYECTO" >/dev/null
printf '%s' "$CLAVE" | gcloud secrets versions add semana22-bd-admin --data-file=- --project="$PROYECTO" >/dev/null
unset CLAVE
echo "== Loader job: semana22-cargador (seed 42, legado views, red-team fixtures with RLS)"
gcloud run jobs execute semana22-cargador --region=us-central1 --project="$PROYECTO" --wait
echo "== Done. Check with the inventory (read-only) before the next session."
