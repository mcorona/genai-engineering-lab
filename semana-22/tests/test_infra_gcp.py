"""Week 22, activity 4: the Google Cloud inventory, read-only and offline ($0, gcloud replaced by a double).

Every resource type the Terraform module creates has a category. After a teardown only the allowed leftovers remain
(the KMS ring, its pending-deletion key, the shared `_Default` log bucket) and "quedan" is "nada". A category that
cannot be read is NO MEDIDO, never 0. No project id, project number or billing account reaches the report.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
if str(RAIZ / "semana-22") not in sys.path:
    sys.path.insert(0, str(RAIZ / "semana-22"))
from comun.cargar import cargar  # noqa: E402

INV = cargar("inventario_s22", RAIZ / "semana-22" / "infra" / "inventario.py")
PROYECTO = "lab-prueba-01"
CUENTA = "0A0A0A-1B1B1B-2C2C2C"
NUMERO = "123456789012"
TF = RAIZ / "semana-22" / "infra" / "terraform"
EMPTY = {"bindings": [], "auditConfigs": []}
# The one category gcloud has no command for: its API, with the credential through the standard input.
DLP = f"--silent --fail --header @- https://dlp.googleapis.com/v2/projects/{PROYECTO}/locations/us-central1"

VACIO = {
    "config get-value project": PROYECTO,
    "services list --enabled": [],
    "kms keyrings list": [],
    "kms keys list": [],
    "kms keys get-iam-policy": EMPTY,
    "kms keys versions list": [],
    "iam service-accounts list": [],
    "iam service-accounts get-iam-policy": EMPTY,
    "projects get-iam-policy": EMPTY,
    "compute networks list": [],
    "compute networks subnets list": [],
    "compute routes list": [],
    "compute firewall-rules list": [],
    "compute addresses list": [],
    "compute forwarding-rules list": [],
    "dns managed-zones list": [],
    "dns record-sets list": [],
    "sql instances list": [],
    "sql users list": [],
    "firestore databases list": [],
    "tasks queues list": [],
    "secrets list": [],
    "secrets get-iam-policy": EMPTY,
    "artifacts repositories list": [],
    "run services list": [],
    "run jobs list": [],
    "run services get-iam-policy": EMPTY,
    "api-gateway apis list": [],
    "api-gateway api-configs list": [],
    "api-gateway gateways list": [],
    "auth print-access-token": ["credencial-ficticia"],
    f"{DLP}/inspectTemplates": {},
    f"{DLP}/deidentifyTemplates": {},
    "model-armor templates list": [],
    "logging buckets list": json.dumps([]),
    "billing budgets list": json.dumps([]),
}
LUGAR = f"projects/{PROYECTO}/locations/us-central1"     # gcloud answers some lists with full resource names
ANILLO = "semana22-20261224003436"          # one ring per session: a deleted key's name can never be used again
# What a teardown leaves on purpose, with full resource names as gcloud answers them.
LIMPIO = {"kms keyrings list": [f"{LUGAR}/keyRings/{ANILLO}"],
          "kms keys list": [f"{LUGAR}/keyRings/{ANILLO}/cryptoKeys/semana22"],
          "iam service-accounts list": [f"semana22-operador@{PROYECTO}.iam.gserviceaccount.com"],
          "billing budgets list": json.dumps([{"displayName": "semana22"}, {"displayName": "otra"}]),
          "services list --enabled": ["run.googleapis.com", "otro.googleapis.com"],
          # Google's own agents keep their project role after a teardown: they are not the module's.
          "projects get-iam-policy": {"bindings": [
              {"role": "roles/cloudsql.serviceAgent",
               "members": [f"serviceAccount:service-{NUMERO}@gcp-sa-cloud-sql.iam.gserviceaccount.com"]},
              {"role": "roles/run.admin",
               "members": [f"serviceAccount:semana22-operador@{PROYECTO}.iam.gserviceaccount.com"]}]},
          "logging buckets list": json.dumps([{"name": f"projects/{PROYECTO}/locations/global/buckets/{b}"}
                                              for b in ("_Default", "_Required")])}


def _cli(cambios: dict | None = None):
    respuestas = {**VACIO, **(cambios or {})}
    pedidas: list[list[str]] = []

    def consultar(orden, entrada=""):
        pedidas.append(orden)
        assert (orden[0] == "curl") == ("Bearer credencial-ficticia" in entrada)
        texto = " ".join(orden[1:])
        clave = next((k for k in sorted(respuestas, key=len, reverse=True) if texto.startswith(k)), None)
        if clave is None:
            raise AssertionError(f"unexpected command: {orden}")
        valor = respuestas[clave]
        if valor is None:
            return None
        if isinstance(valor, dict):
            return [json.dumps(valor)]
        if isinstance(valor, str):
            return [valor]
        return list(valor)

    return consultar, pedidas


def _informe(cambios=None, **kw):
    consultar, pedidas = _cli(cambios)
    return INV.inventario(consultar, PROYECTO, cuenta=CUENTA, **kw), pedidas


# ---------- clean teardown and planted resources ----------

def test_tras_el_desmontaje_solo_quedan_los_permitidos_y_el_informe_no_lleva_identificadores():
    informe, _ = _informe(LIMPIO)
    assert informe["quedan"] == "nada"
    assert informe["inesperados"] == {} and informe["no_medido"] == []
    assert informe["esperados"] == {
        "anillos_kms": [ANILLO], "llaves_kms": [f"{ANILLO}:semana22"], "servicios_habilitados": ["run.googleapis.com"],
        "bucket_logs": ["_Default"], "presupuestos": ["semana22"], "cuentas_de_servicio": ["semana22-operador"],
        "enlaces_iam": ["roles/run.admin:semana22-operador"]}
    texto = json.dumps(informe)
    assert PROYECTO not in texto and CUENTA not in texto and NUMERO not in texto


PLANTADO = {
    **LIMPIO,
    "kms keys versions list": [f"{LUGAR}/keyRings/{ANILLO}/cryptoKeys/semana22/cryptoKeyVersions/1"],
    "kms keys get-iam-policy": {"bindings": [
        {"role": "roles/cloudkms.cryptoKeyEncrypterDecrypter",
         "members": [f"serviceAccount:service-{NUMERO}@gcp-sa-firestore.iam.gserviceaccount.com"]}]},
    "iam service-accounts list": [f"semana22-api@{PROYECTO}.iam.gserviceaccount.com",
                                  f"service-{NUMERO}@gcp-sa-apigateway.iam.gserviceaccount.com"],
    "iam service-accounts get-iam-policy": {"bindings": [
        {"role": "roles/iam.serviceAccountUser",
         "members": [f"serviceAccount:semana22-api@{PROYECTO}.iam.gserviceaccount.com",
                     f"serviceAccount:service-{NUMERO}@gcp-sa-apigateway.iam.gserviceaccount.com"]}]},
    "projects get-iam-policy": {"bindings": [
        {"role": "roles/aiplatform.user", "members": [f"serviceAccount:semana22-worker@{PROYECTO}.iam.gserviceaccount.com",
                                                       "domain:ejemplo.test"]}],
        "auditConfigs": [{"service": "aiplatform.googleapis.com",
                          "auditLogConfigs": [{"logType": "DATA_ACCESS"}]}]},
    "compute networks list": ["semana22-red"], "compute networks subnets list": ["semana22-red"],
    "compute routes list": ["semana22-private-googleapis"], "compute firewall-rules list": ["semana22-deny-egress"],
    "compute addresses list": ["semana22-psc"], "compute forwarding-rules list": ["semana22-psc"],
    "dns managed-zones list": ["semana22-internal"],
    "dns record-sets list": ["a1b2.c3d4.us-central1.sql.goog."],
    "sql instances list": ["semana22-bd"],
    "sql users list": ["postgres", f"semana22-herramientas@{PROYECTO}.iam"],
    "firestore databases list": [f"projects/{PROYECTO}/databases/(default)"],
    "tasks queues list": [f"{LUGAR}/queues/consultas-20261224003436", f"{LUGAR}/queues/de-otro"],
    "secrets list": ["semana22-bd-admin"],
    "secrets get-iam-policy": {"bindings": [{"role": "roles/secretmanager.secretAccessor",
                                             "members": [f"serviceAccount:semana22-cargador@{PROYECTO}.iam.gserviceaccount.com"]}]},
    "artifacts repositories list": ["semana22"], "run services list": ["semana22-api", "semana22-worker"],
    "run jobs list": ["semana22-cargador"],
    "run services get-iam-policy": {"bindings": [{"role": "roles/run.invoker",
                                                  "members": [f"serviceAccount:semana22-tareas@{PROYECTO}.iam.gserviceaccount.com"]}]},
    "api-gateway apis list": ["semana22"], "api-gateway api-configs list": ["semana22"],
    "api-gateway gateways list": ["semana22"],
    f"{DLP}/inspectTemplates": {"inspectTemplates": [{"name": f"{LUGAR}/inspectTemplates/semana22"}]},
    f"{DLP}/deidentifyTemplates": {"deidentifyTemplates": [{"name": f"{LUGAR}/deidentifyTemplates/semana22"}]},
    "model-armor templates list": [f"projects/{PROYECTO}/locations/us-central1/templates/semana22"],
    "billing budgets list": json.dumps([{"displayName": "semana22"}, {"displayName": "otra"}]),
}


def test_cada_categoria_encuentra_lo_sembrado_y_con_desplegado_todo_es_esperado():
    informe, _ = _informe(PLANTADO)
    assert informe["quedan"] == "revisar"
    esperadas = set(INV.CATEGORIAS) - {"anillos_kms", "llaves_kms", "bucket_logs", "servicios_habilitados", "presupuestos"}
    assert set(informe["inesperados"]) == esperadas
    assert informe["inesperados"]["cuentas_de_servicio"] == ["semana22-api"]
    assert informe["inesperados"]["enlaces_iam"] == ["roles/aiplatform.user:semana22-worker"]
    assert informe["inesperados"]["usuarios_sql"] == ["semana22-bd:postgres",
                                                     "semana22-bd:semana22-herramientas@<project>.iam"]
    assert informe["inesperados"]["registros_dns"] == ["semana22-internal:a1b2.c3d4.us-central1.sql.goog."]
    assert informe["inesperados"]["enlaces_iam_llave"] == [
        f"{ANILLO}:semana22:roles/cloudkms.cryptoKeyEncrypterDecrypter:service-<project>"]
    assert informe["inesperados"]["enlaces_iam_run"] == ["semana22-api:roles/run.invoker:semana22-tareas",
                                                        "semana22-worker:roles/run.invoker:semana22-tareas"]
    assert informe["inesperados"]["bases_firestore"] == ["(default)"]
    assert informe["inesperados"]["colas_tareas"] == ["consultas-20261224003436"]
    assert informe["inesperados"]["versiones_kms_activas"] == [f"{ANILLO}:semana22:1"]      # a live version still bills
    assert informe["inesperados"]["auditoria_iam"] == ["aiplatform.googleapis.com:DATA_ACCESS"]
    assert any("service-<project>" in x for x in informe["inesperados"]["enlaces_iam_cuenta"])
    texto = json.dumps(informe)
    assert PROYECTO not in texto and NUMERO not in texto and CUENTA not in texto
    desplegado, _ = _informe(PLANTADO, con_desplegado=True)
    assert desplegado["inesperados"] == {} and desplegado["quedan"] == "nada"


@pytest.mark.parametrize("clave, categorias", [
    ("services list --enabled", {"servicios_habilitados"}),
    ("tasks queues list", {"colas_tareas"}),
    ("logging buckets list", {"bucket_logs"}),
    ("auth print-access-token", {"plantillas_dlp_inspeccion", "plantillas_dlp_anonimizacion"}),
    (f"{DLP}/inspectTemplates", {"plantillas_dlp_inspeccion"}),
    ("kms keyrings list", {"anillos_kms", "llaves_kms", "enlaces_iam_llave", "versiones_kms_activas"}),
    ("kms keys versions list", {"versiones_kms_activas"}),
    ("kms keys get-iam-policy", {"enlaces_iam_llave"}),
    ("dns managed-zones list", {"zonas_dns", "registros_dns"}),
    ("sql instances list", {"instancias_sql", "usuarios_sql"}),
    ("sql users list", {"usuarios_sql"}),
    ("iam service-accounts list", {"cuentas_de_servicio", "enlaces_iam_cuenta"}),
    ("iam service-accounts get-iam-policy", {"enlaces_iam_cuenta"}),
    ("api-gateway apis list", {"apis_gateway", "configs_gateway"}),
    ("billing budgets list", {"presupuestos"}),
    ("projects get-iam-policy", {"enlaces_iam", "auditoria_iam"}),
])
def test_lo_que_no_se_pudo_leer_es_no_medido_y_no_cero(clave, categorias):
    """Planted, so every parent exists: only what depends on the refused command is unread, and it is never a count."""
    informe, _ = _informe({**PLANTADO, clave: None}, con_desplegado=True)
    assert set(informe["no_medido"]) == categorias and informe["quedan"] == "revisar"
    assert not categorias & set(informe["por_categoria"])


def test_consultar_no_pregunta_no_habilita_apis_y_no_distingue_un_fallo_de_un_vacio(tmp_path, monkeypatch):
    def guion(cuerpo):
        ruta = tmp_path / "gcloud"
        ruta.write_text(f"#!/bin/sh\n{cuerpo}\n", encoding="utf-8")
        ruta.chmod(0o755)
        return [str(ruta)]
    assert INV.consultar(guion("echo '  a  '; echo; echo b; echo persona >&2")) == ["a", "b"]
    assert INV.consultar(guion("cat"), entrada="por la entrada") == ["por la entrada"]
    assert INV.consultar(guion('read x && echo entrada; '
                               'echo "$CLOUDSDK_CORE_DISABLE_PROMPTS $CLOUDSDK_CORE_SHOULD_PROMPT_TO_ENABLE_API"')) == ["1 false"]
    assert INV.consultar(guion("echo; echo")) is None       # resources whose name the format did not find: not zero
    assert INV.consultar(guion("exit 0")) == [] and INV.consultar(guion("echo parcial; exit 3")) is None
    assert INV.consultar([str(tmp_path / "no-existe")]) is None
    monkeypatch.setattr(INV, "ESPERA_S", 0.2)
    assert INV.consultar(guion("exec sleep 5")) is None


@pytest.mark.parametrize("proyecto", [None, [], ["--format=json"], ["a; rm -rf ~"]])
def test_sin_un_proyecto_valido_no_se_consulta_nada_mas(monkeypatch, capsys, proyecto):
    consultar, pedidas = _cli({"config get-value project": proyecto})
    monkeypatch.setattr(INV, "consultar", consultar)
    assert INV.main([]) == 1 and len(pedidas) == 1
    assert "no active Google Cloud project" in capsys.readouterr().err


def test_el_inventario_solo_lee():
    consultar, pedidas = _cli(PLANTADO)
    INV.inventario(consultar, PROYECTO, cuenta=CUENTA)
    assert pedidas and all({"list", "get-iam-policy", "print-access-token", "curl"} & set(o) for o in pedidas)
    assert not [o for o in pedidas if {"--request", "-X", "--data"} & set(o) or "credencial" in " ".join(o)]


def test_las_apis_del_inventario_son_las_del_modulo():
    bloque = (TF / "locals.tf").read_text(encoding="utf-8").split("apis = [", 1)[1].split("]", 1)[0]
    assert sorted(re.findall(r'"([^"]+)"', bloque)) == sorted(INV.APIS)


def test_el_modulo_habilita_lo_que_piden_api_gateway_y_cloud_trace():
    """API Gateway needs these three services to create a config; Google asks for Cloud Trace to store OTLP traces."""
    assert {"apigateway.googleapis.com", "servicemanagement.googleapis.com", "servicecontrol.googleapis.com",
            "telemetry.googleapis.com", "cloudtrace.googleapis.com"} <= set(INV.APIS)


def test_sin_cuenta_de_facturacion_el_presupuesto_es_no_medido():
    consultar, _ = _cli(LIMPIO)
    informe = INV.inventario(consultar, PROYECTO, cuenta=None)
    assert informe["no_medido"] == ["presupuestos"]
    assert informe["quedan"] == "revisar"


def test_los_permitidos_cambian_con_desplegado():
    medido = {"llaves_kms": [f"{ANILLO}:semana22", "semana22:semana22"], "versiones_kms_activas": [f"{ANILLO}:semana22:1"],
              "enlaces_iam": ["roles/run.admin:semana22-operador", "roles/run.admin:semana22-operador-falso"]}
    esperados, inesperados = INV._juzgar(medido, INV.permitidos(False))
    assert esperados == {"llaves_kms": [f"{ANILLO}:semana22"], "enlaces_iam": ["roles/run.admin:semana22-operador"]}
    assert set(inesperados) == set(medido) and inesperados["llaves_kms"] == ["semana22:semana22"]
    assert INV._juzgar(medido, INV.permitidos(True)) == (medido, {})
    assert set(INV.permitidos(True)) == set(INV.CATEGORIAS)


# ---------- coverage of the Terraform module and CLI ----------

def test_el_inventario_cubre_cada_tipo_de_recurso_que_el_modulo_crea():
    tipos = set()
    for ruta in TF.glob("*.tf"):
        tipos |= set(re.findall(r'^resource\s+"(google_[^"]+)"', ruta.read_text(encoding="utf-8"), re.M))
    assert tipos and tipos == set(INV.TIPOS_CUBIERTOS)
    # Outside the module: the API Gateway (desplegar.sh), the budget (activity 5) and the state of the key's versions.
    assert set(INV.CATEGORIAS) - set(INV.TIPOS_CUBIERTOS.values()) == {
        "apis_gateway", "configs_gateway", "gateways", "presupuestos", "versiones_kms_activas"}
    assert set(INV.TIPOS_CUBIERTOS.values()) <= set(INV.CATEGORIAS)


def test_main_json_sin_identificadores_y_su_codigo(monkeypatch, capsys):
    monkeypatch.setattr(INV, "consultar", _cli(LIMPIO)[0])
    assert INV.main(["--cuenta-facturacion", CUENTA]) == 0
    salida = json.loads(capsys.readouterr().out)
    assert salida["quedan"] == "nada" and PROYECTO not in json.dumps(salida) and CUENTA not in json.dumps(salida)
    monkeypatch.setattr(INV, "consultar", _cli(PLANTADO)[0])
    assert INV.main(["--cuenta-facturacion", CUENTA]) == 1      # destruir.sh stops on this code
    assert INV.main(["--cuenta-facturacion", CUENTA, "--con-desplegado"]) == 0


def test_sanear_reemplaza_proyecto_y_numero():
    assert INV.sanear(f"projects/{PROYECTO}/locations/x", PROYECTO) == "projects/<project>/locations/x"
    assert INV.sanear(f"service-{NUMERO}@gcp-sa-apigateway.iam.gserviceaccount.com", PROYECTO) == \
        "service-<project>@gcp-sa-apigateway.iam.gserviceaccount.com"
    assert INV._filtrar([f"{LUGAR}/templates/semana22", f"{LUGAR}/templates/otra"]) == ["semana22"]
    assert INV._filtrar(None) is None


def test_el_operador_no_sale_del_modulo_y_nada_se_imprime_antes_del_filtro():
    guion = (SCRIPTS / "desplegar.sh").read_text(encoding="utf-8")
    assert '" output -state="$ESTADO" -raw url_servicio_api' in guion      # Terraform takes no option after the name
    comun = (SCRIPTS / "comun.sh").read_text(encoding="utf-8")
    _orden([comun], "exec > >(ocultar) 2>&1")
    assert comun.index("exec > >(ocultar)") < comun.index("export CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT") \
        < comun.index("umask 077") < comun.index("print-access-token")
    # The operator runs the module, so the module cannot be what creates it.
    assert '"semana22-operador"' not in (TF / "locals.tf").read_text(encoding="utf-8")


# ---------- deploy and teardown scripts: simulation never calls a cloud tool ----------

SCRIPTS = RAIZ / "semana-22" / "infra"
HERRAMIENTAS = ("gcloud", "terraform", "docker", "curl")       # everything that could reach the network


def _script(nombre, *args, tmp_path, extra=None):
    bin_falso = tmp_path / "bin"
    bin_falso.mkdir(exist_ok=True)
    for herramienta in HERRAMIENTAS:
        ruta = bin_falso / herramienta
        if not ruta.exists():
            ruta.write_text("#!/bin/sh\necho called >&2\nexit 99\n", encoding="utf-8")
            ruta.chmod(0o755)
    entorno = {**os.environ, "PATH": f"{bin_falso}:{os.environ['PATH']}", **(extra or {})}
    return subprocess.run(["bash", str(SCRIPTS / nombre), *args], capture_output=True, text=True, env=entorno,
                          timeout=60)


def test_los_scripts_son_ejecutables():
    for nombre in ("operador.sh", "desplegar.sh", "destruir.sh"):
        assert os.access(SCRIPTS / nombre, os.X_OK), nombre


@pytest.mark.parametrize("nombre", ["operador.sh", "desplegar.sh", "destruir.sh", "comun.sh"])
def test_la_sintaxis_del_guion_completo_es_valida(nombre):
    """The simulation exits before the part that acts, and bash reads a script as it goes: only `bash -n` reads it all."""
    r = subprocess.run(["bash", "-n", str(SCRIPTS / nombre)], capture_output=True, text=True, timeout=60)
    assert (r.returncode, r.stderr) == (0, "")


def test_desplegar_simula_sin_nube_ni_herramientas(tmp_path):
    r = _script("desplegar.sh", tmp_path=tmp_path)
    assert r.returncode == 0 and r.stderr == ""
    assert "Simulation. No Google Cloud calls were made" in r.stdout
    assert "google_cloud_run_v2_service" in r.stdout and "google_sql_database_instance" in r.stdout
    assert "called" not in r.stderr


def test_destruir_simula_sin_nube_ni_herramientas(tmp_path):
    r = _script("destruir.sh", tmp_path=tmp_path)
    assert r.returncode == 0 and "Simulation. No Google Cloud calls were made" in r.stdout
    assert "terraform destroy" in r.stdout and "called" not in r.stderr


@pytest.mark.parametrize("nombre", ["desplegar.sh", "destruir.sh"])
def test_si_sin_terraform_se_niega_antes_de_tocar_nada(tmp_path, nombre):
    r = _script(nombre, "--si", tmp_path=tmp_path, extra={"S22_TF_BIN": str(tmp_path / "no-existe")})
    assert r.returncode == 2 and "terraform is not installed" in r.stderr and "called" not in r.stderr


def test_un_argumento_desconocido_falla(tmp_path):
    assert _script("desplegar.sh", "--raro", tmp_path=tmp_path).returncode == 2
    assert _script("destruir.sh", "--raro", tmp_path=tmp_path).returncode == 2


DIGEST = "a" * 64
FALSO = """#!/bin/sh
# A double of every tool: it records who it acts as and its arguments, answers what the scripts read, and writes the
# project to stderr, as gcloud does when it impersonates. What arrives through a pipe is kept apart, in $REGISTRO.stdin.
echo "$(basename "$0") [${CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT:-self}] $*" >> "$REGISTRO"
if [ -n "$FALLA" ]; then case "$*" in *"$FALLA"*) echo "ERROR on PROYECTO" >&2; exit 1 ;; esac; fi
case "$*" in
  *"versions add"*|*"data-binary @-"*) cat >> "$REGISTRO.stdin"; echo >> "$REGISTRO.stdin" ;;
