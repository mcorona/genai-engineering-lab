"""Week 22, preparation: offline tests ($0, no cloud, no model).

The plan's structure; the pins, with the two new Google libraries and what waits for ADR 0024; Terraform and its
provider pinned by version and sha256 in one place each; the CI paths and the workflow without cloud credentials; the
readiness check in CI and Mac modes, with a double for the command line tools; the boundary of those tools (nothing
they answer is trusted, no identifier reaches the report, no read-only query can change the project); and that the
folder holds no personal data.
"""
from __future__ import annotations

import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
S22 = RAIZ / "semana-22"
PLAN = S22 / "Fas5Sema22.md"
VERSIONES = json.loads((S22 / "preparar" / "versiones.json").read_text(encoding="utf-8"))
FLUJO = RAIZ / ".github" / "workflows" / "eval-semana-22.yml"
TF = S22 / "infra" / "terraform"
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared)
from comun.cargar import cargar  # noqa: E402

S21T = cargar("test_preparacion_s21", RAIZ / "semana-21" / "tests" / "test_preparacion.py")   # its pin and path helpers
S20T = S21T.S20T
V22 = cargar("verificar_entorno_s22", S22 / "preparar" / "verificar_entorno.py")


# ---------- plan ----------

def test_plan_sin_traspaso_completo_y_con_las_reglas_de_la_semana():
    assert S21T.defectos_del_plan(PLAN, ("**Criterion 22 (root README):**", "week 10 rule",
                                         "never with an Anthropic API key")) == []


def test_el_adr_de_la_segunda_nube_no_reutiliza_un_numero():
    """Week 21 took ADR 0023 after this plan was drafted: the design of activity 3 is ADR 0024."""
    adrs = [p.name[:4] for p in (RAIZ / "semana-19" / "arquitectura" / "adr").glob("[0-9]*.md")]
    assert "0023" in adrs
    assert "### 3. Second-cloud design (ADR 0024)" in PLAN.read_text(encoding="utf-8")
    assert "ADR 0023" not in PLAN.read_text(encoding="utf-8").split("\n## Log", 1)[0]


# ---------- pins ----------

def test_grupo_semana22_igual_a_versiones_json():
    pines = VERSIONES["python"]
    assert S20T._grupo("semana22") == [f"{p}=={v}" for p, v in pines.items()]
    assert [p for p, v in pines.items() if not S20T.PIN.match(v) or S21T._version_en_lock(p) != v] == []


def test_cada_pin_viene_de_la_semana_21_o_es_nuevo_y_esta_revisado():
    """A pin is either week 21's, or a new dependency with the facts that were checked before adding it."""
    nuevos = VERSIONES["nuevos"]
    assert set(nuevos) == {"google-auth", "google-genai", "anthropic[vertex]", "google-cloud-firestore",
                           "google-cloud-modelarmor", "cloud-sql-python-connector[pg8000]"}
    ajenos = [p for p, v in VERSIONES["python"].items()
              if p not in nuevos and f"{p}=={v}" not in S20T._grupo("semana21")]
    assert ajenos == []
    prefijos = ("https://github.com/googleapis/", "https://github.com/anthropics/",
                "https://github.com/GoogleCloudPlatform/")
    for paquete, ficha in nuevos.items():
        assert any(ficha["repositorio"].startswith(p) for p in prefijos), paquete
        assert re.fullmatch(r"\d{4}-\d\d-\d\d", ficha["publicado"]) and ficha["licencia"] and ficha["para"], paquete


def test_lo_que_el_adr_0024_descarto_no_entra_al_lock_y_lo_que_eligio_ya_esta():
    """Activity 4 added what ADR 0024 chose and left out the two items it discarded."""
    pendientes = VERSIONES["pendientes"]
    assert set(pendientes) == {"google-cloud-secret-manager", "opentelemetry-exporter-gcp-trace"}
    assert [p for p in pendientes if S21T._version_en_lock(p)] == []
    elegidos = {"anthropic[vertex]", "google-cloud-firestore", "google-cloud-modelarmor",
                "cloud-sql-python-connector[pg8000]"}
    assert elegidos <= set(VERSIONES["python"])
    assert [p for p in elegidos if S21T._version_en_lock(p) != VERSIONES["python"][p]] == []


# ---------- Terraform ----------

