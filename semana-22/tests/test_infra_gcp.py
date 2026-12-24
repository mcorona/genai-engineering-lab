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

VACIO = {
    "config get-value project": PROYECTO,
    "services list --enabled": [],
    "kms keyrings list": [],
    "kms keys list": [],
    "kms keys get-iam-policy": EMPTY,
    "iam service-accounts list": [],
    "iam service-accounts get-iam-policy": EMPTY,
    "projects get-iam-policy": EMPTY,
    "compute networks list": [],
    "compute subnetworks list": [],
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
    "dlp inspect-templates list": [],
    "dlp deidentify-templates list": [],
    "model-armor templates list": [],
    "logging buckets list": [],
    "billing budgets list": json.dumps([]),
}
LUGAR = f"projects/{PROYECTO}/locations/us-central1"     # gcloud answers some lists with full resource names
LIMPIO = {"kms keyrings list": [f"{LUGAR}/keyRings/semana22"],
          "kms keys list": [f"{LUGAR}/keyRings/semana22/cryptoKeys/semana22"],
          "services list --enabled": ["run.googleapis.com", "otro.googleapis.com"],
          # Google's own agents keep their project role after a teardown: they are not the module's.
          "projects get-iam-policy": {"bindings": [
              {"role": "roles/cloudsql.serviceAgent",
               "members": [f"serviceAccount:service-{NUMERO}@gcp-sa-cloud-sql.iam.gserviceaccount.com"]}]},
          "logging buckets list": [f"projects/{PROYECTO}/locations/global/buckets/_Default"]}


def _cli(cambios: dict | None = None):
    respuestas = {**VACIO, **(cambios or {})}
    pedidas: list[list[str]] = []

    def consultar(orden):
        pedidas.append(orden)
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
    assert informe["esperados"] == {"anillos_kms": ["semana22"], "llaves_kms": ["semana22"],
                                    "servicios_habilitados": ["run.googleapis.com"], "bucket_logs": ["_Default"]}
    texto = json.dumps(informe)
    assert PROYECTO not in texto and CUENTA not in texto and NUMERO not in texto


PLANTADO = {
    **LIMPIO,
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
    "compute networks list": ["semana22-red"], "compute subnetworks list": ["semana22-red"],
    "compute routes list": ["semana22-private-googleapis"], "compute firewall-rules list": ["semana22-deny-egress"],
    "compute addresses list": ["semana22-psc"], "compute forwarding-rules list": ["semana22-psc"],
    "dns managed-zones list": ["semana22-internal"],
    "dns record-sets list": ["a1b2.c3d4.us-central1.sql.goog."],
    "sql instances list": ["semana22-bd"],
    "sql users list": ["postgres", f"semana22-herramientas@{PROYECTO}.iam"],
    "firestore databases list": [f"projects/{PROYECTO}/databases/(default)"],
    "tasks queues list": [f"{LUGAR}/queues/consultas", f"{LUGAR}/queues/de-otro"],
    "secrets list": ["semana22-bd-admin"],
    "secrets get-iam-policy": {"bindings": [{"role": "roles/secretmanager.secretAccessor",
                                             "members": [f"serviceAccount:semana22-cargador@{PROYECTO}.iam.gserviceaccount.com"]}]},
    "artifacts repositories list": ["semana22"], "run services list": ["semana22-api", "semana22-worker"],
    "run jobs list": ["semana22-cargador"],
    "run services get-iam-policy": {"bindings": [{"role": "roles/run.invoker",
                                                  "members": [f"serviceAccount:semana22-tareas@{PROYECTO}.iam.gserviceaccount.com"]}]},
    "api-gateway apis list": ["semana22"], "api-gateway api-configs list": ["semana22"],
    "api-gateway gateways list": ["semana22"],
    "dlp inspect-templates list": [f"projects/{PROYECTO}/locations/us-central1/inspectTemplates/semana22"],
    "dlp deidentify-templates list": [f"projects/{PROYECTO}/locations/us-central1/deidentifyTemplates/semana22"],
    "model-armor templates list": [f"projects/{PROYECTO}/locations/us-central1/templates/semana22"],
    "billing budgets list": json.dumps([{"displayName": "semana22"}, {"displayName": "otra"}]),
}


