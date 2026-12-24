"""Week 22, activity 6: the AWS identity of the second cloud (ADR 0024, section 6), offline.

The template (infra/cognito/plantilla.json) is the file that gets deployed, so the template tests read it directly.
The scripts and nube.py run against a double of boto3 that records each call and answers from a scenario: nothing
reaches AWS. Values that look like identifiers are built from parts, so this file holds none of them.
"""
from __future__ import annotations

import importlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

# absolute(), not resolve(): the mutation run links this file into a worker folder and mutates a copy of the module next
# to it; following the link would load the unmutated original.
RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.cargar import cargar  # noqa: E402  (the same loader the other week 22 tests use)

COGNITO = RAIZ / "semana-22" / "infra" / "cognito"
PLANTILLA = COGNITO / "plantilla.json"
TOKENS_S19 = RAIZ / "semana-19" / "computo" / "tokens.py"

POOL = "us-east-1" + "_" + "Ab3cD9xYz"
POOL_OTRO = "us-east-1" + "_" + "Zz9yY8xWv"
EMISOR = "https://cognito-idp.us-east-1.amazonaws.com/" + POOL
EMISOR_OTRO = "https://cognito-idp.us-east-1.amazonaws.com/" + POOL_OTRO
CLIENTE = "".join(("3q9k2m7", "x1d5v8b0n4j6r2"))
CUENTA = "".join(("1234", "5678", "9012"))
CLAVE_ANALISTA = "clave" + "-ficticia-" + "Aa1!"
CLAVE_COMPRADOR = "otra" + "-clave-" + "Bb2@"
TOKEN_ANALISTA = "tok" + "en-analista." + "ficticio_1"
TOKEN_COMPRADOR = "tok" + "en-comprador." + "ficticio_2"

# The double of boto3: a module written to a temporary folder, so the scripts run with it through PYTHONPATH.
FAKE_BOTO3 = r'''
"""Test double of the boto3 calls of the identity scripts. Each call is recorded in FAKE_REGISTRO (JSON lines, the
passwords left out) and answered from the scenario in FAKE_ESCENARIO. Nothing leaves the machine."""
from __future__ import annotations

import json
import os
from types import SimpleNamespace

from botocore.exceptions import ClientError, WaiterError

ESCENARIO = json.loads(os.environ.get("FAKE_ESCENARIO") or "{}")
REGISTRO = os.environ.get("FAKE_REGISTRO")
OCULTOS = ("Password", "TemporaryPassword", "AuthParameters")
PILA_EXISTE = [bool(ESCENARIO.get("pila_existe"))]


def _error(codigo, operacion, mensaje=""):
    return ClientError({"Error": {"Code": codigo, "Message": mensaje}}, operacion)


def _registrar(operacion, argumentos):
    if not REGISTRO:
        return
    visibles = {clave: valor for clave, valor in argumentos.items() if clave not in OCULTOS}
    with open(REGISTRO, "a", encoding="utf-8") as archivo:
        archivo.write(json.dumps({"op": operacion, "args": visibles}, sort_keys=True) + "\n")


def _fallar(operacion):
    if operacion in ESCENARIO.get("fallos", {}):
        codigo, mensaje = ESCENARIO["fallos"][operacion]
        raise _error(codigo, operacion, mensaje)


class _Espera:
    def __init__(self, nombre):
        self.nombre = nombre

    def wait(self, **argumentos):
        _registrar("waiter." + self.nombre, argumentos)
        if self.nombre in ESCENARIO.get("esperas_fallidas", []):
            raise WaiterError(name=self.nombre, reason="FAILED", last_response={})


class _Paginador:
    def __init__(self, operacion):
        self.operacion = operacion

    def paginate(self, **argumentos):
        _registrar("paginate." + self.operacion, argumentos)
        _fallar(self.operacion)
        return [ESCENARIO.get("listados", {}).get(self.operacion, {})]


class Cliente:
    def __init__(self, servicio):
        self.servicio = servicio
        self.exceptions = SimpleNamespace(
            UserNotFoundException=type("UserNotFoundException", (ClientError,), {}))

    def get_paginator(self, operacion):
        return _Paginador(self.servicio + "." + operacion)

    def get_waiter(self, nombre):
        return _Espera(self.servicio + "." + nombre)

    def __getattr__(self, operacion):
        clave = self.servicio + "." + operacion

        def llamar(**argumentos):
            _registrar(clave, argumentos)
            _fallar(clave)
            return self._responder(clave, argumentos)

        return llamar

    def _responder(self, clave, argumentos):
        if clave == "cloudformation.create_stack":
            PILA_EXISTE[0] = True
        if clave == "cloudformation.describe_stacks":
            if not PILA_EXISTE[0]:
                raise _error("ValidationError", "DescribeStacks", "Stack does not exist")
            return {"Stacks": [{"Outputs": ESCENARIO.get("salidas", [])}]}
        if clave == "cognito-idp.admin_get_user":
            if argumentos["Username"] not in ESCENARIO.get("existentes", []):
                raise self.exceptions.UserNotFoundException({"Error": {"Code": "UserNotFoundException"}}, "AdminGetUser")
            return {}
        if clave == "cognito-idp.admin_initiate_auth":
            return ESCENARIO.get("autenticacion", {}).get(argumentos["AuthParameters"]["USERNAME"], {})
        return ESCENARIO.get("respuestas", {}).get(clave, {})


class Session:
    def __init__(self, profile_name=None, region_name=None):
        _registrar("Session", {"profile_name": profile_name, "region_name": region_name})

    def client(self, servicio):
        return Cliente(servicio)
'''


# Registered under their own names, so nube.py's `import identidad_aws` gets this same module. Not "identidad": the API
# tests import semana-22/api/identidad.py under that name.
identidad = cargar("identidad_aws", COGNITO / "identidad_aws.py", registrar=True)
nube = cargar("nube", COGNITO / "nube.py", registrar=True)


def _modo(ruta: Path) -> int:
    return stat.S_IMODE(ruta.stat().st_mode)


