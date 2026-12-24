# Week 22, activity 5: what desplegar.sh and destruir.sh share (comun: common). Sourced, not run.
#
# Environment:
#   S22_TF_BIN     terraform binary (default: terraform); the pin is in semana-22/preparar/versiones.json
#   S22_ESTADO     local state file outside the repository (default: ${XDG_CONFIG_HOME:-$HOME/.config}/semana22/terraform.tfstate).
#                  Next to it, imagenes.tfvars.json holds what the second apply needs and the teardown reads again: the
#                  digests of the images this session has published, and who issues the user's tokens.
#   S22_IDENTIDAD  file that semana-22/infra/cognito/desplegar.sh writes: EMISOR_JWT= and CLIENTE_JWT= (default: next to the state)
#   S22_OPERADOR   operator account to impersonate (default: semana22-operador@<project>.iam.gserviceaccount.com)

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TF_DIR="$RAIZ/semana-22/infra/terraform"
TF="${S22_TF_BIN:-terraform}"
ESTADO="${S22_ESTADO:-${XDG_CONFIG_HOME:-$HOME/.config}/semana22/terraform.tfstate}"
IMAGENES="$(dirname "$ESTADO")/imagenes.tfvars.json"
IDENTIDAD="${S22_IDENTIDAD:-${XDG_CONFIG_HOME:-$HOME/.config}/semana22/identidad.env}"
REGION="us-central1"

entrar_como_operador() {
  # From here on: every gcloud and Terraform call acts as the operator, and nothing prints the project's identifiers.
  if ! command -v "$TF" >/dev/null 2>&1; then
    echo "terraform is not installed (expected $TF); the pin is in semana-22/preparar/versiones.json" >&2
    exit 2
  fi
  PROYECTO="$(gcloud config get-value project 2>/dev/null || true)"
  if ! [[ "$PROYECTO" =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ ]]; then
    echo "no active Google Cloud project with a project id format" >&2
    exit 2
  fi
  if ! NUMERO="$(gcloud projects describe "$PROYECTO" --format="value(projectNumber)" 2>/dev/null)"; then
    echo "could not read the project (an expired session?): gcloud's own message is not shown, because it names it" >&2
    exit 2
  fi
  export TF_VAR_proyecto="$PROYECTO" TF_VAR_numero_proyecto="$NUMERO"
  ocultar() { awk -v ids="$PROYECTO|$NUMERO" '{ gsub(ids, "<project>"); print; fflush() }'; }
  exec > >(ocultar) 2>&1   # everything any tool prints, its warnings and errors included
  export CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT="${S22_OPERADOR:-semana22-operador@${PROYECTO}.iam.gserviceaccount.com}"
  echo "== Project: <project>. Acting as the operator account (impersonated, no key file)"

  umask 077   # the state and the saved plan hold the project's identifiers
  mkdir -p "$(dirname "$ESTADO")"
  touch "$ESTADO"
  chmod 600 "$ESTADO"
  if [[ ! -f "$IMAGENES" ]]; then echo '{}' > "$IMAGENES"; fi   # a session starts with no image published
  # Terraform and Docker authenticate with the operator's short-lived token; it is never printed.
  GOOGLE_OAUTH_ACCESS_TOKEN="$(gcloud auth print-access-token)"
  export GOOGLE_OAUTH_ACCESS_TOKEN
  cd "$TF_DIR"
}