def test_cada_categoria_encuentra_lo_sembrado_y_con_desplegado_todo_es_esperado():
    informe, _ = _informe(PLANTADO)
    assert informe["quedan"] == "revisar"
    esperadas = set(INV.CATEGORIAS) -{"anillos_kms", "llaves_kms", "bucket_logs", "servicios_habilitados"}
    assert set(informe["inesperados"]) == esperadas
    assert informe["inesperados"]["cuentas_de_servicio"] == ["semana22-api"]
    assert informe["inesperados"]["enlaces_iam"] == ["roles/aiplatform.user:semana22-worker"]
    assert informe["inesperados"]["usuarios_sql"] == ["semana22-bd:postgres",
                                                     "semana22-bd:semana22-herramientas@<project>.iam"]
    assert informe["inesperados"]["registros_dns"] == ["semana22-internal:a1b2.c3d4.us-central1.sql.goog."]
    assert informe["inesperados"]["enlaces_iam_llave"] == [
        "roles/cloudkms.cryptoKeyEncrypterDecrypter:service-<project>"]
    assert informe["inesperados"]["enlaces_iam_run"] == ["semana22-api:roles/run.invoker:semana22-tareas",
                                                        "semana22-worker:roles/run.invoker:semana22-tareas"]
    assert informe["inesperados"]["bases_firestore"] == ["(default)"]
    assert informe["inesperados"]["colas_tareas"] == ["consultas"]
    assert informe["inesperados"]["presupuestos"] == ["semana22"]
    assert informe["inesperados"]["auditoria_iam"] == ["aiplatform.googleapis.com:DATA_ACCESS"]
    assert any("service-<project>" in x for x in informe["inesperados"]["enlaces_iam_cuenta"])
    texto = json.dumps(informe)
    assert PROYECTO not in texto and NUMERO not in texto and CUENTA not in texto
    desplegado, _ = _informe(PLANTADO, con_desplegado=True)
    assert desplegado["inesperados"] == {} and desplegado["quedan"] == "nada"


