"""Week 22, activity 6: the AWS calls of the identity (ADR 0024, section 6), through boto3 (pinned in the semana22 group).

Subcommands, called by desplegar.sh, emitir_tokens.sh and destruir.sh:
  plantilla   reads plantilla.json and counts its resources (no AWS call)
  desplegar   creates or updates the stack semana22-identidad, then writes the identity file
  usuarios    creates the two test users through semana-19's usuarios.py, narrowed to them
  tokens      signs both users in with ADMIN_USER_PASSWORD_AUTH and writes the token file
  destruir    deletes the stack and the local files, then lists what semana22 leaves in the account

The profile comes from S19_PERFIL (no default). Passwords and tokens never reach argv, stdout or stderr; an AWS error
is reported by its code and operation only.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections import Counter
from pathlib import Path

from botocore.exceptions import ClientError, WaiterError

import identidad_aws as identidad  # not `identidad`: that name is week 22's API module (api/identidad.py)

REGION = identidad.REGION
PILA = "semana22-identidad"
PREFIJO = "semana22"
ETIQUETAS = [{"Key": "proyecto", "Value": PREFIJO}]
COGNITO = Path(__file__).resolve().parent
PLANTILLA = COGNITO / "plantilla.json"
USUARIOS_S19 = COGNITO.parents[2] / "semana-19" / "infra" / "usuarios.py"
NOMBRES_DE_PRUEBA = ("analista-prueba", "comprador-prueba")
# token key (what semana-21's reader expects), test user, password key in usuarios-prueba.env
PARES_TOKEN = (("analista", "analista-prueba", "ANALISTA_PRUEBA_PASSWORD"),
               ("comprador", "comprador-prueba", "COMPRADOR_PRUEBA_PASSWORD"))


def ruta_identidad() -> Path:
    return Path(os.environ.get("S22_IDENTIDAD") or identidad.carpeta_de_config() / "identidad.env")


def ruta_usuarios() -> Path:
    return identidad.carpeta_de_config() / "usuarios-prueba.env"


def ruta_tokens() -> Path:
    return identidad.carpeta_de_config() / "tokens"


def _sesion():
    import boto3  # not imported by plantilla, which needs no AWS
    return boto3.Session(profile_name=os.environ["S19_PERFIL"], region_name=REGION)


def _mensaje(error: ClientError) -> str:
    return error.response["Error"].get("Message", "")


# ---- plantilla ------------------------------------------------------------------------------------------------------

def plantilla() -> list[str]:
    recursos = Counter(recurso["Type"] for recurso in json.loads(PLANTILLA.read_text(encoding="utf-8"))["Resources"]
                       .values())
    return [f"   {cuantos:3d}  {tipo}" for tipo, cuantos in sorted(recursos.items())]


# ---- desplegar ------------------------------------------------------------------------------------------------------

def _pila_existe(cfn) -> bool:
    try:
        cfn.describe_stacks(StackName=PILA)
    except ClientError as error:
        if "does not exist" in _mensaje(error):
            return False
        raise
    return True


def _esperar(cfn, nombre: str) -> None:
    try:
        cfn.get_waiter(nombre).wait(StackName=PILA)
    except WaiterError:
        raise identidad.ErrorIdentidad(f"the stack did not reach {nombre}: read its events in the console") from None


def desplegar_pila(cfn, texto: str) -> str:
    """Creates the stack or updates it. Returns what happened; an update with no changes is not an error."""
    if not _pila_existe(cfn):
        cfn.create_stack(StackName=PILA, TemplateBody=texto, Capabilities=["CAPABILITY_IAM"], Tags=ETIQUETAS)
        _esperar(cfn, "stack_create_complete")
        return "creada"
    try:
        cfn.update_stack(StackName=PILA, TemplateBody=texto, Capabilities=["CAPABILITY_IAM"], Tags=ETIQUETAS)
    except ClientError as error:
        if "No updates are to be performed" in _mensaje(error):
            return "sin cambios"
        raise
    _esperar(cfn, "stack_update_complete")
    return "actualizada"


def salidas_de(cfn) -> list[dict]:
    return cfn.describe_stacks(StackName=PILA)["Stacks"][0].get("Outputs", [])


def desplegar() -> list[str]:
    cfn = _sesion().client("cloudformation")
    estado = desplegar_pila(cfn, PLANTILLA.read_text(encoding="utf-8"))
    identidad.escribir_identidad(ruta_identidad(), identidad.datos_de_salidas(salidas_de(cfn)),
                                 ruta_usuarios(), ruta_tokens())
    return [f"stack: {estado}", f"identity file: {ruta_identidad()}"]


# ---- usuarios -------------------------------------------------------------------------------------------------------

def _cargar_usuarios_s19():
    spec = importlib.util.spec_from_file_location("usuarios_semana19", USUARIOS_S19)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def usuarios_prueba(cliente, pool: str, ruta: Path) -> list[str]:
    """Creates the two test users with semana-19's usuarios.py, narrowed to them. Returns status lines, no secret."""
    modulo = _cargar_usuarios_s19()
    modulo.USUARIOS = [usuario for usuario in modulo.USUARIOS if usuario[0] in NOMBRES_DE_PRUEBA]
    return modulo.crear(pool, cliente, True, ruta)