def _registro(ruta: Path) -> list[dict]:
    if not ruta.exists():
        return []
    return [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines()]


def _salidas(emisor: str = EMISOR) -> list[dict]:
    return [{"OutputKey": "EmisorJwt", "OutputValue": emisor}, {"OutputKey": "ClienteJwt", "OutputValue": CLIENTE}]


@pytest.fixture
def dobles(tmp_path: Path) -> Path:
    carpeta = tmp_path / "dobles"
    carpeta.mkdir()
    (carpeta / "boto3.py").write_text(FAKE_BOTO3, encoding="utf-8")
    return carpeta


@pytest.fixture
def config(tmp_path: Path, monkeypatch) -> Path:
    carpeta = tmp_path / "config" / "semana22"
    carpeta.mkdir(parents=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    return carpeta


def _fake(monkeypatch, tmp_path: Path, dobles: Path, escenario: dict | None = None):
    registro = tmp_path / "registro.jsonl"
    monkeypatch.setenv("FAKE_REGISTRO", str(registro))
    monkeypatch.setenv("FAKE_ESCENARIO", json.dumps(escenario or {}))
    spec = importlib.util.spec_from_file_location("boto3", dobles / "boto3.py")
    fake = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fake)
    return fake, registro


def _correr(dobles: Path, guion: str, *argumentos: str, escenario: dict | None = None, perfil: bool = True,
            **variables: str):
    casa = dobles.parent / "casa"
    casa.mkdir(exist_ok=True)
    registro = dobles.parent / "registro.jsonl"
    entorno = {
        "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(casa),
        "XDG_CONFIG_HOME": str(casa / ".config"),
        "PYTHONPATH": str(dobles),
        "FAKE_REGISTRO": str(registro),
        "FAKE_ESCENARIO": json.dumps(escenario or {}),
        **variables,
    }
    if perfil:
        entorno["S19_PERFIL"] = "perfil-de-prueba"
    proceso = subprocess.run(["bash", str(COGNITO / guion), *argumentos], capture_output=True, text=True,
                             env=entorno, timeout=120)
    return proceso, proceso.stdout + proceso.stderr, _registro(registro)


def _preparar_identidad(config: Path, emisor: str = EMISOR) -> Path:
    ruta = config / "identidad.env"
    identidad.escribir_identidad(ruta, identidad.validar({"EMISOR_JWT": emisor, "CLIENTE_JWT": CLIENTE}),
                                 config / "usuarios-prueba.env", config / "tokens")
    return ruta


def _preparar_usuarios(config: Path) -> Path:
    ruta = config / "usuarios-prueba.env"
    identidad.escribir_privado(ruta, f"ANALISTA_PRUEBA_PASSWORD={CLAVE_ANALISTA}\n"
                                     f"COMPRADOR_PRUEBA_PASSWORD={CLAVE_COMPRADOR}\n")
    return ruta


def _autenticacion_ok() -> dict:
    return {"analista-prueba": {"AuthenticationResult": {"AccessToken": TOKEN_ANALISTA}},
            "comprador-prueba": {"AuthenticationResult": {"AccessToken": TOKEN_COMPRADOR}}}


# ---- The template: the file that gets deployed ----------------------------------------------------------------------

@pytest.fixture(scope="module")
def plantilla() -> dict:
    return json.loads(PLANTILLA.read_text(encoding="utf-8"))


def _de_tipo(plantilla: dict, tipo: str) -> dict:
    return {nombre: r for nombre, r in plantilla["Resources"].items() if r["Type"] == tipo}


def _unico(plantilla: dict, tipo: str) -> dict:
    recursos = _de_tipo(plantilla, tipo)
    assert len(recursos) == 1, f"expected one {tipo}, found {len(recursos)}"
    return next(iter(recursos.values()))


def test_la_plantilla_es_json_con_recursos_y_salidas(plantilla):
    assert plantilla["Resources"]
    assert set(plantilla["Outputs"]) == {"EmisorJwt", "ClienteJwt"}


def test_el_pool_es_essentials_sin_registro_publico_y_con_la_politica_de_contrasenas_de_la_semana_19(plantilla):
    pool = _unico(plantilla, "AWS::Cognito::UserPool")["Properties"]
    assert pool["UserPoolTier"] == "ESSENTIALS"
    assert pool["AdminCreateUserConfig"]["AllowAdminCreateUserOnly"] is True
    assert pool["Policies"]["PasswordPolicy"] == {"MinimumLength": 12, "RequireLowercase": True,
                                                  "RequireUppercase": True, "RequireNumbers": True,
                                                  "RequireSymbols": True}


def test_el_disparador_es_la_version_2_y_el_codigo_es_tokens_py_sin_cambios(plantilla):
    disparador = _unico(plantilla, "AWS::Cognito::UserPool")["Properties"]["LambdaConfig"]["PreTokenGenerationConfig"]
    assert disparador["LambdaVersion"] == "V2_0"
    assert disparador["LambdaArn"] == {"Fn::GetAtt": ["FuncionTokens", "Arn"]}
    funcion = plantilla["Resources"]["FuncionTokens"]["Properties"]
    assert funcion["Code"]["ZipFile"] == TOKENS_S19.read_text(encoding="utf-8")
    assert funcion["Handler"] == "index.handler"
    assert funcion["Runtime"] == "python3.13"


def test_el_codigo_en_linea_cabe_en_el_limite_de_cloudformation(plantilla):
    # CloudFormation refuses an inline ZipFile longer than 4096 characters.
    assert len(plantilla["Resources"]["FuncionTokens"]["Properties"]["Code"]["ZipFile"]) <= 4096


def test_solo_cognito_de_este_pool_puede_invocar_el_disparador(plantilla):
    permiso = _unico(plantilla, "AWS::Lambda::Permission")["Properties"]
    assert permiso["Principal"] == "cognito-idp.amazonaws.com"
    assert permiso["SourceArn"] == {"Fn::GetAtt": ["Usuarios", "Arn"]}
    assert permiso["Action"] == "lambda:InvokeFunction"
    assert permiso["FunctionName"] == {"Ref": "FuncionTokens"}


