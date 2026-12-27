"""Week 22, activity 4: the offline plan check, on the real module's files and on altered plans ($0, no cloud).

The check reads `terraform show -json` and fails on a public database address, a user-managed key, a bucket without
uniform access, a password in a SQL user, or a labelable resource without the proyecto and componente labels.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.cargar import cargar  # noqa: E402

VP = cargar("verificar_plan_s22", RAIZ / "semana-22" / "infra" / "verificar_plan.py")
TF = RAIZ / "semana-22" / "infra" / "terraform"
ETQ = {"proyecto": "semana22", "componente": "datos"}


def _rec(tipo: str, values: dict | None = None, name: str = "r") -> dict:
    return {"type": tipo, "name": name, "address": f"{tipo}.{name}", "values": values or {}}


def _plan(*recursos, hijos: list[dict] | None = None) -> dict:
    raiz = {"resources": list(recursos)}
    if hijos:
        raiz["child_modules"] = [{"resources": list(hijos)}]
    return {"planned_values": {"root_module": raiz}}


def _sql(ipv4=False, redes=None, etiquetas=ETQ) -> dict:
    ip = {"ipv4_enabled": ipv4}
    if redes is not None:
        ip["authorized_networks"] = redes
    return _rec("google_sql_database_instance", {"settings": [{"ip_configuration": [ip], "user_labels": etiquetas}]})


def test_un_plan_que_cumple_no_tiene_defectos():
    plan = _plan(_sql(), _rec("google_storage_bucket", {"uniform_bucket_level_access": True,
                                                         "labels": {"proyecto": "semana22", "componente": "datos"}}),
                 _rec("google_sql_user", {"name": "semana22-herramientas", "type": "CLOUD_IAM_SERVICE_ACCOUNT"}))
    assert VP.defectos(plan, etiquetables={"google_storage_bucket", "google_sql_database_instance"}) == []


@pytest.mark.parametrize("sql", [_sql(ipv4=True), _sql(redes=[{"value": "0.0.0.0/0"}])])
def test_una_base_con_direccion_publica_o_redes_autorizadas_falla(sql):
    assert any("public database address" in d for d in VP.defectos(_plan(sql), etiquetables=set()))


def test_una_llave_de_cuenta_de_servicio_gestionada_por_el_usuario_falla():
    plan = _plan(_rec("google_service_account_key"))
    assert any("service account key" in d for d in VP.defectos(plan, etiquetables=set()))


def test_una_contrasena_de_usuario_sql_en_terraform_falla():
    plan = _plan(_rec("google_sql_user", {"name": "postgres", "password": "no-va-en-el-estado"}))
    assert any("password" in d for d in VP.defectos(plan, etiquetables=set()))


@pytest.mark.parametrize("valor", [None, False])
def test_un_bucket_sin_acceso_uniforme_falla(valor):
    values = {} if valor is None else {"uniform_bucket_level_access": valor}
    assert any("uniform bucket-level access" in d for d in VP.defectos(_plan(_rec("google_storage_bucket", values)),
                                                                        etiquetables=set()))


@pytest.mark.parametrize("etiquetas", [None, {}, {"proyecto": "semana22"}, {"proyecto": "otra", "componente": "api"},
                                       {"proyecto": "semana22", "componente": ""}])
def test_un_recurso_etiquetable_sin_proyecto_y_componente_falla(etiquetas):
    values = {} if etiquetas is None else {"labels": etiquetas}
    plan = _plan(_rec("google_cloud_run_v2_service", values))
    assert any("proyecto/componente" in d for d in VP.defectos(plan, etiquetables={"google_cloud_run_v2_service"}))


def test_las_etiquetas_se_leen_en_labels_o_en_settings_user_labels_y_en_modulos_hijos():
    plan = _plan(_sql(etiquetas={"proyecto": "semana22", "componente": "datos"}),
                 hijos=[_rec("google_cloud_run_v2_service",
                             {"labels": {"proyecto": "semana22", "componente": "api"}}, name="api")])
    assert VP.defectos(plan, etiquetables={"google_sql_database_instance", "google_cloud_run_v2_service"}) == []
    malo = _plan(hijos=[_rec("google_cloud_run_v2_service", {"labels": {"proyecto": "semana22"}}, name="api")])
    assert VP.defectos(malo, etiquetables={"google_cloud_run_v2_service"}) != []


def test_el_esquema_del_proveedor_dice_que_tipos_llevan_etiquetas():
    esquema = {"provider_schemas": {"registry.terraform.io/hashicorp/google": {"resource_schemas": {
        "google_con_labels": {"block": {"attributes": {"labels": {"type": ["map", "string"]}}}},
        "google_sin": {"block": {"attributes": {"name": {"type": "string"}}}},
        "google_sql_database_instance": {"block": {
            "attributes": {"name": {"type": "string"}},
            "block_types": {"settings": {"block": {"attributes": {"user_labels": {"type": ["map", "string"]}}}}}}},
    }}}}
    assert VP.tipos_etiquetables(esquema) == {"google_con_labels", "google_sql_database_instance"}


def test_el_programa_sale_sin_codigo_cero_si_hay_defectos(tmp_path, capsys):
    esquema = tmp_path / "esquema.json"
    esquema.write_text(json.dumps({"provider_schemas": {"google": {"resource_schemas": {
        "google_cloud_run_v2_job": {"block": {"attributes": {"labels": {}}}}}}}}), encoding="utf-8")

    def correr(plan: dict) -> tuple[int, str]:
        ruta = tmp_path / "plan.json"
        ruta.write_text(json.dumps(plan), encoding="utf-8")
        codigo = VP.main([str(ruta), "--schema", str(esquema)])
        return codigo, "".join(capsys.readouterr())
    codigo, texto = correr(_plan(_sql()))
    assert codigo == 0 and "plan ok: 1 resources" in texto
    codigo, texto = correr(_plan(_sql(ipv4=True)))
    assert codigo == 1 and "google_sql_database_instance.r: public database address" in texto
    codigo, texto = correr(_plan(_rec("google_cloud_run_v2_job")))
    assert codigo == 1 and "labels" in texto
    codigo, texto = correr(_plan())
    assert codigo == 1 and "no resources" in texto          # an empty plan proves nothing


def test_sin_el_esquema_no_se_aprueba_un_plan(tmp_path):
    """Without it no type would count as labelable, and the label check would pass by looking at nothing."""
    (tmp_path / "plan.json").write_text(json.dumps(_plan(_sql())), encoding="utf-8")
    with pytest.raises(SystemExit) as fin:
        VP.main([str(tmp_path / "plan.json")])
    assert fin.value.code == 2


# ---------- the module's files ----------

def test_el_modulo_tiene_los_recursos_y_los_topes_de_la_decision():
    texto = "\n".join(p.read_text(encoding="utf-8") for p in sorted(TF.glob("*.tf")))
    piezas = ("google_sql_database_instance", "ipv4_enabled = false", "psc_config", "google_kms_crypto_key",
              "destroy_scheduled_duration", "google_firestore_database", "encryption_key_name", "google_cloud_tasks_queue",
              "max_attempts = 1", "max_concurrent_dispatches = 2", "google_model_armor_template",
              "google_secret_manager_secret", "google_artifact_registry_repository",
              "google_cloud_run_v2_service", "google_cloud_run_v2_job", "google_cloud_run_v2_service_iam_member",
              "google_logging_project_bucket_config", "google_project_iam_audit_config",
              "google_compute_route", "199.36.153.8/30", "google_compute_firewall", "google_dns_managed_zone",
              "delete_default_routes_on_create")
    assert [p for p in piezas if p not in texto] == []
    assert "google_service_account_key" not in texto
    # The budget outlives every session and needs billing permissions: the owner creates it once, in activity 5.
    assert "google_billing_budget" not in texto


def test_un_segundo_despliegue_no_choca_con_los_nombres_del_primero():
    """A deleted KMS key's name can never be used again, and a deleted queue's only after 3 days (docs read 2026-12-23):
    both carry a suffix that is fixed while the session's state lives and new after each teardown."""
    sesion = _bloque("terraform_data", "sesion")
    assert "timestamp()" in sesion and "ignore_changes = [input]" in sesion
    for tipo, nombre in (("google_kms_key_ring", "semana22"), ("google_cloud_tasks_queue", "consultas")):
        assert "${terraform_data.sesion.output}" in _bloque(tipo, nombre), tipo


