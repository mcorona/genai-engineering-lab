#!/usr/bin/env bash
# Week 22, activity 4: the operator account that runs the Terraform module (ADR 0024, section 4). The project's owner
# runs this script with their own session; everything after it (desplegar.sh, destruir.sh) acts as the operator.
#
#   semana-22/infra/operador.sh                  simulation: prints what each mode does. No Google Cloud calls.
#   semana-22/infra/operador.sh --si             creates the account, its roles and the owner's right to impersonate it.
#                                                It can be repeated: what already exists stays as it is.
#   semana-22/infra/operador.sh --agentes --si   once, before the first deployment: enables three APIs and creates the
#                                                Google service agents that encrypt with the KMS key; then enables the
#                                                Compute Engine API and takes the Editor role from its default account.
#   semana-22/infra/operador.sh --borrar --si    at the end of the week: removes the roles, then the account.
#
# Cost: $0. No key is ever created: the owner impersonates the account with short-lived tokens. No identifier is printed.
#
# The operator is neither Owner nor Editor, and it cannot touch the billing account: the budget is created once, by the
# owner, in activity 5. It manages the project's IAM policy only for the roles in CONCEDIBLES (an IAM condition), so it
# cannot give itself, or anyone, another project role. What remains: it administers the project's service accounts, so
# it could act as a stronger one if there were any. Enabling the Compute Engine API creates one: its default account, with
# Editor in a project without an organization. No service here uses it, so --agentes enables the API as the owner and
# takes that role away before the operator first deploys; comprobar.py checks it again after each deployment.
set -euo pipefail

CUENTA="semana22-operador"
ROLES=(
  roles/serviceusage.serviceUsageAdmin
  roles/cloudkms.admin
  roles/iam.serviceAccountAdmin
  roles/iam.serviceAccountUser
  roles/compute.networkAdmin
  roles/compute.securityAdmin
  roles/dns.admin
  roles/cloudsql.admin
  roles/datastore.owner
  roles/cloudtasks.admin
  roles/secretmanager.admin
  roles/artifactregistry.admin
  roles/run.admin
  roles/apigateway.admin
  roles/modelarmor.admin
  roles/dlp.inspectTemplatesEditor
  roles/dlp.deidentifyTemplatesEditor
  roles/logging.configWriter
)
# The project roles the module gives its accounts (locals.tf, iam_proyecto; a test holds them equal). IAM admits ten.
ROL_CONDICIONADO="roles/resourcemanager.projectIamAdmin"
CONCEDIBLES=(
  roles/datastore.user
  roles/cloudtasks.enqueuer
  roles/aiplatform.user
  roles/modelarmor.user
  roles/telemetry.writer
  roles/serviceusage.serviceUsageConsumer
  roles/cloudsql.client
  roles/cloudsql.instanceUser
)
AGENTES=(sqladmin firestore secretmanager)
DOMINIO_COMPUTO="developer.gserviceaccount.com"

ACTUA=0
MODO="crear"
for argumento in "$@"; do
  case "$argumento" in
    --si|--yes) ACTUA=1 ;;
    --agentes|--agents) MODO="agentes" ;;
    --borrar|--delete) MODO="borrar" ;;
    *) echo "unrecognized argument: $argumento (use --si, --agentes --si or --borrar --si)" >&2; exit 2 ;;
  esac
done

if [[ "$ACTUA" == 0 ]]; then
  echo "== Simulation. No Google Cloud calls were made."
  echo "operador.sh --si: creates $CUENTA with these project roles:"
  printf '   %s\n' "${ROLES[@]}"
  echo "   $ROL_CONDICIONADO, only to grant or remove:"
  printf '      %s\n' "${CONCEDIBLES[@]}"
  echo "   and lets your own account impersonate it. No key is created."
  echo "operador.sh --agentes --si: enables these APIs and creates their service agents: ${AGENTES[*]};"
  echo "   then enables compute and removes the Editor role of its default account, which nothing here uses."
  echo "operador.sh --borrar --si: removes the roles, then the account."
  exit 0
fi

PROYECTO="$(gcloud config get-value project 2>/dev/null || true)"
YO="$(gcloud config get-value account 2>/dev/null || true)"
if ! [[ "$PROYECTO" =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ && "$YO" == *@* ]]; then
  echo "no active Google Cloud session with a project" >&2
  exit 2
fi
if ! NUMERO="$(gcloud projects describe "$PROYECTO" --format="value(projectNumber)" 2>/dev/null)"; then
  echo "could not read the project (an expired session?): gcloud's own message is not shown, because it names it" >&2
  exit 2
fi
OPERADOR="$CUENTA@${PROYECTO}.iam.gserviceaccount.com"
ocultar() {
  awk -v ids="$PROYECTO|$NUMERO" -v yo="${YO//+/[+]}" '{ gsub(yo, "<you>"); gsub(ids, "<project>"); print; fflush() }'
}
exec > >(ocultar) 2>&1