def test_hay_dos_grupos_y_son_los_que_el_disparador_conoce(plantilla):
    nombres = sorted(g["Properties"]["GroupName"] for g in _de_tipo(plantilla, "AWS::Cognito::UserPoolGroup").values())
    assert nombres == ["analistas", "compradores"]


def _tokens_s19():
    return cargar("tokens_semana19", TOKENS_S19)


def test_los_scopes_de_los_servidores_son_los_que_usan_analistas_y_compradores(plantilla):
    grupos = _tokens_s19().GRUPOS_A_SCOPES
    esperados = set(grupos["analistas"]) | set(grupos["compradores"])
    definidos = {
        f"{servidor['Properties']['Identifier']}/{alcance['ScopeName']}"
        for servidor in _de_tipo(plantilla, "AWS::Cognito::UserPoolResourceServer").values()
        for alcance in servidor["Properties"]["Scopes"]
    }
    assert definidos == esperados
    assert "legacybridge/aprobaciones" not in definidos


def test_el_cliente_no_tiene_secreto_ni_flujos_de_navegador_y_solo_el_flujo_de_administrador(plantilla):
    cliente = _unico(plantilla, "AWS::Cognito::UserPoolClient")["Properties"]
    assert cliente["GenerateSecret"] is False
    assert cliente["ExplicitAuthFlows"] == ["ALLOW_ADMIN_USER_PASSWORD_AUTH"]
    assert cliente.get("AllowedOAuthFlowsUserPoolClient", False) is False
    for clave in ("CallbackURLs", "AllowedOAuthFlows", "AllowedOAuthScopes", "LogoutURLs"):
        assert clave not in cliente
    assert cliente["SupportedIdentityProviders"] == ["COGNITO"]


def test_el_token_de_acceso_vale_60_minutos(plantilla):
    cliente = _unico(plantilla, "AWS::Cognito::UserPoolClient")["Properties"]
    assert cliente["AccessTokenValidity"] == 60
    assert cliente["TokenValidityUnits"]["AccessToken"] == "minutes"


def test_el_rol_de_la_funcion_solo_escribe_en_su_grupo_de_registro(plantilla):
    rol = _unico(plantilla, "AWS::IAM::Role")["Properties"]
    assert "ManagedPolicyArns" not in rol
    assert rol["AssumeRolePolicyDocument"]["Statement"][0]["Principal"] == {"Service": "lambda.amazonaws.com"}
    assert rol["AssumeRolePolicyDocument"]["Statement"][0]["Action"] == "sts:AssumeRole"
    politicas = rol["Policies"]
    assert len(politicas) == 1
    sentencias = politicas[0]["PolicyDocument"]["Statement"]
    assert len(sentencias) == 1
    sentencia = sentencias[0]
    assert sentencia["Effect"] == "Allow"
    assert sorted(sentencia["Action"]) == ["logs:CreateLogStream", "logs:PutLogEvents"]
    recurso = sentencia["Resource"]["Fn::Sub"]
    assert recurso.endswith(":log-group:/aws/lambda/semana22-identidad-tokens:*")
    # The only wildcard is the log-stream suffix of its own log group, which AWS requires for these actions.
    assert "*" not in recurso[:-1]


def test_el_grupo_de_registro_dura_7_dias_y_es_el_de_la_funcion(plantilla):
    grupo = _unico(plantilla, "AWS::Logs::LogGroup")["Properties"]
    funcion = plantilla["Resources"]["FuncionTokens"]
    assert grupo["RetentionInDays"] == 7
    assert grupo["LogGroupName"] == "/aws/lambda/" + funcion["Properties"]["FunctionName"]
    assert "RegistroTokens" in funcion["DependsOn"]


def test_ningun_recurso_se_conserva_al_borrar_la_pila(plantilla):
    politicas = {r[clave] for r in plantilla["Resources"].values()
                 for clave in ("DeletionPolicy", "UpdateReplacePolicy") if clave in r}
    assert politicas <= {"Delete"}


def test_los_nombres_llevan_el_prefijo_que_el_listado_de_destruir_busca(plantilla):
    assert _unico(plantilla, "AWS::Cognito::UserPool")["Properties"]["UserPoolName"].startswith("semana22")
    assert plantilla["Resources"]["FuncionTokens"]["Properties"]["FunctionName"].startswith("semana22")
    assert _unico(plantilla, "AWS::Logs::LogGroup")["Properties"]["LogGroupName"].startswith("/aws/lambda/semana22")


def test_la_salida_del_emisor_no_lleva_barra_final_y_el_cliente_es_su_id(plantilla):
    salidas = plantilla["Outputs"]
    assert salidas["EmisorJwt"]["Value"] == {"Fn::Sub": "https://cognito-idp.${AWS::Region}.amazonaws.com/${Usuarios}"}
    assert salidas["ClienteJwt"]["Value"] == {"Ref": "ClienteApp"}


def test_la_plantilla_no_lleva_cuenta_pool_ni_claves_de_acceso():
    texto = PLANTILLA.read_text(encoding="utf-8")
    assert not re.search(r"\b\d{12}\b", texto)
    assert not re.search(r"us-east-1_[A-Za-z0-9]", texto)
    assert "AKIA" not in texto
    assert not re.search(r"[\w.]+@[\w.]+", texto)


# ---- identidad.py: the identity file and the files it guards --------------------------------------------------------

def test_el_archivo_de_identidad_tiene_dos_lineas_exactas_y_modo_0600(tmp_path):
    ruta = tmp_path / "identidad.env"
    identidad.escribir_identidad(ruta, identidad.datos_de_salidas(_salidas()),
                                 tmp_path / "usuarios.env", tmp_path / "tokens")
    assert ruta.read_text(encoding="utf-8").splitlines() == [f"EMISOR_JWT={EMISOR}", f"CLIENTE_JWT={CLIENTE}"]
    assert _modo(ruta) == 0o600


