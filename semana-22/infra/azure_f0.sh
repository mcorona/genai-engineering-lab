#!/usr/bin/env bash
# Week 22, activity 8: the two free-tier resources of the guardrail check on Azure. The subscription's owner runs this.
#
#   semana-22/infra/azure_f0.sh                  simulation: prints what each mode does. No Azure calls.
#   semana-22/infra/azure_f0.sh --si             creates the resource group, Content Safety F0 and Language F0, and lets your
#                                                own account call them. It can be repeated.
#   semana-22/infra/azure_f0.sh --borrar --si    deletes the group and purges both resources; ends with "quedan": "nada".
#
# Cost: $0. F0 is the free tier, and nothing here creates a paid one. The resources' keys are never read: the calls use your
# session's token. No identifier is printed.
set -euo pipefail

GRUPO="legacybridge-s22"
REGION="eastus2"
ETIQUETA="semana22"
ROL="Cognitive Services User"
PREFIJO="legacybridge-s22-"

ACTUA=0
MODO="crear"
for argumento in "$@"; do
  case "$argumento" in
    --si|--yes) ACTUA=1 ;;
    --borrar|--delete) MODO="borrar" ;;
    *) echo "unrecognized argument: $argumento (use --si or --borrar --si)" >&2; exit 2 ;;
  esac
done

if [[ "$ACTUA" == 0 ]]; then
  echo "== Simulation. No Azure calls were made."
  echo "azure_f0.sh --si: registers the Microsoft.CognitiveServices provider and creates, in $REGION, the resource group"
  echo "   $GRUPO with two free-tier (F0) resources: Azure AI Content Safety and Azure AI Language. It gives your own"
  echo "   account the role \"$ROL\" on that group only."
  echo "azure_f0.sh --borrar --si: deletes that group and purges both resources."
  exit 0
fi

if ! SUSCRIPCION="$(az account show --query id --output tsv 2>/dev/null)" || [[ -z "$SUSCRIPCION" ]]; then
  echo "no active Azure session: run az login first" >&2
  exit 2
fi
PERSONA="none"
if [[ "$MODO" == "crear" ]]; then
  if ! PERSONA="$(az ad signed-in-user show --query id --output tsv 2>/dev/null)" || [[ -z "$PERSONA" ]]; then
    echo "could not read your own account's id (an expired session?)" >&2
    exit 2
  fi
fi
# Everything any tool prints, its errors included, goes without the two identifiers.
ocultar() { awk -v ids="$SUSCRIPCION|$PERSONA" '{ gsub(ids, "<id>"); print; fflush() }'; }
exec > >(ocultar) 2>&1

EXISTE="$(az group exists --name "$GRUPO")"
if [[ "$EXISTE" == "true" ]]; then
  if [[ "$(az group show --name "$GRUPO" --query tags.proyecto --output tsv)" != "$ETIQUETA" ]]; then
    echo "a resource group named $GRUPO exists without this lab's tag: nothing was changed"
    exit 1
  fi
fi

if [[ "$MODO" == "borrar" ]]; then
  if [[ "$EXISTE" == "true" ]]; then
    echo "== Deleting the resource group"
    az group delete --name "$GRUPO" --yes --output none
  fi
  # A deleted resource stays recoverable for 48 hours and keeps its name: purge it.
  borradas() {
    az cognitiveservices account list-deleted --query "[?starts_with(name, '$PREFIJO')].name" --output tsv
  }
  PENDIENTES="$(borradas)"
  for nombre in $PENDIENTES; do
    az cognitiveservices account purge --name "$nombre" --resource-group "$GRUPO" --location "$REGION" --output none
    echo "   purged one resource"
  done
  QUEDAN="$(borradas)"
  if [[ -n "$QUEDAN" || "$(az group exists --name "$GRUPO")" != "false" ]]; then
    echo '{"quedan": "revisar"}'
    exit 1
  fi
  echo '{"quedan": "nada"}'
  exit 0
fi

echo "== Registering the provider (free; it can take a few minutes the first time)"
az provider register --namespace Microsoft.CognitiveServices --wait --output none
if [[ "$EXISTE" != "true" ]]; then
  az group create --name "$GRUPO" --location "$REGION" --tags "proyecto=$ETIQUETA" --output none
fi
CUENTAS="$(az cognitiveservices account list --resource-group "$GRUPO" --query "[].name" --output tsv)"
crear() {   # crear <kind> <short name>: a free-tier resource with its own subdomain, which token access needs
  if grep -q "^$PREFIJO$2-" <<< "$CUENTAS"; then
    echo "   $1: already there"
    return 0
  fi
  local nombre
  nombre="$PREFIJO$2-$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')"
  az cognitiveservices account create --name "$nombre" --resource-group "$GRUPO" --location "$REGION" --kind "$1" \
    --sku F0 --custom-domain "$nombre" --tags "proyecto=$ETIQUETA" --yes --output none
  echo "   $1: created on the free tier F0"
}
crear ContentSafety cs
crear TextAnalytics la

az role assignment create --assignee-object-id "$PERSONA" --assignee-principal-type User --role "$ROL" \
  --scope "/subscriptions/$SUSCRIPCION/resourceGroups/$GRUPO" --output none
echo "== The two resources are ready. The role can take a few minutes to apply."