def test_terraform_y_su_proveedor_fijados_por_version_y_sha256():
    tf, google = VERSIONES["terraform"], VERSIONES["proveedor_google"]
    hashes = [*tf["sha256"].values(), *google["sha256"].values()]
    assert set(tf["sha256"]) == set(google["sha256"]) == {"linux_amd64", "darwin_arm64"}
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes) and len(set(hashes)) == 4


def test_versions_tf_y_el_lock_del_proveedor_dicen_lo_mismo_que_versiones_json():
    version = VERSIONES["proveedor_google"]["version"]
    declarado = (TF / "versions.tf").read_text(encoding="utf-8")
    assert f'required_version = "~> {VERSIONES["terraform"]["version"]}"' in declarado
    assert re.search(rf'source\s+= "hashicorp/google"\n\s+version = "= {re.escape(version)}"', declarado)
    candado = (TF / ".terraform.lock.hcl").read_text(encoding="utf-8")
    assert re.findall(r'^provider "([^"]+)"', candado, re.M) == ["registry.terraform.io/hashicorp/google"]
    assert f'version     = "{version}"' in candado
    assert [s for s in VERSIONES["proveedor_google"]["sha256"].values() if f'"zh:{s}"' not in candado] == []


# ---------- CI ----------

def test_regresion_incluye_semana22():
    flujo = (RAIZ / ".github" / "workflows" / "evals-semana-06.yml").read_text(encoding="utf-8")
    assert "semana-22/**" in S21T._rutas_del_flujo(flujo)