@pytest.mark.parametrize("emisor", [
    EMISOR + "/",
    EMISOR.replace("us-east-1", "eu-west-1"),
    EMISOR.replace("https", "http"),
    EMISOR.replace("cognito-idp", "cognito-otro"),
])
def test_un_emisor_que_no_es_el_pool_de_esta_region_se_rechaza_sin_escribir(tmp_path, emisor):
    ruta = tmp_path / "identidad.env"
    with pytest.raises(identidad.ErrorIdentidad):
        identidad.datos_de_salidas(_salidas(emisor))
    assert not ruta.exists()


@pytest.mark.parametrize("cliente", ["", "corto", "MAYUSCULAS" * 3, "con espacio" + "a" * 20, "a" * 60])
def test_un_id_de_cliente_con_otra_forma_se_rechaza(cliente):
    with pytest.raises(identidad.ErrorIdentidad):
        identidad.validar({"EMISOR_JWT": EMISOR, "CLIENTE_JWT": cliente})


def test_una_salida_que_falta_se_rechaza():
    with pytest.raises(identidad.ErrorIdentidad):
        identidad.datos_de_salidas([{"OutputKey": "EmisorJwt", "OutputValue": EMISOR}])


def test_no_se_lee_un_archivo_de_identidad_con_otro_modo(tmp_path):
    ruta = tmp_path / "identidad.env"
    ruta.write_text(f"EMISOR_JWT={EMISOR}\nCLIENTE_JWT={CLIENTE}\n", encoding="utf-8")
    ruta.chmod(0o644)
    with pytest.raises(identidad.ErrorIdentidad, match="0600"):
        identidad.leer_identidad(ruta)


def test_un_archivo_de_identidad_con_una_clave_de_mas_se_rechaza(tmp_path):
    ruta = tmp_path / "identidad.env"
    identidad.escribir_privado(ruta, f"EMISOR_JWT={EMISOR}\nCLIENTE_JWT={CLIENTE}\nEXTRA=1\n")
    with pytest.raises(identidad.ErrorIdentidad):
        identidad.leer_identidad(ruta)


def test_un_pool_nuevo_borra_las_contrasenas_y_los_tokens_del_anterior(tmp_path):
    ruta, usuarios, tokens = tmp_path / "identidad.env", tmp_path / "usuarios.env", tmp_path / "tokens"
    identidad.escribir_identidad(ruta, identidad.validar({"EMISOR_JWT": EMISOR, "CLIENTE_JWT": CLIENTE}),
                                 usuarios, tokens)
    identidad.escribir_privado(usuarios, "ANALISTA_PRUEBA_PASSWORD=vieja\n")
    identidad.escribir_privado(tokens, "analista:vieja\n")
    identidad.escribir_identidad(ruta, identidad.validar({"EMISOR_JWT": EMISOR_OTRO, "CLIENTE_JWT": CLIENTE}),
                                 usuarios, tokens)
    assert not usuarios.exists()
    assert not tokens.exists()


def test_el_mismo_pool_conserva_las_contrasenas_y_los_tokens(tmp_path):
    ruta, usuarios, tokens = tmp_path / "identidad.env", tmp_path / "usuarios.env", tmp_path / "tokens"
    datos = identidad.validar({"EMISOR_JWT": EMISOR, "CLIENTE_JWT": CLIENTE})
    identidad.escribir_identidad(ruta, datos, usuarios, tokens)
    identidad.escribir_privado(usuarios, "ANALISTA_PRUEBA_PASSWORD=vigente\n")
    identidad.escribir_identidad(ruta, datos, usuarios, tokens)
    assert usuarios.read_text(encoding="utf-8") == "ANALISTA_PRUEBA_PASSWORD=vigente\n"


def test_un_enlace_simbolico_en_la_ruta_no_se_sigue(tmp_path):
    victima = tmp_path / "victima.txt"
    victima.write_text("intacto", encoding="utf-8")
    destino = tmp_path / "tokens"
    destino.symlink_to(victima)
    identidad.escribir_privado(destino, "analista:x\n")
    assert victima.read_text(encoding="utf-8") == "intacto"
    assert not destino.is_symlink()
    assert _modo(destino) == 0o600


# ---- nube.py: the AWS calls, through the double ---------------------------------------------------------------------

def test_desplegar_pila_crea_con_capacidad_iam_la_etiqueta_y_la_plantilla_tal_cual(monkeypatch, tmp_path, dobles):
    fake, registro = _fake(monkeypatch, tmp_path, dobles)
    assert nube.desplegar_pila(fake.Cliente("cloudformation"), PLANTILLA.read_text(encoding="utf-8")) == "creada"
    creada = next(r for r in _registro(registro) if r["op"] == "cloudformation.create_stack")["args"]
    assert creada["Capabilities"] == ["CAPABILITY_IAM"]
    assert creada["Tags"] == [{"Key": "proyecto", "Value": "semana22"}]
    assert creada["TemplateBody"] == PLANTILLA.read_text(encoding="utf-8")


def test_desplegar_pila_actualiza_si_la_pila_existe(monkeypatch, tmp_path, dobles):
    fake, registro = _fake(monkeypatch, tmp_path, dobles, {"pila_existe": True})
    assert nube.desplegar_pila(fake.Cliente("cloudformation"), "{}") == "actualizada"
    assert any(r["op"] == "cloudformation.update_stack" for r in _registro(registro))


def test_una_actualizacion_sin_cambios_no_es_un_error(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {
        "pila_existe": True,
        "fallos": {"cloudformation.update_stack": ["ValidationError", "No updates are to be performed."]}})
    assert nube.desplegar_pila(fake.Cliente("cloudformation"), "{}") == "sin cambios"


def test_un_error_de_aws_al_crear_se_propaga(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {"fallos": {"cloudformation.create_stack": ["AccessDenied", "no"]}})
    with pytest.raises(Exception, match="AccessDenied"):
        nube.desplegar_pila(fake.Cliente("cloudformation"), "{}")