@pytest.mark.parametrize("clave, categorias", [
    ("services list --enabled", {"servicios_habilitados"}),
    ("tasks queues list", {"colas_tareas"}),
    ("kms keyrings list", {"anillos_kms", "llaves_kms", "enlaces_iam_llave"}),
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
    assert INV.consultar(guion('read x && echo entrada; '
                               'echo "$CLOUDSDK_CORE_DISABLE_PROMPTS $CLOUDSDK_CORE_SHOULD_PROMPT_TO_ENABLE_API"')) == ["1 false"]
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
    assert pedidas and all({"list", "get-iam-policy"} & set(o) for o in pedidas)


def test_las_apis_del_inventario_son_las_del_modulo():
    bloque = (TF / "locals.tf").read_text(encoding="utf-8").split("apis = [", 1)[1].split("]", 1)[0]
    assert sorted(re.findall(r'"([^"]+)"', bloque)) == sorted(INV.APIS)


def test_sin_cuenta_de_facturacion_el_presupuesto_es_no_medido():
    consultar, _ = _cli(LIMPIO)
    informe = INV.inventario(consultar, PROYECTO, cuenta=None)
    assert informe["no_medido"] == ["presupuestos"]
    assert informe["quedan"] == "revisar"


def test_los_permitidos_cambian_con_desplegado():
    assert INV.permitidos(False) == {"anillos_kms": {"semana22"}, "llaves_kms": {"semana22"},
                                     "bucket_logs": {"_Default"}, "servicios_habilitados": None}
    assert set(INV.permitidos(True)) == set(INV.CATEGORIAS)
    assert set(INV.permitidos(True).values()) == {None}


# ---------- coverage of the Terraform module and CLI ----------

def test_el_inventario_cubre_cada_tipo_de_recurso_que_el_modulo_crea():
    tipos = set()
    for ruta in TF.glob("*.tf"):
        tipos |= set(re.findall(r'^resource\s+"([^"]+)"', ruta.read_text(encoding="utf-8"), re.M))
    assert tipos and tipos == set(INV.TIPOS_CUBIERTOS)
    # The API Gateway is the one thing desplegar.sh creates outside the module.
    assert set(INV.CATEGORIAS) - set(INV.TIPOS_CUBIERTOS.values()) == {"apis_gateway", "configs_gateway", "gateways"}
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


def test_el_plan_real_se_puede_ver_sin_aplicarlo_y_el_operador_no_sale_del_modulo():
    guion = (SCRIPTS / "desplegar.sh").read_text(encoding="utf-8")
    assert guion.index('" plan ') < guion.index('if [[ "$MODO" == "plan" ]]') < guion.index('" apply ')
    assert '" output -state="$ESTADO" -raw url_servicio_api' in guion      # Terraform takes no option after the name
    for nombre in ("desplegar.sh", "destruir.sh"):
        texto = (SCRIPTS / nombre).read_text(encoding="utf-8")
        # Every gcloud call acts as the operator, and what any tool prints, errors included, goes through the filter.
        actua = texto.split('export CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT="$OPERADOR"', 1)
        assert len(actua) == 2 and "exec > >(ocultar) 2>&1" in actua[0], nombre
        assert "api-gateway" not in actua[0].split('MODO" == "simulacion"', 1)[1].split("exit 0\nfi", 1)[1], nombre
    [clave] = [x for x in guion.splitlines() if "set-password postgres" in x and "gcloud" in x and "echo" not in x]
    assert clave.startswith("CLOUDSDK_CORE_DISABLE_FILE_LOGGING=1 ")       # gcloud's own log keeps the arguments
    assert "umask 077" in guion          # the plan and the state hold the project and the billing account
    for nombre in ("desplegar.sh", "destruir.sh"):
        assert "TF_VAR_numero_proyecto" in (SCRIPTS / nombre).read_text(encoding="utf-8"), nombre
    # The operator runs the module, so the module cannot be what creates it.
    assert '"semana22-operador"' not in (TF / "locals.tf").read_text(encoding="utf-8")


# ---------- deploy and teardown scripts: simulation never calls a cloud tool ----------

SCRIPTS = RAIZ / "semana-22" / "infra"


def _script(nombre, *args, tmp_path, extra=None):
    bin_falso = tmp_path / "bin"
    bin_falso.mkdir(exist_ok=True)
    for herramienta in ("gcloud", "terraform"):
        ruta = bin_falso / herramienta
        if not ruta.exists():
            ruta.write_text("#!/bin/sh\necho called >&2\nexit 99\n", encoding="utf-8")
            ruta.chmod(0o755)
    entorno = {**os.environ, "PATH": f"{bin_falso}:{os.environ['PATH']}", **(extra or {})}
    return subprocess.run(["bash", str(SCRIPTS / nombre), *args], capture_output=True, text=True, env=entorno,
                          timeout=60)


def test_los_scripts_son_ejecutables():
    for nombre in ("desplegar.sh", "destruir.sh"):
        assert os.access(SCRIPTS / nombre, os.X_OK), nombre


@pytest.mark.parametrize("nombre", ["desplegar.sh", "destruir.sh"])
def test_la_sintaxis_del_guion_completo_es_valida(nombre):
    """The simulation exits before the part that acts, and bash reads a script as it goes: only `bash -n` reads it all."""
    r = subprocess.run(["bash", "-n", str(SCRIPTS / nombre)], capture_output=True, text=True, timeout=60)
    assert (r.returncode, r.stderr) == (0, "")


def test_desplegar_simula_sin_nube_ni_herramientas(tmp_path):
    r = _script("desplegar.sh", tmp_path=tmp_path)
    assert r.returncode == 0 and r.stderr == ""
    assert "Simulation. No Google Cloud calls were made" in r.stdout
    assert "google_cloud_run_v2_service" in r.stdout and "google_billing_budget" in r.stdout
    assert "called" not in r.stderr


def test_destruir_simula_sin_nube_ni_herramientas(tmp_path):
    r = _script("destruir.sh", tmp_path=tmp_path)
    assert r.returncode == 0 and "Simulation. No Google Cloud calls were made" in r.stdout
    assert "terraform destroy" in r.stdout and "called" not in r.stderr


@pytest.mark.parametrize("nombre", ["desplegar.sh", "destruir.sh"])
def test_si_sin_tfvars_se_niega_antes_de_tocar_nada(tmp_path, nombre):
    r = _script(nombre, "--si", tmp_path=tmp_path, extra={"S22_TFVARS": str(tmp_path / "no-existe.tfvars")})
    assert r.returncode == 2 and "missing" in r.stderr and "called" not in r.stderr


def test_un_argumento_desconocido_falla(tmp_path):
    assert _script("desplegar.sh", "--raro", tmp_path=tmp_path).returncode == 2
    assert _script("destruir.sh", "--raro", tmp_path=tmp_path).returncode == 2


FALSO = """#!/bin/sh
# A double of gcloud and terraform: it records who it acts as and its arguments, answers what the scripts read, and
# writes the project to stderr, as gcloud does when it impersonates.
echo "$(basename "$0") [${CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT:-self}] $*" >> "$REGISTRO"
case "$*" in
  "config get-value project") echo PROYECTO; exit 0 ;;
  "projects describe"*) echo NUMERO; exit 0 ;;
  "auth print-access-token"*) echo credencial-ficticia; exit 0 ;;
  output*) echo https://api.ejemplo.test; exit 0 ;;
  *describe*) exit "$EXISTE" ;;
  *"api-configs list"*) echo projects/PROYECTO/configs/semana22-1; exit 0 ;;
  *get-iam-policy*) echo '{}'; exit 0 ;;
  *"budgets list"*) echo '[]'; exit 0 ;;
esac
echo "WARNING: acting on PROYECTO (NUMERO)" >&2
""".replace("PROYECTO", PROYECTO).replace("NUMERO", NUMERO)


def _actuar(nombre, *args, tmp_path, existe):
    """The part of a script that acts, whole, with doubles: (process, the commands it ran, in order)."""
    carpeta, registro, tfvars = tmp_path / "bin", tmp_path / "registro", tmp_path / "lab.tfvars"
    carpeta.mkdir()
    for herramienta in ("gcloud", "terraform"):
        (carpeta / herramienta).write_text(FALSO, encoding="utf-8")
        (carpeta / herramienta).chmod(0o755)
    tfvars.write_text("", encoding="utf-8")
    r = _script(nombre, *args, tmp_path=tmp_path, extra={
        "REGISTRO": str(registro), "EXISTE": "0" if existe else "1", "S22_TFVARS": str(tfvars),
        "S22_ESTADO": str(tmp_path / "estado" / "terraform.tfstate"), "TF_VAR_cuenta_facturacion": CUENTA})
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
    assert r.returncode == 0 and "== Done." in r.stdout, r.stdout
    _orden(comandos, " plan ", "services identity create", " apply ", " output ", "apis create", "api-configs create",
           "gateways create", "set-password postgres", "versions add semana22-bd-admin", "jobs execute semana22-cargador")
    _sin_identificadores_y_como_operador(r, comandos)
    clave = re.search(r"--password=(\S+)", "\n".join(comandos))[1]
    assert len(clave) >= 43 and clave not in r.stdout + r.stderr
    assert oct((tmp_path / "estado" / "terraform.tfstate").stat().st_mode)[-3:] == "600"


def test_destruir_si_borra_el_gateway_antes_y_termina_con_el_inventario(tmp_path):
    r, comandos = _actuar("destruir.sh", "--si", tmp_path=tmp_path, existe=True)
    _orden(comandos, "gateways delete", "api-configs delete semana22-1", "apis delete", " destroy ", "services list")
    _sin_identificadores_y_como_operador(r, [c for c in comandos if "get-value project" not in c or "[self]" in c])
    assert r.returncode == 0 and "== Clean inventory" in r.stdout, r.stdout


def test_el_gateway_se_crea_y_se_borra_con_gcloud_porque_el_proveedor_no_lo_trae():
    crear = (SCRIPTS / "desplegar.sh").read_text(encoding="utf-8")
    borrar = (SCRIPTS / "destruir.sh").read_text(encoding="utf-8")
    for pieza in ("api-gateway apis create semana22", "api-gateway api-configs create", "api-gateway gateways create",
                  "api-gateway gateways update", "--backend-auth-service-account=\"semana22-gateway@"):
        assert pieza in crear, pieza
    for pieza in ("api-gateway gateways delete semana22", "api-gateway api-configs delete", "api-gateway apis delete semana22"):
        assert pieza in borrar, pieza
    assert (TF / "openapi.yaml.tftpl").exists()