esac
case "$*" in
  *"data-binary @-"*) echo '{"name": "operacion-1"}'; exit 0 ;;
  "context inspect"*) echo unix:///ficticio.sock; exit 0 ;;
  "image inspect"*) for a; do i="$a"; done; echo "otro.test/x@sha256:0"; echo "${i%:*}@sha256:DIGEST"; exit 0 ;;
  "--config "*" push "*) cp "$2/config.json" "$REGISTRO.docker"; exit 0 ;;
  *" get-iam-policy "*"value(bindings.role)"*)
    preguntas="$(grep -c 'value(bindings.role)' "$REGISTRO")"
    if [ "$EDITORA" = tarde ] && [ "$preguntas" -lt 4 ]; then exit 0; fi
    if [ -n "$EDITORA" ] && ! grep -q remove-iam-policy-binding "$REGISTRO"; then echo roles/editor; fi
    if [ "$EDITORA" = siempre ]; then echo roles/editor; fi; exit 0 ;;
  "config get-value project") echo PROYECTO; exit 0 ;;
  "config get-value account") echo CORREO; exit 0 ;;
  "projects describe"*) echo NUMERO; exit 0 ;;
  "auth print-access-token"*) echo credencial-ficticia; exit 0 ;;
  output*) printf '%s' "$URL_API"; exit 0 ;;
  *describe*) exit "$EXISTE" ;;
  *"api-configs list"*) echo projects/PROYECTO/configs/semana22-1; exit 0 ;;
  *get-iam-policy*) echo '{}'; exit 0 ;;
  *"budgets list"*|*"buckets list"*) echo '[]'; exit 0 ;;
  *dlp.googleapis.com*) echo '{}'; exit 0 ;;
  *"name~^serverless-ipv4"*) printf '%s' "$RETENIDA"; exit 0 ;;