def usuarios() -> list[str]:
    pool, _ = identidad.leer_identidad(ruta_identidad())
    return usuarios_prueba(_sesion().client("cognito-idp"), pool, ruta_usuarios())


# ---- tokens ---------------------------------------------------------------------------------------------------------

def _clave(claves: dict[str, str], nombre: str) -> str:
    if nombre not in claves:
        raise identidad.ErrorIdentidad(f"{nombre} is missing from the passwords file: destroy and deploy again")
    return claves[nombre]


def _token_de(cliente, pool: str, cliente_id: str, usuario: str, contrasena: str) -> str:
    try:
        respuesta = cliente.admin_initiate_auth(
            UserPoolId=pool, ClientId=cliente_id, AuthFlow="ADMIN_USER_PASSWORD_AUTH",
            AuthParameters={"USERNAME": usuario, "PASSWORD": contrasena})
    except ClientError as error:
        raise identidad.ErrorIdentidad(f"sign-in of {usuario} refused: {error.response['Error']['Code']}") from None
    resultado = respuesta.get("AuthenticationResult")
    if not resultado:
        raise identidad.ErrorIdentidad(f"sign-in of {usuario} needs a challenge: {respuesta.get('ChallengeName')}")
    token = resultado["AccessToken"]
    if not identidad.TOKEN_RE.fullmatch(token):
        raise identidad.ErrorIdentidad(f"the access token of {usuario} has an unexpected format")
    return token


def emitir_tokens(cliente, pool: str, cliente_id: str, archivo_usuarios: Path, archivo_tokens: Path) -> None:
    """Signs both test users in and writes `usuario:token` lines (mode 0600). No token or password is printed."""
    claves = identidad.claves_privadas(archivo_usuarios)
    lineas = []
    for clave_token, usuario, clave_env in PARES_TOKEN:
        token = _token_de(cliente, pool, cliente_id, usuario, _clave(claves, clave_env))
        lineas.append(f"{clave_token}:{token}")
    identidad.escribir_privado(archivo_tokens, "\n".join(lineas) + "\n")


def tokens() -> list[str]:
    pool, cliente_id = identidad.leer_identidad(ruta_identidad())
    emitir_tokens(_sesion().client("cognito-idp"), pool, cliente_id, ruta_usuarios(), ruta_tokens())
    return [f"tokens written: {ruta_tokens()} (analista, comprador; valid 60 minutes)"]


# ---- destruir -------------------------------------------------------------------------------------------------------

def destruir_pila(cfn) -> None:
    """Deletes the stack and waits for it. A stack that does not finish raises, and the caller removes nothing."""
    cfn.delete_stack(StackName=PILA)
    try:
        cfn.get_waiter("stack_delete_complete").wait(StackName=PILA)
    except WaiterError:
        raise identidad.ErrorIdentidad("the stack did not reach DELETE_COMPLETE: its events are in the console") from None


def _nombres(cliente, operacion: str, lista: str, campo: str, prefijo: str, **argumentos) -> list[str]:
    try:
        paginas = cliente.get_paginator(operacion).paginate(**argumentos)
        return [elemento[campo] for pagina in paginas for elemento in pagina.get(lista, [])
                if elemento[campo].startswith(prefijo)]
    except Exception as error:  # a failed listing is never an empty one: only the call and the error type are named
        mensaje = f"the listing {operacion} failed ({type(error).__name__}): nothing is verified"
        raise identidad.ErrorIdentidad(mensaje) from None


def restos(cognito, funciones, registros) -> list[str]:
    """Names of the semana22 resources still in the account, read only. Raises if any listing fails."""
    return (_nombres(cognito, "list_user_pools", "UserPools", "Name", PREFIJO, MaxResults=60)
            + _nombres(funciones, "list_functions", "Functions", "FunctionName", PREFIJO)
            + _nombres(registros, "describe_log_groups", "logGroups", "logGroupName", "/aws/lambda/" + PREFIJO))


def destruir() -> list[str]:
    sesion = _sesion()
    destruir_pila(sesion.client("cloudformation"))
    lineas = [f"removed: {nombre}" for nombre in identidad.borrar_locales(ruta_identidad(), ruta_usuarios(),
                                                                          ruta_tokens())]
    quedan = restos(sesion.client("cognito-idp"), sesion.client("lambda"), sesion.client("logs"))
    if quedan:
        raise identidad.ErrorIdentidad("still in the account: " + ", ".join(quedan))
    return lineas + ["nada"]


# ---- command line ---------------------------------------------------------------------------------------------------

ORDENES = {"plantilla": plantilla, "desplegar": desplegar, "usuarios": usuarios, "tokens": tokens,
           "destruir": destruir}


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in ORDENES:
        print("usage: nube.py " + " | ".join(ORDENES), file=sys.stderr)
        return 2
    try:
        lineas = ORDENES[argv[0]]()
    except identidad.ErrorIdentidad as error:
        print(f"refused: {error}", file=sys.stderr)
        return 1
    except ClientError as error:
        print(f"refused: AWS answered {error.response['Error']['Code']}", file=sys.stderr)
        return 1
    for linea in lineas:
        print(linea)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