def test_eval_semana_22_sin_credenciales_sin_skips_con_pines_y_acciones_fijas():
    flujo = FLUJO.read_text(encoding="utf-8")
    # The offline plan needs the provider to believe it has a token: this literal, once, is the only one allowed.
    ficticio = 'GOOGLE_OAUTH_ACCESS_TOKEN=offline "$RUNNER_TEMP/tfbin/terraform" plan '
    assert flujo.count(ficticio) == 1
    assert not re.search(r"aws-actions|google-github-actions|azure/login|AWS_|GOOGLE_|ARM_|gcloud|\baz login|secrets\.|"
                         r"id-token", flujo.replace(ficticio, ""))
    assert "\npermissions:\n  contents: read\n" in flujo
    usos = re.findall(r"uses: (\S+)", flujo)
    assert usos and all(re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", u) for u in usos), usos
    assert "verificar_entorno.py --ci" in flujo and "semana-22/tests" in flujo
    assert flujo.count('grep -q "SKIPPED"') == flujo.count("-m pytest") == flujo.count("set -o pipefail") >= 1
    assert [f"{p}=={v}" for p, v in VERSIONES["python"].items() if f'"{p}=={v}"' not in flujo] == []


APAGA_UN_PASO = re.compile(r"^\s*(?:- )?(?:if|continue-on-error|env|defaults|needs|shell):|\|\||set \+e|secrets", re.M)


def _puede_pasar_sin_comprobar(flujo: str) -> bool:
    """The workflow has a key or a shell form that can leave a job green without its check, or a second permissions
    block. This week's workflow needs none of them, so any use has to be allowed here on purpose."""
    return bool(APAGA_UN_PASO.search(flujo)) or flujo.count("permissions:") != 1


def test_eval_semana_22_no_puede_pasar_sin_comprobar():
    assert not _puede_pasar_sin_comprobar(FLUJO.read_text(encoding="utf-8"))


@pytest.mark.parametrize("antes, despues", [
    ("    timeout-minutes: 10\n", "    timeout-minutes: 10\n    if: false\n"),
    ("    timeout-minutes: 10\n", "    timeout-minutes: 10\n    continue-on-error: true\n"),
    ("    timeout-minutes: 10\n", "    timeout-minutes: 10\n    permissions: write-all\n"),
    ("      - name: Tests", "      - if: false\n        name: Tests"),
    ("sha256sum -c -", "sha256sum -c - || true"),
    ("set -o pipefail", "set +e"),
    ("--ci\n", "--ci ${{ secrets['K'] }}\n"),
])
def test_un_flujo_que_apaga_una_comprobacion_se_detecta(antes, despues):
    flujo = FLUJO.read_text(encoding="utf-8")
    assert antes in flujo and _puede_pasar_sin_comprobar(flujo.replace(antes, despues, 1))


def test_git_ignora_lo_que_terraform_guarda_con_datos_de_la_cuenta(tmp_path):
    """Variables, saved plans and state can hold the project and the billing account; the pins are versioned. The
    repository's rules are read in an empty repository: git refuses paths behind mutator's symbolic links."""
    archivos = ["lab.tfvars", "lab.auto.tfvars.json", "sesion.tfplan", "terraform.tfstate", ".terraform/x",
                "versions.tf", ".terraform.lock.hcl"]
    (tmp_path / ".gitignore").write_text((RAIZ / ".gitignore").read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=60)
    r = subprocess.run(["git", "check-ignore", *(f"semana-22/infra/terraform/{a}" for a in archivos)],
                       cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert [Path(a).name for a in r.stdout.split()] == ["lab.tfvars", "lab.auto.tfvars.json", "sesion.tfplan",
                                                        "terraform.tfstate", "x"]


def test_eval_semana_22_verifica_terraform_antes_de_ejecutarlo():
    """The binary is checked against the sha256 in this repository, not against a list from the same server; the
    provider against the committed lock file, which init may not rewrite."""
    flujo = FLUJO.read_text(encoding="utf-8")
    version, sha = VERSIONES["terraform"]["version"], VERSIONES["terraform"]["sha256"]["linux_amd64"]
    zip_ = f"terraform_{version}_linux_amd64.zip"
    pasos = [f"https://releases.hashicorp.com/terraform/{version}/{zip_}", f'echo "{sha}  {zip_}" | sha256sum -c -',
             f"unzip -q {zip_}", "fmt -check -recursive", "init -backend=false -input=false -lockfile=readonly",
             "validate -no-color"]
    posiciones = [flujo.find(p) for p in pasos]
    assert -1 not in posiciones and posiciones == sorted(posiciones), dict(zip(pasos, posiciones))
    assert "SHA256SUMS" not in flujo and "terraform apply" not in flujo


def _listas_escaneadas(flujo: str) -> list[str]:
    """The dependency lists that the workflow's OSV command names, in the one form allowed: the pinned binary and the
    repository's exceptions, with nothing after the lists that could change its exit code."""
    orden = re.search(r'^ +"\$RUNNER_TEMP/osv-scanner_linux_amd64" scan source --config osv-scanner\.toml((?: -L \S+)+)$', flujo, re.M)
    return orden.group(1).split()[1::2] if orden else []


def test_eval_semana_22_escanea_las_dependencias_de_cada_imagen():
    """Activity 10: a new image's list has to join the scan. The scanner and its sha256 are week 21's."""
    flujo = FLUJO.read_text(encoding="utf-8")
    imagenes = sorted(p.relative_to(RAIZ).as_posix() for p in S22.glob("*/requirements.txt"))
    assert len(imagenes) == 4 and sorted(_listas_escaneadas(flujo)) == imagenes
    de_la_21 = (RAIZ / ".github" / "workflows" / "eval-semana-21.yml").read_text(encoding="utf-8")
    fijado = re.findall(r"^ +(?:curl .*osv-scanner_linux_amd64|echo .*osv-scanner_linux_amd64\" \| sha256sum -c -)$", de_la_21, re.M)
    posiciones = [flujo.find(linea) for linea in [*fijado, "osv-scanner_linux_amd64\" scan source"]]
    assert len(fijado) == 2 and -1 not in posiciones and posiciones == sorted(posiciones)


@pytest.mark.parametrize("antes, despues", [
    (" -L semana-22/worker/requirements.txt", ""),
    ("-L semana-22/worker/requirements.txt", "-L semana-22/worker/requirements.txt --version"),
    ('"$RUNNER_TEMP/osv-scanner_linux_amd64" scan', '# "$RUNNER_TEMP/osv-scanner_linux_amd64" scan'),
])
def test_un_escaneo_recortado_se_detecta(antes, despues):
    flujo = FLUJO.read_text(encoding="utf-8")
    assert antes in flujo and len(_listas_escaneadas(flujo.replace(antes, despues, 1))) < 4


def test_eval_semana_22_corre_cuando_cambia_lo_que_lee():
    """#439: a file a week's tests read changed alone, and no check ran."""
    rutas = S21T._rutas_del_flujo(FLUJO.read_text(encoding="utf-8"))
    leidos = [ruta.absolute().relative_to(RAIZ).as_posix() for ruta, _ in V22.TRASPASO.values()]
    leidos += ["semana-22/Fas5Sema22.md", "semana-22/infra/terraform/.terraform.lock.hcl",
               "semana-20/preparar/verificar_entorno.py", "semana-20/tests/test_preparacion.py",
               "semana-21/preparar/verificar_entorno.py", "semana-21/preparar/versiones.json",
               "semana-21/tests/test_preparacion.py", "semana-19/comun/cargar.py", "pyproject.toml", "uv.lock", "osv-scanner.toml",
               ".github/workflows/eval-semana-17.yml", ".github/workflows/eval-semana-21.yml",
               ".github/workflows/eval-semana-22.yml", ".github/workflows/evals-semana-06.yml"]
    filas = json.loads((S22 / "resultados" / "matriz.json").read_text(encoding="utf-8"))
    leidos += [r for f in filas for n in ("aws", "azure", "gcp") for r in f[n]["evidencia"] + f[n].get("decision", [])]
    assert [f for f in leidos if not any(fnmatch.fnmatch(f, r) for r in rutas)] == []


# ---------- readiness check: a double for gcloud, az and terraform ----------

PROYECTO = "lab-prueba-01"
CORREO = "persona@ejemplo.test"
CUENTA_FACTURACION = "0A0A0A-1B1B1B-2C2C2C"
SA = f"@{PROYECTO}.iam.gserviceaccount.com"
SANO = {
    "auth list": CORREO,
    "config get-value": PROYECTO,
    "projects describe": "ACTIVE",
    "billing projects": json.dumps({"billingAccountName": f"billingAccounts/{CUENTA_FACTURACION}", "billingEnabled": True}),
    "services list": "aiplatform.googleapis.com\nrun.googleapis.com",
    "iam service-accounts": f"semana22-operador{SA}\notra{SA}",
    "auth print-access-token": "credencial-ficticia",
    "billing budgets": "semana12",
    "account list": "Enabled\nDisabled",
    "version -json": json.dumps({"terraform_version": VERSIONES["terraform"]["version"]}),
}


def _cli(**cambios):
    """A command line double: the answer of each command by its words; None is a command that failed."""
    respuestas = {**SANO, **{k.replace("_", " "): v for k, v in cambios.items()}}
    pedidas = []

    def consultar(orden):
        pedidas.append(orden)
        clave = next(k for k in sorted(respuestas, key=len, reverse=True) if " ".join(orden[1:]).startswith(k))
        return respuestas[clave]
    return consultar, pedidas


def test_google_cloud_listo():
    consultar, pedidas = _cli()
    assert V22.google_cloud(consultar) == {
        "sesion": True, "proyecto_activo": True, "facturacion": True,
        "apis": {a: a in ("aiplatform.googleapis.com", "run.googleapis.com") for a in V22.APIS},
        "cuentas_de_servicio": {"semana12-operador": False, "semana12-ci": False, "semana22-operador": True},
        "suplantacion_operador": True,
        "presupuestos": {"semana12": True, "semana22": False}}
    de_cuenta = [a for o in pedidas for a in o if a.startswith("--billing-account=")]
    assert de_cuenta == [f"--billing-account={CUENTA_FACTURACION}"]   # the project's own account, as gcloud names it


def test_el_informe_no_lleva_correo_proyecto_cuenta_ni_token():
    consultar, _ = _cli()
    texto = json.dumps([V22.google_cloud(consultar), V22.azure(consultar), V22.terraform(consultar)])
    assert [s for s in (CORREO, PROYECTO, CUENTA_FACTURACION, "credencial", "gserviceaccount") if s in texto] == []


@pytest.mark.parametrize("cambios, esperado", [
    ({"auth_list": None}, {"sesion": False}),
    ({"auth_list": ""}, {"sesion": False}),
    ({"config_get-value": ""}, {"sesion": True, "proyecto_activo": False}),
    ({"config_get-value": "--format=json"}, {"sesion": True, "proyecto_activo": False}),   # an option, not a project
    ({"config_get-value": "a; rm -rf ~"}, {"sesion": True, "proyecto_activo": False}),
    ({"projects_describe": "DELETE_REQUESTED"}, {"sesion": True, "proyecto_activo": False}),
    ({"projects_describe": None}, {"sesion": True, "proyecto_activo": False}),
])
def test_sin_sesion_o_sin_proyecto_no_se_pregunta_mas(cambios, esperado):
    consultar, pedidas = _cli(**cambios)
    assert V22.google_cloud(consultar) == esperado
    assert not any(o[1] in ("services", "iam", "billing") for o in pedidas)


def test_lo_que_no_se_pudo_leer_es_none_y_no_ausente():
    """A refused query is not evidence that the account or the budget is gone."""
    consultar, _ = _cli(**{"services_list": None, "iam_service-accounts": None, "billing_budgets": None})
    g = V22.google_cloud(consultar)
    for clave in ("apis", "cuentas_de_servicio", "presupuestos"):
        assert set(g[clave].values()) == {None}, clave
    assert g["suplantacion_operador"] is None


@pytest.mark.parametrize("respuesta, facturacion", [
    (None, None), ("no es json", None), ("[]", None), ('{"billingEnabled": "true"}', None),
    ('{"billingEnabled": true, "billingAccountName": "--project=otro"}', True),   # enabled, but no account to ask about
    ("{}", False), ('{"billingEnabled": false, "billingAccountName": ""}', False),
])
def test_facturacion_con_respuestas_inesperadas(respuesta, facturacion):
    consultar, pedidas = _cli(**{"billing_projects": respuesta})
    g = V22.google_cloud(consultar)
    assert g["facturacion"] is facturacion and set(g["presupuestos"].values()) == {None}
    assert not any(o[1:3] == ["billing", "budgets"] for o in pedidas)


def test_la_suplantacion_se_prueba_solo_si_el_operador_existe():
    consultar, pedidas = _cli(**{"iam_service-accounts": f"otra{SA}"})
    g = V22.google_cloud(consultar)
    assert g["cuentas_de_servicio"]["semana22-operador"] is False and g["suplantacion_operador"] is None
    assert not any("print-access-token" in o for o in pedidas)
    consultar, _ = _cli(**{"auth_print-access-token": None})
    assert V22.google_cloud(consultar)["suplantacion_operador"] is False


@pytest.mark.parametrize("salida, esperado", [
    ("Enabled\nDisabled\nEnabled", {"sesion": True, "suscripciones_activas": 2}),
    ("Disabled", {"sesion": True, "suscripciones_activas": 0}),
    ("", {"sesion": False}), (None, {"sesion": False}),
])
def test_azure_solo_cuenta_suscripciones(salida, esperado):
    consultar, pedidas = _cli(**{"account_list": salida})
    assert V22.azure(consultar) == esperado
    assert {"--all", "--refresh"} <= set(pedidas[0])   # asks Azure, not the local cache, and lists disabled ones too


@pytest.mark.parametrize("salida, esperado", [
    ('{"terraform_version": "1.17.2"}', {"instalado": "1.17.2", "ok": True}),
    ('{"terraform_version": "1.17.10"}', {"instalado": "1.17.10", "ok": True}),   # ~> 1.17.2 admits later patches
    ('{"terraform_version": "1.17.1"}', {"instalado": "1.17.1", "ok": False}),
    ('{"terraform_version": "1.18.0"}', {"instalado": "1.18.0", "ok": False}),
    ('{"terraform_version": "2.17.2"}', {"instalado": "2.17.2", "ok": False}),
    ('{"terraform_version": "1.17.3-beta1"}', {"instalado": None, "ok": False}),
    ('{"terraform_version": 7}', {"instalado": None, "ok": False}),
    ("[]", {"instalado": None, "ok": False}), ("x", {"instalado": None, "ok": False}),
    (None, {"instalado": None, "ok": False}),
])
def test_terraform_admite_solo_el_parche_fijado_o_uno_posterior(salida, esperado):
    consultar, _ = _cli(**{"version_-json": salida})
    assert V22.terraform(consultar) == esperado


# ---------- the real runner of the command line tools ----------

def _ejecutable(carpeta: Path, cuerpo: str) -> str:
    ruta = carpeta / "herramienta"
    ruta.write_text(f"#!/bin/sh\n{cuerpo}\n", encoding="utf-8")
    ruta.chmod(0o755)
    return str(ruta)


def test_consultar_devuelve_la_salida_limpia_y_none_si_falla(tmp_path, capfd):
    assert V22.consultar([_ejecutable(tmp_path, "echo '  hola  '; echo persona@ejemplo.test >&2")]) == "hola"
    assert V22.consultar([_ejecutable(tmp_path, "echo parcial; exit 3")]) is None
    assert V22.consultar([str(tmp_path / "no-existe")]) is None
    assert capfd.readouterr() == ("", "")   # a tool's error text can name the account: it is never printed


def test_consultar_corta_una_herramienta_que_no_responde(tmp_path, monkeypatch):
    monkeypatch.setattr(V22, "ESPERA_S", 0.2)
    assert V22.consultar([_ejecutable(tmp_path, "exec sleep 5")]) is None


def test_consultar_no_pregunta_ni_habilita_apis(tmp_path):
    """gcloud offers to enable a missing API when it asks: a read-only check must not be able to accept."""
    guion = 'read x && echo entrada; echo "$CLOUDSDK_CORE_DISABLE_PROMPTS $CLOUDSDK_CORE_SHOULD_PROMPT_TO_ENABLE_API"'
    assert V22.consultar([_ejecutable(tmp_path, guion)]) == "1 false"


def test_ninguna_consulta_cambia_nada():
    consultar, pedidas = _cli()
    V22.google_cloud(consultar), V22.azure(consultar), V22.terraform(consultar)
    verbos = {"create", "delete", "enable", "disable", "update", "set", "add-iam-policy-binding", "apply", "login"}
    assert len(pedidas) == 10 and [o for o in pedidas if verbos & set(o)] == []


# ---------- readiness check: the report ----------

def _main(argv, capsys) -> tuple[int, dict]:
    rc = V22.main(argv)
    return rc, json.loads(capsys.readouterr().out)


def test_la_ayuda_dice_que_no_cuesta_ni_cambia_nada(capsys):
    with pytest.raises(SystemExit) as fin:
        V22.main(["--help"])
    ayuda = " ".join(capsys.readouterr().out.split())
    assert fin.value.code == 0 and "--ci" in ayuda
    assert "costs $0, changes nothing and prints no identifier" in ayuda and "uv run" not in ayuda


def test_modo_ci_sin_nube(capsys, monkeypatch):
    monkeypatch.setattr(V22, "consultar", lambda orden: pytest.fail(f"CI mode ran {orden[0]}"))
    rc, informe = _main(["--ci"], capsys)
    assert informe["modo"] == "ci" and not {"google_cloud", "azure", "terraform", "sesiones"} & set(informe)
    assert all(informe["traspaso"].values()), informe["traspaso"]
    assert all(informe["rutas_ci"].values()), informe["rutas_ci"]
    # The pins are only installed in CI and with `uv run --group semana22`; the rest must pass either way.
    assert informe["ok"] == all(p["ok"] for p in informe["paquetes_python"].values())
    assert rc == (0 if informe["ok"] else 1)


@pytest.mark.parametrize("cambios, listo", [
    ({}, True),
    ({"account_list": None, "version_-json": None, "billing_budgets": None}, True),   # reported, not required yet
    ({"auth_list": None}, False),
    ({"projects_describe": None}, False),
    ({"billing_projects": "{}"}, False),
    ({"billing_projects": None}, False),
    ({"services_list": "run.googleapis.com"}, False),
    ({"services_list": None}, False),
])
def test_modo_mac_exige_sesion_proyecto_facturacion_y_vertex(capsys, monkeypatch, cambios, listo):
    monkeypatch.setattr(V22, "consultar", _cli(**cambios)[0])
    monkeypatch.setattr(V22.S20V, "paquetes_python", lambda pines: {p: {"ok": True} for p in pines})
    monkeypatch.setattr(V22.S20V, "sintesis", lambda _: pytest.fail("week 22 does not synthesize the AWS stacks"))
    rc, informe = _main([], capsys)
    assert informe["modo"] == "mac" and {"google_cloud", "azure", "terraform"} <= set(informe)
    assert (rc, informe["ok"]) == ((0, True) if listo else (1, False))


def test_el_guion_corre_como_programa():
    """As CI and a person run it: a fresh interpreter, from the root, without this file's sys.path."""
    r = subprocess.run([sys.executable, "-B", str(S22 / "preparar" / "verificar_entorno.py"), "--ci"], cwd=RAIZ,
                       capture_output=True, text=True, timeout=120)
    assert json.loads(r.stdout)["modo"] == "ci", r.stderr
    assert r.returncode in (0, 1) and r.stderr == ""


# ---------- hygiene ----------

def test_semana22_sin_correos_ni_rutas_personales():
    assert S20T._datos_personales("semana-22", Path(__file__)) == []


def test_las_pruebas_ubican_el_arbol_sin_seguir_enlaces():
    """See week 20's test of the same name: mutator's worker tree is made of symlinks."""
    assert S20T._pruebas_que_siguen_enlaces(S22 / "tests") == []