def test_usuarios_prueba_crea_solo_los_dos_usuarios_y_guarda_sus_contrasenas_en_0600(monkeypatch, tmp_path, dobles):
    fake, registro = _fake(monkeypatch, tmp_path, dobles)
    ruta = tmp_path / "usuarios-prueba.env"
    lineas = nube.usuarios_prueba(fake.Cliente("cognito-idp"), POOL, ruta)
    creados = {r["args"]["Username"] for r in _registro(registro) if r["op"] == "cognito-idp.admin_create_user"}
    assert creados == {"analista-prueba", "comprador-prueba"}
    assert [linea.split("=")[0] for linea in ruta.read_text(encoding="utf-8").splitlines()] == [
        "ANALISTA_PRUEBA_PASSWORD", "COMPRADOR_PRUEBA_PASSWORD"]
    assert _modo(ruta) == 0o600
    assert not any(CLAVE_ANALISTA in linea or CLAVE_COMPRADOR in linea for linea in lineas)


def test_un_segundo_despliegue_del_mismo_pool_no_reescribe_las_contrasenas(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {
        "existentes": ["analista-prueba", "comprador-prueba"],
        "respuestas": {"cognito-idp.admin_list_groups_for_user": {"Groups": [{"GroupName": "analistas"}]}}})
    ruta = tmp_path / "usuarios-prueba.env"
    identidad.escribir_privado(ruta, f"ANALISTA_PRUEBA_PASSWORD={CLAVE_ANALISTA}\n")
    antes = ruta.read_text(encoding="utf-8")
    nube.usuarios_prueba(fake.Cliente("cognito-idp"), POOL, ruta)
    assert ruta.read_text(encoding="utf-8") == antes


def test_emitir_tokens_escribe_analista_y_comprador_en_0600_con_el_formato_que_lee_ronda2(
        monkeypatch, tmp_path, dobles):
    fake, registro = _fake(monkeypatch, tmp_path, dobles, {"autenticacion": _autenticacion_ok()})
    usuarios = tmp_path / "usuarios-prueba.env"
    identidad.escribir_privado(usuarios, f"ANALISTA_PRUEBA_PASSWORD={CLAVE_ANALISTA}\n"
                                         f"COMPRADOR_PRUEBA_PASSWORD={CLAVE_COMPRADOR}\n")
    tokens = tmp_path / "tokens"
    nube.emitir_tokens(fake.Cliente("cognito-idp"), POOL, CLIENTE, usuarios, tokens)
    assert tokens.read_text(encoding="utf-8").splitlines() == [f"analista:{TOKEN_ANALISTA}",
                                                               f"comprador:{TOKEN_COMPRADOR}"]
    assert _modo(tokens) == 0o600
    flujos = {r["args"]["AuthFlow"] for r in _registro(registro) if r["op"] == "cognito-idp.admin_initiate_auth"}
    assert flujos == {"ADMIN_USER_PASSWORD_AUTH"}
    usuario, token = r"[a-z][a-z0-9_]*", r"[A-Za-z0-9._~+/=-]{1,4096}"
    for linea in tokens.read_text(encoding="utf-8").splitlines():
        assert re.fullmatch(rf"{usuario}:{token}", linea)


def test_un_desafio_en_lugar_de_tokens_no_escribe_el_archivo(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {
        "autenticacion": {"analista-prueba": {"ChallengeName": "NEW_PASSWORD_REQUIRED"}}})
    usuarios = tmp_path / "usuarios-prueba.env"
    identidad.escribir_privado(usuarios, f"ANALISTA_PRUEBA_PASSWORD={CLAVE_ANALISTA}\n"
                                         f"COMPRADOR_PRUEBA_PASSWORD={CLAVE_COMPRADOR}\n")
    tokens = tmp_path / "tokens"
    with pytest.raises(identidad.ErrorIdentidad, match="challenge"):
        nube.emitir_tokens(fake.Cliente("cognito-idp"), POOL, CLIENTE, usuarios, tokens)
    assert not tokens.exists()


def test_un_inicio_de_sesion_rechazado_solo_muestra_el_codigo(monkeypatch, tmp_path, dobles):
    mensaje = "Incorrect username or password. " + CLAVE_ANALISTA
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {
        "fallos": {"cognito-idp.admin_initiate_auth": ["NotAuthorizedException", mensaje]}})
    usuarios = tmp_path / "usuarios-prueba.env"
    identidad.escribir_privado(usuarios, f"ANALISTA_PRUEBA_PASSWORD={CLAVE_ANALISTA}\n"
                                         f"COMPRADOR_PRUEBA_PASSWORD={CLAVE_COMPRADOR}\n")
    with pytest.raises(identidad.ErrorIdentidad) as error:
        nube.emitir_tokens(fake.Cliente("cognito-idp"), POOL, CLIENTE, usuarios, tmp_path / "tokens")
    assert "NotAuthorizedException" in str(error.value)
    assert CLAVE_ANALISTA not in str(error.value)


def test_un_archivo_de_contrasenas_con_otro_modo_se_niega_sin_llamar_a_aws(monkeypatch, tmp_path, dobles):
    fake, registro = _fake(monkeypatch, tmp_path, dobles, {"autenticacion": _autenticacion_ok()})
    usuarios = tmp_path / "usuarios-prueba.env"
    usuarios.write_text(f"ANALISTA_PRUEBA_PASSWORD={CLAVE_ANALISTA}\n", encoding="utf-8")
    usuarios.chmod(0o644)
    with pytest.raises(identidad.ErrorIdentidad, match="0600"):
        nube.emitir_tokens(fake.Cliente("cognito-idp"), POOL, CLIENTE, usuarios, tmp_path / "tokens")
    assert _registro(registro) == []


