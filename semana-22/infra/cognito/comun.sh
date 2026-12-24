# Week 22, activity 6: what the AWS identity scripts share (comun: common). Sourced, not run.
#
# Environment:
#   S19_PERFIL     the AWS profile every call uses. No default: a script that acts refuses without it.
#   S22_IDENTIDAD  the identity file (default: ${XDG_CONFIG_HOME:-$HOME/.config}/semana22/identidad.env). The Google Cloud
#                  scripts read EMISOR_JWT and CLIENTE_JWT from it. The passwords (usuarios-prueba.env) and the tokens
#                  (tokens) sit in the same folder, mode 0600.
#   S22_PYTHON     the Python that runs nube.py; it needs boto3. Default: the repository's environment (.venv), then python3.

COGNITO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NUBE="$COGNITO_DIR/nube.py"
PLANTILLA="$COGNITO_DIR/plantilla.json"
CARPETA_CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/semana22"
IDENTIDAD="${S22_IDENTIDAD:-$CARPETA_CONFIG/identidad.env}"
PYTHON="$COGNITO_DIR/../../../.venv/bin/python3"
[[ -x "$PYTHON" ]] || PYTHON="python3"
PYTHON="${S22_PYTHON:-$PYTHON}"

exigir_boto3() {
  if ! "$PYTHON" -B -c 'import boto3' 2>/dev/null; then
    echo "$PYTHON has no boto3: run uv sync --group semana22, or name another Python in S22_PYTHON" >&2
    exit 2
  fi
}

exigir_perfil() {
  if [[ -z "${S19_PERFIL:-}" ]]; then
    echo "S19_PERFIL is not set: name the AWS profile the script acts with (there is no default)" >&2
    exit 2
  fi
}

ocultar_identificadores() {
  # Account ids and pool ids are masked in everything the script prints, Python's output included.
  exec > >(sed -E 's/[0-9]{12}/<cuenta>/g; s/[a-z]{2}-[a-z]+-[0-9]_[A-Za-z0-9]+/<pool>/g') 2>&1
}