esac
echo "WARNING: acting on PROYECTO (NUMERO)" >&2
""".replace("PROYECTO", PROYECTO).replace("NUMERO", NUMERO).replace("DIGEST", DIGEST).replace(
    "CORREO", "@".join(("persona+lab", "ejemplo.test")))


EMISOR = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_Ficticio1"
IDENTIDAD = f"EMISOR_JWT={EMISOR}\nCLIENTE_JWT=clienteficticio123\n"
SERVICIOS = ("api", "cargador", "herramientas", "worker")


def _actuar(nombre, *args, tmp_path, existe, identidad: str | None = IDENTIDAD, **extra):
    """The part of a script that acts, whole, with doubles: (process, the commands it ran, in order)."""
    carpeta, registro = tmp_path / "bin", tmp_path / "registro"
    carpeta.mkdir(exist_ok=True)
    if identidad is not None:
        (tmp_path / "identidad.env").write_text(identidad, encoding="utf-8")
    for herramienta in HERRAMIENTAS:
        (carpeta / herramienta).write_text(FALSO, encoding="utf-8")
        (carpeta / herramienta).chmod(0o755)
    r = _script(nombre, *args, tmp_path=tmp_path, extra={
        "REGISTRO": str(registro), "EXISTE": "0" if existe else "1", "FALLA": "", "EDITORA": "", "URL_API": "", "RETENIDA": "",
        "S22_ESTADO": str(tmp_path / "estado" / "terraform.tfstate"), "S22_CUENTA_FACTURACION": CUENTA, "S22_ESPERA_S": "0",
        "S22_IDENTIDAD": str(tmp_path / "identidad.env"), **extra})
    return r, registro.read_text(encoding="utf-8").splitlines()


def _orden(comandos, *piezas):
    posiciones = [next((i for i, c in enumerate(comandos) if p in c), -1) for p in piezas]
    assert -1 not in posiciones and posiciones == sorted(posiciones), dict(zip(piezas, posiciones))


def _sin_identificadores_y_como_operador(r, comandos):
    assert PROYECTO not in r.stdout + r.stderr and NUMERO not in r.stdout + r.stderr and CUENTA not in r.stdout
    assert "credencial" not in r.stdout + r.stderr and "acting on <project> (<project>)" in r.stdout
    propios = [c for c in comandos if c.startswith("gcloud [self]")]
    assert [c.split("] ", 1)[1].split(" ")[0] for c in propios] == ["config", "projects"]     # what names the operator


def test_desplegar_plan_no_aplica_nada(tmp_path):
    r, comandos = _actuar("desplegar.sh", "--plan", tmp_path=tmp_path, existe=False)
    assert r.returncode == 0 and "Plan only: nothing was applied" in r.stdout, r.stdout
    assert [c.split("] ")[1].split()[0] for c in comandos] == ["config", "projects", "auth", "init", "plan"]
    _sin_identificadores_y_como_operador(r, comandos)


def test_desplegar_si_llega_hasta_el_final_en_orden(tmp_path):
    r, comandos = _actuar("desplegar.sh", "--si", tmp_path=tmp_path, existe=False)
    assert r.returncode == 0 and " Done. " in r.stdout, r.stdout
    pasos = [c.split("] ", 1)[1] for c in comandos]
    aplicados = [i for i, c in enumerate(pasos) if c.startswith("apply ")]
    assert len(aplicados) == 2 and [c.split()[0] for c in pasos].count("plan") == 2
    # What the first apply creates and the second one needs: the secret's version and the images.
    entre = "\n".join(pasos[aplicados[0]:aplicados[1]])
    assert "versions add semana22-bd-admin" in entre and "sql operations wait operacion-1" in entre and " push " in entre
    assert pasos[-1].startswith("run jobs execute semana22-cargador") and "--wait" in pasos[-1]
    assert not [c for c in pasos if "api-gateway" in c]          # nothing to put a gateway in front of yet
    _sin_identificadores_y_como_operador(r, comandos)
    estado = tmp_path / "estado"
    assert oct((estado / "terraform.tfstate").stat().st_mode)[-3:] == "600"
    assert not list(estado.glob("*.plan"))
    imagenes = json.loads((estado / "imagenes.tfvars.json").read_text(encoding="utf-8"))
    assert imagenes == {"imagenes": {s: f"us-central1-docker.pkg.dev/{PROYECTO}/semana22/{s}@sha256:{DIGEST}" for s in SERVICIOS},
                        "emisor_jwt": EMISOR, "cliente_jwt": "clienteficticio123"}     # the teardown reads them from here
    assert EMISOR not in r.stdout + r.stderr


@pytest.mark.parametrize("identidad", [
    None, "", IDENTIDAD.splitlines()[0], IDENTIDAD.replace("https://", "http://"), IDENTIDAD.replace("amazonaws.com", "otro.test"),
    IDENTIDAD.replace("Ficticio1", "Ficticio1/"), IDENTIDAD.replace("clienteficticio123", 'x", "imagenes": "'),
    IDENTIDAD.replace("clienteficticio123", "$(touch ejecutado)"), IDENTIDAD + IDENTIDAD.replace("Ficticio1", "Otro2")])
def test_sin_quien_emite_los_tokens_no_se_despliega_nada(tmp_path, identidad):
    """Without the issuer the api cannot start, and the database would already be billing when Terraform says so."""
    r, comandos = _actuar("desplegar.sh", "--si", tmp_path=tmp_path, existe=False, identidad=identidad)
    assert r.returncode == 2 and "identidad.env" in r.stdout + r.stderr
    assert not [c for c in comandos if c.startswith(("terraform", "docker", "curl"))]
    assert not (RAIZ / "semana-22" / "infra" / "terraform" / "ejecutado").exists() and "Ficticio1" not in r.stdout + r.stderr


def test_la_clave_y_la_credencial_viajan_solo_por_tuberias(tmp_path):
    """An argument list is readable by every process of the Mac while the command runs."""
    r, comandos = _actuar("desplegar.sh", "--si", tmp_path=tmp_path, existe=False)
    guardada, puesta = (tmp_path / "registro.stdin").read_text(encoding="utf-8").splitlines()
    assert len(guardada) >= 43 and json.loads(puesta) == {"name": "postgres", "password": guardada}
    todo = "\n".join([*comandos, r.stdout, r.stderr])
    assert guardada not in todo and "credencial-ficticia" not in todo
    [curl] = [c for c in comandos if c.startswith("curl ")]
    assert "--fail" in curl and "users?name=postgres" in curl
    docker = json.loads((tmp_path / "registro.docker").read_text(encoding="utf-8"))
    assert list(docker) == ["auths"] and list(docker["auths"]) == ["us-central1-docker.pkg.dev"]      # no keychain, no login
    assert not [c for c in comandos if c.startswith("docker ") and " login" in c]
    carpeta = next(c for c in comandos if " push " in c).split("--config ", 1)[1].split()[0]
    assert not Path(carpeta).exists()              # the token's folder is gone when the script ends


def test_con_el_servicio_api_desplegado_se_pone_el_gateway(tmp_path):
    r, comandos = _actuar("desplegar.sh", "--si", tmp_path=tmp_path, existe=False, URL_API="https://api.ejemplo.test")
    assert r.returncode == 0, r.stdout
    _orden(comandos, " output ", "apis create", "api-configs create", "gateways create", "jobs execute semana22-cargador")


@pytest.mark.parametrize("falla, nunca", [
    ("apply ", "versions add"), ("versions add", "operations wait"), ("data-binary", " push "), ("operations wait", " push "),
    (" push ", "jobs execute"), ("jobs execute", "nada-mas")])
def test_un_paso_que_falla_detiene_el_despliegue(tmp_path, falla, nunca):
    r, comandos = _actuar("desplegar.sh", "--si", tmp_path=tmp_path, existe=False, FALLA=falla)
    assert r.returncode != 0 and " Done. " not in r.stdout and not [c for c in comandos if nunca in c]
    assert PROYECTO not in r.stdout + r.stderr


def test_repetir_el_despliegue_conserva_las_imagenes_en_el_primer_plan(tmp_path):
    """Without the digests of the session, the first plan of a second run would delete the services."""
    estado = tmp_path / "estado"
    estado.mkdir()
    (estado / "imagenes.tfvars.json").write_text('{"imagenes": {"cargador": "previa"}}', encoding="utf-8")
    _actuar("desplegar.sh", "--plan", tmp_path=tmp_path, existe=True)
    assert "previa" in (estado / "imagenes.tfvars.json").read_text(encoding="utf-8")


def test_destruir_si_borra_el_gateway_antes_y_termina_con_el_inventario(tmp_path):
    r, comandos = _actuar("destruir.sh", "--si", tmp_path=tmp_path, existe=True)
    _orden(comandos, "gateways delete", "api-configs delete semana22-1", "apis delete", " destroy ", "services list")
    _sin_identificadores_y_como_operador(r, [c for c in comandos if "get-value project" not in c or "[self]" in c])
    assert r.returncode == 0 and "== Clean inventory" in r.stdout, r.stdout
    assert not (tmp_path / "estado" / "imagenes.tfvars.json").exists()     # the next session starts without images


@pytest.mark.parametrize("retenida", ["", "serverless-ipv4-cloudrun-1"])
def test_un_desmontaje_incompleto_muestra_el_inventario_y_lo_dice(tmp_path, retenida):
    """Cloud Run keeps the subnet's addresses 1 to 2 hours: the first pass is expected to leave the network. The script
    says so only when an address is there: any other failure must not look normal."""
    r, comandos = _actuar("destruir.sh", "--si", tmp_path=tmp_path, existe=False, FALLA="destroy ", RETENIDA=retenida)
    assert ("Cloud Run still holds" in r.stdout) == bool(retenida)
    assert r.returncode == 3 and "run it again in 2 hours" in r.stdout and "Clean inventory" not in r.stdout
    _orden(comandos, "destroy ", "services list")
    assert (tmp_path / "estado" / "imagenes.tfvars.json").exists()


# ---------- the operator account ----------

def _roles_del_guion(lista: str) -> list[str]:
    texto = (SCRIPTS / "operador.sh").read_text(encoding="utf-8")
    return texto.split(f"\n{lista}=(\n", 1)[1].split("\n)", 1)[0].split()


def test_el_operador_no_es_dueno_y_solo_concede_los_roles_del_modulo():
    roles, concedibles = _roles_del_guion("ROLES"), _roles_del_guion("CONCEDIBLES")
    del_modulo = (TF / "locals.tf").read_text(encoding="utf-8").split("iam_proyecto = {", 1)[1].split("\n  }", 1)[0]
    assert set(concedibles) == set(re.findall(r'"(roles/[^"]+)"', del_modulo)) and len(concedibles) <= 10   # IAM's limit
    amplios = {"roles/owner", "roles/editor", "roles/resourcemanager.projectIamAdmin", "roles/iam.securityAdmin",
               "roles/iam.serviceAccountKeyAdmin", "roles/iam.serviceAccountTokenCreator"}
    assert not amplios & set(roles) and not [r for r in roles if "billing" in r]
    assert "keys create" not in (SCRIPTS / "operador.sh").read_text(encoding="utf-8")


def _operador(*args, tmp_path, existe=False):
    r, comandos = _actuar("operador.sh", *args, tmp_path=tmp_path, existe=existe)
    assert PROYECTO not in r.stdout + r.stderr and NUMERO not in r.stdout + r.stderr and "persona+lab" not in r.stdout
    assert "credencial" not in r.stdout + r.stderr
    return r, comandos


def test_operador_simula_por_omision_en_cada_modo(tmp_path):
    for args in ([], ["--agentes"], ["--borrar"]):
        r = _script("operador.sh", *args, tmp_path=tmp_path)
        assert r.returncode == 0 and "Simulation. No Google Cloud calls were made" in r.stdout and r.stderr == ""


def test_operador_si_crea_la_cuenta_con_sus_roles_y_la_condicion(tmp_path):
    r, comandos = _operador("--si", tmp_path=tmp_path)
    assert r.returncode == 0 and "is ready" in r.stdout, r.stdout
    _orden(comandos, "service-accounts create semana22-operador", "add-iam-policy-binding", "--condition-from-file=",
           "--role=roles/iam.serviceAccountTokenCreator", "print-access-token --impersonate-service-account=")
    dados = [re.search(r"--role=(\S+)", c)[1] for c in comandos if "projects add-iam-policy-binding" in c]
    assert dados == [*_roles_del_guion("ROLES"), "roles/resourcemanager.projectIamAdmin"]
    sin_condicion = [c for c in comandos if "projectIamAdmin" in c and "--condition-from-file=" not in c]
    assert sin_condicion == []


def test_operador_si_se_puede_repetir(tmp_path):
    r, comandos = _operador("--si", tmp_path=tmp_path, existe=True)
    assert r.returncode == 0 and not [c for c in comandos if "service-accounts create" in c]


def test_operador_agentes_solo_habilita_y_crea_los_agentes_de_la_llave(tmp_path):
    r, comandos = _operador("--agentes", "--si", tmp_path=tmp_path, existe=True)
    assert r.returncode == 0 and not [c for c in comandos if "add-iam" in c or "remove-iam" in c or " create " in c.replace(
        "identity create", "")]
    agentes = {c.split("--service=")[1].split(".")[0] for c in comandos if "identity create" in c}
    assert agentes == {"sqladmin", "firestore", "secretmanager"}


@pytest.mark.parametrize("editora, codigo", [("al-principio", 0), ("tarde", 0), ("siempre", 1)])
def test_operador_agentes_quita_editor_a_la_cuenta_de_computo_o_falla(tmp_path, editora, codigo):
    """In a project without an organization that account is born with Editor, and the operator could act as it. The role
    arrives a while after the account (seen live 2026-12-23): one look too early would call it clean."""
    r, comandos = _actuar("operador.sh", "--agentes", "--si", tmp_path=tmp_path, existe=True, EDITORA=editora)
    _orden(comandos, "services enable compute", "service-accounts describe", "remove-iam-policy-binding")
    [quitado] = [c for c in comandos if "remove-iam-policy-binding" in c]
    assert f"serviceAccount:{NUMERO}-compute@" in quitado and "--role=roles/editor" in quitado
    assert r.returncode == codigo and ("has no Editor role" in r.stdout) == (codigo == 0)


def test_operador_agentes_no_declara_limpia_una_cuenta_que_no_vio(tmp_path):
    r, comandos = _actuar("operador.sh", "--agentes", "--si", tmp_path=tmp_path, existe=True)
    assert r.returncode == 0 and "has no Editor role" not in r.stdout and "was not seen" in r.stdout


@pytest.mark.parametrize("args", [("--agentes", "--si"), ("--borrar", "--si")])
def test_operador_sin_poder_leer_la_politica_falla_y_no_borra_la_cuenta(tmp_path, args):
    """A read that fails looks like an answer without the role: it must stop the script, not clear the account."""
    r, comandos = _actuar("operador.sh", *args, tmp_path=tmp_path, existe=True, FALLA=" get-iam-policy ")
    assert r.returncode == 1 and "could not read the project's policy" in r.stdout
    assert "has no Editor role" not in r.stdout and not [c for c in comandos if "service-accounts delete" in c]


@pytest.mark.parametrize("nombre, args", [("desplegar.sh", ["--plan"]), ("destruir.sh", ["--si"]), ("operador.sh", ["--si"])])
def test_un_proyecto_que_no_se_puede_leer_no_imprime_su_nombre(tmp_path, nombre, args):
    r, _ = _actuar(nombre, *args, tmp_path=tmp_path, existe=True, FALLA="projects describe")
    assert r.returncode == 2 and "could not read the project" in r.stderr and PROYECTO not in r.stdout + r.stderr


def test_operador_borrar_quita_todos_los_roles_antes_que_la_cuenta(tmp_path):
    r, comandos = _operador("--borrar", "--si", tmp_path=tmp_path, existe=True)
    assert r.returncode == 0 and "are gone" in r.stdout, r.stdout
    quitados = [c for c in comandos if "remove-iam-policy-binding" in c]
    assert len(quitados) == len(_roles_del_guion("ROLES")) + 1
    _orden(comandos, "remove-iam-policy-binding", "projects get-iam-policy", "service-accounts delete")


def test_el_gateway_se_crea_y_se_borra_con_gcloud_porque_el_proveedor_no_lo_trae():
    crear = (SCRIPTS / "desplegar.sh").read_text(encoding="utf-8")
    borrar = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    for pieza in ("api-gateway apis create semana22", "api-gateway api-configs create", "api-gateway gateways create",
                  "api-gateway gateways update", "--backend-auth-service-account=\"semana22-gateway@"):
        assert pieza in crear, pieza
    for pieza in ("api-gateway gateways delete semana22", "api-gateway api-configs delete", "api-gateway apis delete semana22"):
        assert pieza in borrar, pieza
    assert (TF / "openapi.yaml.tftpl").exists()