def test_restos_devuelve_solo_lo_de_semana22(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {"listados": {
        "cognito-idp.list_user_pools": {"UserPools": [{"Name": "semana22-usuarios", "Id": POOL},
                                                      {"Name": "semana19-usuarios", "Id": POOL_OTRO}]},
        "lambda.list_functions": {"Functions": [{"FunctionName": "semana22-identidad-tokens"}, {"FunctionName": "otra"}]},
        "logs.describe_log_groups": {"logGroups": [{"logGroupName": "/aws/lambda/semana22-identidad-tokens"}]}}})
    quedan = nube.restos(fake.Cliente("cognito-idp"), fake.Cliente("lambda"), fake.Cliente("logs"))
    assert quedan == ["semana22-usuarios", "semana22-identidad-tokens", "/aws/lambda/semana22-identidad-tokens"]
    assert POOL not in " ".join(quedan)


def test_restos_sin_nada_devuelve_lista_vacia(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles)
    assert nube.restos(fake.Cliente("cognito-idp"), fake.Cliente("lambda"), fake.Cliente("logs")) == []


def test_un_listado_que_falla_levanta_error_y_no_devuelve_vacio(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {"fallos": {"lambda.list_functions": ["AccessDenied", "no"]}})
    with pytest.raises(identidad.ErrorIdentidad, match="list_functions"):
        nube.restos(fake.Cliente("cognito-idp"), fake.Cliente("lambda"), fake.Cliente("logs"))


def test_destruir_pila_si_no_termina_levanta_error_sin_detalles_de_aws(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {
        "pila_existe": True, "esperas_fallidas": ["cloudformation.stack_delete_complete"]})
    with pytest.raises(identidad.ErrorIdentidad) as error:
        nube.destruir_pila(fake.Cliente("cloudformation"))
    assert POOL not in str(error.value)


# ---- the scripts, run with the double ---------------------------------------------------------------------------------

def test_desplegar_sin_argumentos_simula_y_no_llama_a_aws(tmp_path, dobles):
    proceso, salida, registro = _correr(dobles, "desplegar.sh")
    assert proceso.returncode == 0, salida
    assert registro == []
    assert "Simulation" in salida
    assert CUENTA not in salida


def test_desplegar_si_sin_perfil_se_niega_sin_llamar_a_aws(tmp_path, dobles):
    proceso, salida, registro = _correr(dobles, "desplegar.sh", "--si", perfil=False)
    assert proceso.returncode == 2
    assert "S19_PERFIL" in salida
    assert registro == []


def _python_falso(ruta: Path, cuerpo: str) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text("#!/bin/sh\n" + cuerpo + "\n", encoding="utf-8")
    ruta.chmod(0o755)
    return ruta


@pytest.mark.parametrize("guion", ["desplegar.sh", "emitir_tokens.sh", "destruir.sh"])
def test_sin_boto3_se_niega_antes_de_empezar_y_dice_que_falta(tmp_path, dobles, guion):
    """The system's python3 has no boto3: found out halfway, it would be a traceback after the first step."""
    falso = _python_falso(tmp_path / "sin-boto3", "exit 1")
    proceso, salida, registro = _correr(dobles, guion, "--si", S22_PYTHON=str(falso))
    assert proceso.returncode == 2 and registro == []
    assert "boto3" in salida and "S22_PYTHON" in salida and "Traceback" not in salida


def test_los_scripts_usan_el_python_del_entorno_del_repositorio(tmp_path, dobles):
    copia = tmp_path / "repo" / "semana-22" / "infra" / "cognito"
    shutil.copytree(COGNITO, copia)
    marca = tmp_path / "usado"
    _python_falso(tmp_path / "repo" / ".venv" / "bin" / "python3", f'touch "{marca}"\nexec "{sys.executable}" "$@"')
    proceso, salida, _ = _correr(dobles, str(copia / "desplegar.sh"))
    assert proceso.returncode == 0 and "AWS::Cognito::UserPool" in salida
    assert marca.exists()


def test_desplegar_con_un_argumento_desconocido_sale_con_2(tmp_path, dobles):
    proceso, _, registro = _correr(dobles, "desplegar.sh", "--borrar")
    assert proceso.returncode == 2
    assert registro == []


def test_desplegar_si_crea_la_pila_el_archivo_de_identidad_y_los_usuarios(tmp_path, dobles):
    proceso, salida, registro = _correr(dobles, "desplegar.sh", "--si", escenario={"salidas": _salidas()})
    assert proceso.returncode == 0, salida
    creada = next(r for r in registro if r["op"] == "cloudformation.create_stack")["args"]
    assert creada["Capabilities"] == ["CAPABILITY_IAM"]
    assert creada["Tags"] == [{"Key": "proyecto", "Value": "semana22"}]
    assert creada["TemplateBody"] == PLANTILLA.read_text(encoding="utf-8")
    config = dobles.parent / "casa" / ".config" / "semana22"
    identidad_env = config / "identidad.env"
    assert identidad_env.read_text(encoding="utf-8").splitlines() == [f"EMISOR_JWT={EMISOR}",
                                                                       f"CLIENTE_JWT={CLIENTE}"]
    assert _modo(identidad_env) == 0o600
    usuarios = config / "usuarios-prueba.env"
    assert _modo(usuarios) == 0o600
    assert [linea.split("=")[0] for linea in usuarios.read_text(encoding="utf-8").splitlines()] == [
        "ANALISTA_PRUEBA_PASSWORD", "COMPRADOR_PRUEBA_PASSWORD"]
    assert CUENTA not in salida and POOL not in salida
    assert CLAVE_ANALISTA not in salida


def test_desplegar_refusa_un_emisor_con_barra_final_y_no_escribe_la_identidad(tmp_path, dobles):
    proceso, salida, _ = _correr(dobles, "desplegar.sh", "--si", escenario={"salidas": _salidas(EMISOR + "/")})
    assert proceso.returncode != 0
    assert not (dobles.parent / "casa" / ".config" / "semana22" / "identidad.env").exists()
    assert POOL not in salida


def test_desplegar_no_muestra_cuenta_ni_pool_aunque_aws_los_nombre_en_un_error(tmp_path, dobles):
    mensaje = f"arn:aws:cloudformation:us-east-1:{CUENTA}:stack/semana22-identidad {POOL}"
    proceso, salida, _ = _correr(dobles, "desplegar.sh", "--si", escenario={
        "fallos": {"cloudformation.create_stack": ["ValidationError", mensaje]}})
    assert proceso.returncode != 0
    assert CUENTA not in salida and POOL not in salida