def test_cada_servicio_existe_solo_cuando_su_imagen_existe():
    """The repository that holds the images and the secret the loader mounts are created by this same module: the first
    apply of a session has no images, and the services come with the second."""
    servicios = {"api": "google_cloud_run_v2_service", "worker": "google_cloud_run_v2_service",
                 "herramientas": "google_cloud_run_v2_service", "cargador": "google_cloud_run_v2_job"}
    for nombre, tipo in servicios.items():
        bloque = re.sub(r" +", " ", _bloque(tipo, nombre))
        assert f"count = var.imagenes.{nombre} == null ? 0 : 1" in bloque, nombre
        assert f"image = var.imagenes.{nombre}\n" in bloque, nombre
    variables = (TF / "variables.tf").read_text(encoding="utf-8")
    bloque = variables.split('variable "imagenes" {', 1)[1].split("\n}\n", 1)[0]
    assert set(re.findall(r"(\w+)\s+= optional\(string\)", bloque)) == set(servicios)
    assert re.search(r"default\s+= \{\}", bloque)


RECIBE = {
    "cargador": {"INSTANCIA_CLOUD_SQL", "USUARIO_LECTOR", "PROVEEDOR_SECRETOS", "RUTA_SECRETO_BD"},
    "herramientas": {"PROYECTO", "REGION", "INSTANCIA_CLOUD_SQL", "USUARIO_BD"},
    "worker": {"PROYECTO", "REGION", "PLAZO_BUCLE_S", "CACHE_PROMPT", "RUTEO", "PRESUPUESTO_TAREA", "PROVEEDOR_MODELO",
               "PROVEEDOR_GUARDARRAIL", "PROVEEDOR_ESTADO", "PROVEEDOR_TRAZAS", "URL_HERRAMIENTAS", "PLANTILLA_GUARDARRAIL"},
    "api": {"PROYECTO", "REGION", "PROVEEDOR_ESTADO", "VENCIMIENTO_EN_CURSO_S", "COLA_TAREAS", "URL_WORKER", "CUENTA_TAREAS",
            "EMISOR_JWT", "CLIENTE_JWT"},
}