# A new account takes a while to exist for the rest of IAM: the first uses can be refused.
reintentar() {
  local intento
  for intento in 1 2 3 4 5 6 7 8 9 10 11; do
    if "$@" >/dev/null 2>&1; then return 0; fi
    sleep "${S22_ESPERA_S:-10}"
  done
  "$@" >/dev/null
}

leer_roles() {   # ROLES_LEIDOS: the project roles of one member. A read that fails stops the script: it is not "no roles"
  if ! ROLES_LEIDOS="$(gcloud projects get-iam-policy "$PROYECTO" --flatten="bindings[].members" \
      --format="value(bindings.role)" --filter="bindings.members:$1")"; then
    echo "could not read the project's policy: nothing was concluded. Run this again." >&2
    exit 1
  fi
}

es_editora() {   # the default Compute Engine account has Editor
  leer_roles "$COMPUTO"
  grep -qx "roles/editor" <<< "$ROLES_LEIDOS"
}

if [[ "$MODO" == "agentes" ]]; then
  for servicio in "${AGENTES[@]}"; do
    gcloud services enable "$servicio.googleapis.com" --project="$PROYECTO"
    gcloud beta services identity create --service="$servicio.googleapis.com" --project="$PROYECTO" >/dev/null
    echo "   $servicio: API enabled, service agent ready"
  done
  COMPUTO="${NUMERO}-compute@${DOMINIO_COMPUTO}"
  gcloud services enable compute.googleapis.com --project="$PROYECTO"
  reintentar gcloud iam service-accounts describe "$COMPUTO" --project="$PROYECTO"
  # Its role arrives a while after the account: one look too early would call it clean. Up to 2 minutes, always if the
  # role was already taken away.
  echo "   compute: API enabled; waiting for its default account's Editor role, to remove it"
  for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do
    if es_editora; then break; fi
    sleep "${S22_ESPERA_S:-10}"
  done
  if ! es_editora; then
    echo "   compute: Editor was not seen in the wait. If it was never removed before, check with comprobar.py before deploying"
    exit 0
  else
    gcloud projects remove-iam-policy-binding "$PROYECTO" --member="serviceAccount:$COMPUTO" --role=roles/editor --all \
      --format=none >/dev/null
  fi
  if es_editora; then
    echo "the default Compute Engine account still has Editor: do not deploy yet, and run this again." >&2
    exit 1
  fi
  echo "   compute: API enabled, its default account has no Editor role"
  exit 0
fi

if [[ "$MODO" == "borrar" ]]; then
  for rol in "${ROLES[@]}" "$ROL_CONDICIONADO"; do
    # --all: whatever its condition. A role that is already gone is not an error; the check below decides.
    gcloud projects remove-iam-policy-binding "$PROYECTO" --member="serviceAccount:$OPERADOR" --role="$rol" --all \
      --format=none >/dev/null 2>&1 || true
  done
  leer_roles "$OPERADOR"
  if [[ -n "$ROLES_LEIDOS" ]]; then
    echo "$CUENTA still has a role in the project; the account was not deleted." >&2
    exit 1
  fi
  gcloud iam service-accounts delete "$OPERADOR" --project="$PROYECTO" --quiet
  echo "== $CUENTA and its roles are gone."
  exit 0
fi

if gcloud iam service-accounts describe "$OPERADOR" --project="$PROYECTO" >/dev/null 2>&1; then
  echo "== $CUENTA already exists"
else
  gcloud iam service-accounts create "$CUENTA" --project="$PROYECTO" --display-name="$CUENTA" \
    --description="Runs the week 22 Terraform module; impersonated by the owner, no key"
fi
for rol in "${ROLES[@]}"; do
  reintentar gcloud projects add-iam-policy-binding "$PROYECTO" --member="serviceAccount:$OPERADOR" --role="$rol" \
    --condition=None --format=none
  echo "   $rol"
done

CONDICION="$(mktemp "${TMPDIR:-/tmp}/semana22-condicion.XXXXXX")"
trap 'rm -f "$CONDICION"' EXIT
lista="$(printf "'%s'," "${CONCEDIBLES[@]}")"
cat > "$CONDICION" <<JSON
{"title": "semana22-module-roles-only",
 "description": "Only the project roles the week 22 module gives its accounts",
 "expression": "api.getAttribute('iam.googleapis.com/modifiedGrantsByRole', []).hasOnly([${lista%,}])"}
JSON
reintentar gcloud projects add-iam-policy-binding "$PROYECTO" --member="serviceAccount:$OPERADOR" \
  --role="$ROL_CONDICIONADO" --condition-from-file="$CONDICION" --format=none
echo "   $ROL_CONDICIONADO (only for the module's ${#CONCEDIBLES[@]} roles)"

reintentar gcloud iam service-accounts add-iam-policy-binding "$OPERADOR" --project="$PROYECTO" --member="user:$YO" \
  --role=roles/iam.serviceAccountTokenCreator --condition=None --format=none
reintentar gcloud auth print-access-token --impersonate-service-account="$OPERADOR"
echo "== $CUENTA is ready: you can impersonate it, and it has no key."