def test_emitir_tokens_simulacion_no_llama_a_aws(tmp_path, dobles):
    proceso, salida, registro = _correr(dobles, "emitir_tokens.sh")
    assert proceso.returncode == 0, salida
    assert registro == []
    assert "Simulation" in salida


def test_emitir_tokens_si_escribe_0600_y_no_imprime_tokens_ni_contrasenas(tmp_path, dobles):
    config = dobles.parent / "casa" / ".config" / "semana22"
    config.mkdir(parents=True)
    _preparar_identidad(config)
    _preparar_usuarios(config)
    proceso, salida, _ = _correr(dobles, "emitir_tokens.sh", "--si", escenario={"autenticacion": _autenticacion_ok()})
    assert proceso.returncode == 0, salida
    tokens = config / "tokens"
    assert tokens.read_text(encoding="utf-8").splitlines() == [f"analista:{TOKEN_ANALISTA}",
                                                               f"comprador:{TOKEN_COMPRADOR}"]
    assert _modo(tokens) == 0o600
    assert TOKEN_ANALISTA not in salida and CLAVE_ANALISTA not in salida and POOL not in salida


def test_emitir_tokens_con_identidad_0644_se_niega_sin_llamar_a_aws(tmp_path, dobles):
    config = dobles.parent / "casa" / ".config" / "semana22"
    config.mkdir(parents=True)
    _preparar_identidad(config).chmod(0o644)
    _preparar_usuarios(config)
    proceso, _, registro = _correr(dobles, "emitir_tokens.sh", "--si", escenario={"autenticacion": _autenticacion_ok()})
    assert proceso.returncode != 0
    assert registro == []
    assert not (config / "tokens").exists()


def test_destruir_simulacion_no_llama_a_aws(tmp_path, dobles):
    proceso, salida, registro = _correr(dobles, "destruir.sh")
    assert proceso.returncode == 0, salida
    assert registro == []
    assert "Simulation" in salida


def test_destruir_si_queda_limpio_borra_los_archivos_locales_y_dice_nada(tmp_path, dobles):
    config = dobles.parent / "casa" / ".config" / "semana22"
    config.mkdir(parents=True)
    _preparar_identidad(config)
    _preparar_usuarios(config)
    identidad.escribir_privado(config / "tokens", f"analista:{TOKEN_ANALISTA}\n")
    proceso, salida, registro = _correr(dobles, "destruir.sh", "--si", escenario={"pila_existe": True})
    assert proceso.returncode == 0, salida
    assert [r["op"] for r in registro if r["op"].startswith("cloudformation.delete_stack")] == [
        "cloudformation.delete_stack"]
    assert salida.strip().splitlines()[-1] == "nada"
    assert not (config / "identidad.env").exists()
    assert not (config / "usuarios-prueba.env").exists()
    assert not (config / "tokens").exists()


def test_destruir_con_un_listado_fallido_no_dice_nada(tmp_path, dobles):
    config = dobles.parent / "casa" / ".config" / "semana22"
    config.mkdir(parents=True)
    _preparar_identidad(config)
    proceso, salida, _ = _correr(dobles, "destruir.sh", "--si", escenario={
        "pila_existe": True, "fallos": {"lambda.list_functions": ["AccessDenied", "no"]}})
    assert proceso.returncode != 0
    assert "nada" not in salida.splitlines()
    assert CUENTA not in salida


def test_destruir_si_la_pila_no_se_borra_conserva_la_identidad(tmp_path, dobles):
    config = dobles.parent / "casa" / ".config" / "semana22"
    config.mkdir(parents=True)
    _preparar_identidad(config)
    proceso, salida, _ = _correr(dobles, "destruir.sh", "--si", escenario={
        "pila_existe": True, "esperas_fallidas": ["cloudformation.stack_delete_complete"]})
    assert proceso.returncode != 0
    assert (config / "identidad.env").exists()
    assert "nada" not in salida.splitlines()
    assert POOL not in salida


# ---- nube.py and identidad.py in the same process: the commands, the command line and the paths --------------------

def _boto3_doble(monkeypatch, tmp_path: Path, dobles: Path, escenario: dict | None = None) -> None:
    fake, _ = _fake(monkeypatch, tmp_path, dobles, escenario)
    monkeypatch.setitem(sys.modules, "boto3", fake)
    monkeypatch.setenv("S19_PERFIL", "perfil-de-prueba")


def test_main_sin_orden_valida_o_desconocida_sale_con_2(capsys):
    assert nube.main([]) == 2
    assert nube.main(["borrar"]) == 2
    assert "usage" in capsys.readouterr().err


def test_main_un_error_de_aws_muestra_solo_el_codigo_y_sale_con_1(monkeypatch, tmp_path, dobles, capsys):
    _boto3_doble(monkeypatch, tmp_path, dobles, {
        "fallos": {"cloudformation.create_stack": ["ValidationError", f"{CUENTA} {POOL}"]}})
    assert nube.main(["desplegar"]) == 1
    error = capsys.readouterr().err
    assert "ValidationError" in error
    assert CUENTA not in error and POOL not in error


def test_main_sin_identidad_sale_con_1_y_nombra_el_archivo(monkeypatch, tmp_path, dobles, capsys, config):
    _boto3_doble(monkeypatch, tmp_path, dobles)
    assert nube.main(["usuarios"]) == 1
    assert "identidad.env" in capsys.readouterr().err


def test_desplegar_y_usuarios_en_proceso_escriben_la_identidad_y_los_usuarios(monkeypatch, tmp_path, dobles,
                                                                               capsys, config):
    _boto3_doble(monkeypatch, tmp_path, dobles, {"salidas": _salidas()})
    assert nube.main(["desplegar"]) == 0
    assert _modo(nube.ruta_identidad()) == 0o600
    assert nube.main(["usuarios"]) == 0
    salida = capsys.readouterr().out
    assert CLAVE_ANALISTA not in salida and POOL not in salida and CUENTA not in salida
    assert _modo(nube.ruta_usuarios()) == 0o600