@pytest.mark.parametrize("nombre", sorted(RECIBE))
def test_cada_servicio_recibe_lo_que_su_codigo_lee(nombre):
    """A variable the code needs and Terraform forgets is a service that refuses to start, seen only when deployed."""
    tipo = "google_cloud_run_v2_job" if nombre == "cargador" else "google_cloud_run_v2_service"
    dadas = set(re.findall(r'name\s+= "([A-Z_]+)"', _bloque(tipo, nombre)))
    assert dadas == RECIBE[nombre]
    codigo = "\n".join(p.read_text(encoding="utf-8") for p in sorted((RAIZ / "semana-22" / nombre).glob("*.py")))
    assert sorted(v for v in dadas if not re.search(rf"\b{v}\b", codigo)) == []


def test_los_servicios_se_nombran_entre_si_por_sus_recursos():
    """Addresses, accounts and the database user come from the resources: a name written twice can differ."""
    def valor(servicio: str, variable: str) -> str:
        tipo = "google_cloud_run_v2_job" if servicio == "cargador" else "google_cloud_run_v2_service"
        return re.search(rf'name\s+= "{variable}"[^\n]*\n\s+value = (\S+)', _bloque(tipo, servicio)).group(1)
    assert valor("cargador", "USUARIO_LECTOR") == valor("herramientas", "USUARIO_BD") == "google_sql_user.herramientas.name"
    assert valor("api", "URL_WORKER") == "google_cloud_run_v2_service.worker[0].uri"
    assert valor("api", "CUENTA_TAREAS") == 'google_service_account.cuentas["semana22-tareas"].email'
    assert valor("worker", "URL_HERRAMIENTAS") == "google_cloud_run_v2_service.herramientas[0].uri"
    # The id is projects/<p>/locations/<r>/templates/<t>, the full name the Model Armor client asks for.
    assert valor("worker", "PLANTILLA_GUARDARRAIL") == "google_model_armor_template.semana22.id"
    assert (valor("api", "EMISOR_JWT"), valor("api", "CLIENTE_JWT")) == ("var.emisor_jwt", "var.cliente_jwt")


