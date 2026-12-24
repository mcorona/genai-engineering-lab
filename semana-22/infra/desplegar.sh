#!/usr/bin/env bash
# Week 22, activities 4 and 5: deploys LegacyBridge on Google Cloud from the Mac (ADR 0024).
#
#   semana-22/infra/desplegar.sh            simulation: counts the module and prints the steps. No Google Cloud calls.
#   semana-22/infra/desplegar.sh --plan     read-only: the real plan against the project. Nothing is applied.
#   semana-22/infra/desplegar.sh --si       acts. Only after Manuel's OK. It plans again and applies without stopping: in a
#                                           new session --plan shows the first apply; the second adds the Cloud Run job
#                                           or service of each image, which the OK has to name too.
#
# Before the first --plan: operador.sh --si (the operator account). Before the first --si: operador.sh --agentes --si,
# and the pool that issues the user's tokens (cognito/desplegar.sh): the api refuses to start without its issuer.
# It can be repeated: a run that stopped halfway goes on from the state. The environment is described in comun.sh.
#
# The module is applied twice, because Cloud Run needs images in the repository, and the loader a version of the secret,
# that the first apply creates. Images are built with Docker on the Mac (Cloud Build is not priced in activity 1).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/comun.sh"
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
  echo "== Module: semana-22/infra/terraform (region $REGION)"
  resumen_recursos
  echo
  echo "== Before: the pool that issues the user's tokens (semana-22/infra/cognito/desplegar.sh)"
  echo "== Steps:"
  echo "  1) terraform plan and apply, without Cloud Run: APIs, KMS, accounts, network, Cloud SQL, Firestore, queue, secret, repository, Model Armor, logs"
  echo "  2) the postgres password: generated here, never printed, stored in Secret Manager and set in Cloud SQL"
  echo "  3) docker build and push of each semana-22/<service>/Dockerfile"
  echo "  4) terraform plan and apply again: the Cloud Run services and the job whose images exist, by digest"
  echo "  5) API Gateway with gcloud, once the api service exists (the pinned provider has no API Gateway resources)"
  echo "  6) the loader job semana22-cargador: seed 42, legado views, red-team fixtures with RLS, and its own checks"
  echo
  echo "Simulation. No Google Cloud calls were made. To act: desplegar.sh --si, only after Manuel's OK on the plan."
  exit 0
fi

planear() { "$TF" plan -input=false -no-color -state="$ESTADO" -var-file="$IMAGENES" -out="$ESTADO.plan"; }

aplicar() {
  planear
  "$TF" apply -input=false -no-color -state="$ESTADO" "$ESTADO.plan"
}

poner_clave() {
  # The value travels only through pipes: no argument list, no file, no Terraform state.
  local clave operacion
  clave="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
  printf '%s' "$clave" | gcloud secrets versions add semana22-bd-admin --data-file=- --project="$PROYECTO" >/dev/null
  operacion="$(printf '{"name": "postgres", "password": "%s"}' "$clave" |
    curl --silent --show-error --fail --max-time 60 --request PUT --data-binary @- \
      --header @<(printf 'Authorization: Bearer %s\nContent-Type: application/json\n' "$GOOGLE_OAUTH_ACCESS_TOKEN") \
      "https://sqladmin.googleapis.com/v1/projects/$PROYECTO/instances/semana22-bd/users?name=postgres" |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["name"])')"
  gcloud sql operations wait "$operacion" --project="$PROYECTO" --timeout=300 >/dev/null   # it fails if the operation did
}

leer_identidad() {
  # Read as data, never sourced: exactly one issuer and one client id, each with the shape Terraform also asks for.
  EMISOR_JWT="$(sed -n 's/^EMISOR_JWT=//p' "$IDENTIDAD" 2>/dev/null || true)"
  CLIENTE_JWT="$(sed -n 's/^CLIENTE_JWT=//p' "$IDENTIDAD" 2>/dev/null || true)"
  if ! [[ "$EMISOR_JWT" =~ ^https://cognito-idp\.[a-z0-9-]+\.amazonaws\.com/[a-z0-9-]+_[A-Za-z0-9]+$ &&
          "$CLIENTE_JWT" =~ ^[A-Za-z0-9]{1,128}$ ]]; then
    echo "identidad.env has no valid issuer and client id: run semana-22/infra/cognito/desplegar.sh first. Nothing was applied." >&2
    exit 2
  fi
}