def test_tokens_y_destruir_en_proceso_emiten_y_luego_dicen_nada(monkeypatch, tmp_path, dobles, capsys, config):
    _preparar_identidad(config)
    _preparar_usuarios(config)
    _boto3_doble(monkeypatch, tmp_path, dobles, {"pila_existe": True, "autenticacion": _autenticacion_ok()})
    assert nube.main(["tokens"]) == 0
    assert _modo(nube.ruta_tokens()) == 0o600
    assert nube.main(["destruir"]) == 0
    salida = capsys.readouterr().out
    assert TOKEN_ANALISTA not in salida and CLAVE_ANALISTA not in salida
    assert salida.splitlines()[-1] == "nada"
    assert not nube.ruta_identidad().exists() and not nube.ruta_tokens().exists()


def test_plantilla_cuenta_los_recursos_por_tipo():
    lineas = [linea.strip() for linea in nube.plantilla()]
    assert "1  AWS::Cognito::UserPool" in lineas
    assert "2  AWS::Cognito::UserPoolResourceServer" in lineas


def test_la_carpeta_de_config_respeta_xdg_y_si_no_hay_usa_el_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert identidad.carpeta_de_config() == tmp_path / "xdg" / "semana22"
    monkeypatch.delenv("XDG_CONFIG_HOME")
    monkeypatch.setenv("HOME", str(tmp_path / "casa"))
    assert identidad.carpeta_de_config() == tmp_path / "casa" / ".config" / "semana22"


def test_la_ruta_de_identidad_se_cambia_con_s22_identidad(monkeypatch, tmp_path):
    monkeypatch.setenv("S22_IDENTIDAD", str(tmp_path / "otra.env"))
    assert nube.ruta_identidad() == tmp_path / "otra.env"


def test_borrar_locales_quita_lo_que_existe_y_nombra_lo_quitado(tmp_path):
    existe, falta = tmp_path / "existe.env", tmp_path / "falta.env"
    existe.write_text("x", encoding="utf-8")
    assert identidad.borrar_locales(existe, falta) == ["existe.env"]
    assert not existe.exists()


def test_un_error_de_aws_distinto_de_pila_inexistente_se_propaga_al_describir(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {"fallos": {"cloudformation.describe_stacks": ["AccessDenied", "x"]}})
    with pytest.raises(Exception, match="AccessDenied"):
        nube.desplegar_pila(fake.Cliente("cloudformation"), "{}")


def test_un_error_de_aws_al_actualizar_que_no_es_sin_cambios_se_propaga(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {
        "pila_existe": True, "fallos": {"cloudformation.update_stack": ["AccessDenied", "x"]}})
    with pytest.raises(Exception, match="AccessDenied"):
        nube.desplegar_pila(fake.Cliente("cloudformation"), "{}")


def test_una_pila_que_no_termina_de_crearse_levanta_error_sin_detalles(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {"esperas_fallidas": ["cloudformation.stack_create_complete"]})
    with pytest.raises(identidad.ErrorIdentidad, match="stack_create_complete"):
        nube.desplegar_pila(fake.Cliente("cloudformation"), "{}")


def test_falta_una_contrasena_en_el_archivo_y_no_se_escribe_ningun_token(monkeypatch, tmp_path, dobles):
    fake, registro = _fake(monkeypatch, tmp_path, dobles, {"autenticacion": _autenticacion_ok()})
    usuarios = tmp_path / "usuarios-prueba.env"
    identidad.escribir_privado(usuarios, f"ANALISTA_PRUEBA_PASSWORD={CLAVE_ANALISTA}\n")
    tokens = tmp_path / "tokens"
    with pytest.raises(identidad.ErrorIdentidad, match="COMPRADOR_PRUEBA_PASSWORD"):
        nube.emitir_tokens(fake.Cliente("cognito-idp"), POOL, CLIENTE, usuarios, tokens)
    assert not tokens.exists()


def test_un_token_con_formato_inesperado_no_se_escribe(monkeypatch, tmp_path, dobles):
    fake, _ = _fake(monkeypatch, tmp_path, dobles, {"autenticacion": {
        "analista-prueba": {"AuthenticationResult": {"AccessToken": "con espacio y comillas\""}}}})
    usuarios = tmp_path / "usuarios-prueba.env"
    identidad.escribir_privado(usuarios, f"ANALISTA_PRUEBA_PASSWORD={CLAVE_ANALISTA}\n"
                                         f"COMPRADOR_PRUEBA_PASSWORD={CLAVE_COMPRADOR}\n")
    tokens = tmp_path / "tokens"
    with pytest.raises(identidad.ErrorIdentidad, match="unexpected format"):
        nube.emitir_tokens(fake.Cliente("cognito-idp"), POOL, CLIENTE, usuarios, tokens)
    assert not tokens.exists()


def test_destruir_con_algo_que_queda_no_dice_nada_y_sale_con_1(monkeypatch, tmp_path, dobles, capsys, config):
    _boto3_doble(monkeypatch, tmp_path, dobles, {"listados": {
        "lambda.list_functions": {"Functions": [{"FunctionName": "semana22-identidad-tokens"}]}}})
    assert nube.main(["destruir"]) == 1
    error = capsys.readouterr()
    assert "semana22-identidad-tokens" in error.err
    assert "nada" not in error.out.splitlines()


def test_escribir_privado_crea_las_carpetas_que_faltan_con_modo_0700_y_el_archivo_con_0600(tmp_path):
    ruta = tmp_path / "sin" / "existir" / "secreto.env"
    identidad.escribir_privado(ruta, "uno\n")
    assert ruta.read_text(encoding="utf-8") == "uno\n"
    assert _modo(ruta) == 0o600
    assert _modo(ruta.parent) == 0o700