def test_la_api_no_se_despliega_sin_el_worker_ni_sin_quien_emite_los_tokens():
    variables = (TF / "variables.tf").read_text(encoding="utf-8")
    assert "var.imagenes.api == null || var.imagenes.worker != null" in variables
    assert "var.imagenes.api == null || (var.emisor_jwt != null && var.cliente_jwt != null)" in variables
    for nombre in ("emisor_jwt", "cliente_jwt"):
        bloque = variables.split(f'variable "{nombre}" {{', 1)[1].split("\n}\n", 1)[0]
        # Not a secret, but it names the pool: a plan printed on a screen or a log does not show it.
        assert re.search(r"sensitive\s+= true", bloque) and re.search(r"default\s+= null", bloque), nombre
    assert "cognito-idp" in variables


def _bloque(tipo: str, nombre: str) -> str:
    texto = "\n".join(p.read_text(encoding="utf-8") for p in sorted(TF.glob("*.tf")))
    return texto.split(f'resource "{tipo}" "{nombre}" {{', 1)[1].split("\n}\n", 1)[0]


def test_lo_que_validate_y_el_plan_sin_nube_no_detectan():
    """Each of these passes `validate` and the offline plan, and fails (or does nothing) in the cloud."""
    texto = "\n".join(p.read_text(encoding="utf-8") for p in sorted(TF.glob("*.tf")))
    # The key is useless to a service whose agent cannot encrypt with it.
    permiso = _bloque("google_kms_crypto_key_iam_member", "agentes")
    assert set(re.findall(r'"(gcp-sa-[a-z-]+)"', permiso)) == {"gcp-sa-cloud-sql", "gcp-sa-secretmanager"}
    assert "roles/cloudkms.cryptoKeyEncrypterDecrypter" in permiso
    for tipo, nombre in (("google_sql_database_instance", "bd"), ("google_secret_manager_secret", "bd_admin")):
        assert "google_kms_crypto_key_iam_member.agentes" in _bloque(tipo, nombre), tipo
        assert "google_kms_crypto_key.semana22.id" in _bloque(tipo, nombre), tipo
    # Google gives CMEK on Firestore only to projects on its allowlist (seen live 2026-12-23): Google's own encryption.
    assert "cmek_config" not in _bloque("google_firestore_database", "default")
    # The worker is not in the VPC: internal ingress would refuse its calls. IAM is the control.
    assert "INGRESS_TRAFFIC_ALL" in _bloque("google_cloud_run_v2_service", "herramientas")
    assert "INGRESS_TRAFFIC_INTERNAL_ONLY" in _bloque("google_cloud_run_v2_service", "worker")
    # Without this zone, sqladmin.googleapis.com resolves to addresses the VPC has no route to.
    assert '"googleapis.com."' in _bloque("google_dns_managed_zone", "googleapis")
    assert "199.36.153.11" in _bloque("google_dns_record_set", "googleapis_a")
    assert '"*.googleapis.com."' in _bloque("google_dns_record_set", "googleapis_cname")
    assert "allowed_consumer_projects" in _bloque("google_sql_database_instance", "bd")
    # The connector dials 3307 and looks up the instance's own name; the IAM user needs the instance's flag.
    from google.cloud.sql.connector.connector import SERVER_PROXY_PORT
    assert f'ports    = ["{SERVER_PROXY_PORT}"]' in _bloque("google_compute_firewall", "egress_psc")
    assert "google_sql_database_instance.bd.dns_name" in _bloque("google_dns_managed_zone", "interna")
    assert re.search(r'name\s+= "cloudsql.iam_authentication"\n\s+value = "on"', _bloque("google_sql_database_instance", "bd"))
    # Protected by default, a service would stop the teardown and stay deployed.
    corre = re.findall(r'^resource "(google_cloud_run_v2_(?:service|job))" "(\w+)"', texto, re.M)
    assert len(corre) == 4 and all("deletion_protection = false" in re.sub(r" +", " ", _bloque(*r)) for r in corre)
    # With `limits` set, the provider's default bills the CPU of an idle instance: seen in the bill of 2026-12-27.
    servicios = [r for r in corre if r[0].endswith("_service")]
    assert len(servicios) == 3 and all(re.search(r"^ +cpu_idle = true\b", _bloque(*r), re.M) for r in servicios)
    # The gateway signs with an account of its own, which can invoke the api service and nothing else.
    assert '["semana22-gateway"]' in _bloque("google_cloud_run_v2_service_iam_member", "api_gateway")
    assert len(re.findall(r'"semana22-gateway"', texto)) == 2
    assert 'value = "archivo"' in _bloque("google_cloud_run_v2_job", "cargador")
    assert "VENCIMIENTO_EN_CURSO_S" in _bloque("google_cloud_run_v2_service", "api")
    assert "@sha256:[0-9a-f]{64}$" in texto          # an image by tag is refused before the plan
    # Refused live on 2026-12-23: an internal endpoint's address has this purpose (the other one is for global addresses),
    # and Model Armor wants the full name of each template, which is the id: `name` is only its last part.
    assert re.search(r'purpose\s+= "GCE_ENDPOINT"', _bloque("google_compute_address", "psc"))
    assert re.search(r"ip_address\s+= google_compute_address\.psc\.self_link\b", _bloque("google_compute_forwarding_rule", "psc"))
    armor = _bloque("google_model_armor_template", "semana22")
    assert len(re.findall(r"_template\s+= google_data_loss_prevention_\w+_template\.semana22\.id\n", armor)) == 2
    # Values of the APIs that the provider does not check.
    assert "MEXICO_CURP_NUMBER" in texto and '"MEXICO_CURP"' not in texto
    assert set(re.findall(r'log_type\s+= "([A-Z_]+)"', texto)) == {"DATA_READ", "DATA_WRITE"}


def test_cada_recurso_etiquetable_del_modulo_lleva_su_componente():
    """Static check: every labels line comes from local.etiquetas[<component>], declared in locals.tf."""
    texto = "\n".join(p.read_text(encoding="utf-8") for p in sorted(TF.glob("*.tf")))
    bloque = texto.split("etiquetas = {", 1)[1].split("}", 1)[0]
    declarados = set(re.findall(r'"([a-z]+)"', bloque))
    usados = set(re.findall(r'local\.etiquetas\["([a-z]+)"\]', texto))
    assert usados and usados <= declarados
    asignaciones = re.findall(r"^\s*(?:user_)?labels\s*=\s*(.+)$", texto, re.M)
    assert asignaciones and all(a.startswith("local.etiquetas[") for a in asignaciones)