publicar_imagenes() {
  # Docker pushes with the operator's token from a folder of its own: the Mac's Docker configuration never sees it.
  local servidor="$REGION-docker.pkg.dev" version anfitrion dockerfile nombre imagen digest pares=""
  version="$(git -C "$RAIZ" describe --always --abbrev=12 --exclude='*' --dirty)"   # the tag says if the tree had changes
  anfitrion="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
  mkdir "$TEMPORAL/docker"
  printf '{"auths": {"%s": {"auth": "%s"}}}' "$servidor" \
    "$(printf 'oauth2accesstoken:%s' "$GOOGLE_OAUTH_ACCESS_TOKEN" | base64 | tr -d '\n')" > "$TEMPORAL/docker/config.json"
  for dockerfile in "$RAIZ"/semana-22/*/Dockerfile; do
    nombre="$(basename "$(dirname "$dockerfile")")"
    imagen="$servidor/$PROYECTO/semana22/$nombre"
    docker build --quiet --platform linux/amd64 --provenance=false --sbom=false -f "$dockerfile" -t "$imagen:$version" "$RAIZ"
    DOCKER_HOST="$anfitrion" docker --config "$TEMPORAL/docker" push --quiet "$imagen:$version"
    digest="$(docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$imagen:$version" |
      grep -m1 -E "^$imagen@sha256:[0-9a-f]{64}\$")"
    pares+="${pares:+, }\"$nombre\": \"$digest\""
  done
  printf '{"imagenes": {%s}, "emisor_jwt": "%s", "cliente_jwt": "%s"}\n' "$pares" "$EMISOR_JWT" "$CLIENTE_JWT" > "$IMAGENES"
}

poner_gateway() {
  local url_api="$1" config="semana22-$(date +%Y%m%d%H%M%S)"
  sed "s|\${url_api}|$url_api|g" "$TF_DIR/openapi.yaml.tftpl" > "$TEMPORAL/openapi.yaml"
  if ! gcloud api-gateway apis describe semana22 --project="$PROYECTO" >/dev/null 2>&1; then
    gcloud api-gateway apis create semana22 --project="$PROYECTO" >/dev/null
  fi
  gcloud api-gateway api-configs create "$config" --api=semana22 --openapi-spec="$TEMPORAL/openapi.yaml" \
    --project="$PROYECTO" --backend-auth-service-account="semana22-gateway@${PROYECTO}.iam.gserviceaccount.com" >/dev/null
  if gcloud api-gateway gateways describe semana22 --location="$REGION" --project="$PROYECTO" >/dev/null 2>&1; then
    gcloud api-gateway gateways update semana22 --api-config="$config" --location="$REGION" --project="$PROYECTO" >/dev/null
  else
    gcloud api-gateway gateways create semana22 --api=semana22 --api-config="$config" --location="$REGION" \
      --project="$PROYECTO" >/dev/null
  fi
}

entrar_como_operador
if [[ "$MODO" == "si" ]]; then leer_identidad; fi   # before anything that bills
TEMPORAL="$(mktemp -d "${TMPDIR:-/tmp}/semana22.XXXXXX")"
trap 'rm -rf "$TEMPORAL" "$ESTADO.plan"' EXIT
"$TF" init -input=false -lockfile=readonly -no-color
if [[ "$MODO" == "plan" ]]; then
  planear
  echo "== Plan only: nothing was applied. To act: desplegar.sh --si, only after Manuel's OK on this plan."
  exit 0
fi

echo "== $(date +%T) Foundation"
aplicar
echo "== $(date +%T) The postgres password and its Secret Manager version (never printed)"
poner_clave
echo "== $(date +%T) Container images"
publicar_imagenes
echo "== $(date +%T) Cloud Run"
aplicar
URL_API="$("$TF" output -state="$ESTADO" -raw url_servicio_api)"
if [[ -n "$URL_API" ]]; then
  echo "== $(date +%T) API Gateway"
  poner_gateway "$URL_API"
fi
echo "== $(date +%T) Loader job: semana22-cargador"
gcloud run jobs execute semana22-cargador --region="$REGION" --project="$PROYECTO" --wait
echo "== $(date +%T) Done. Next: comprobar.py (read-only)."
