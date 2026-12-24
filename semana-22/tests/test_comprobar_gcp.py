"""Week 22, activity 5: the read-only checks of a live deployment, offline ($0, gcloud replaced by a double)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))
from comun.cargar import cargar  # noqa: E402

C = cargar("comprobar_s22", RAIZ / "semana-22" / "infra" / "comprobar.py")
PROYECTO, NUMERO, CUENTA = "lab-prueba-01", "123456789012", "0A0A0A-1B1B1B-2C2C2C"
CORREO = f"semana22-api@{PROYECTO}.iam.gserviceaccount.com"
COMPUTO = "@".join((f"{NUMERO}-compute", "developer.gserviceaccount.com"))
INVOCA = {"api": "gateway", "worker": "tareas", "herramientas": "worker"}


def _servicio(nombre: str) -> dict:
    return {"metadata": {"annotations": {"run.googleapis.com/ingress": "internal" if nombre == "worker" else "all"}},
            "spec": {"template": {"spec": {
                "serviceAccountName": CORREO.replace("-api", f"-{nombre}"),
                "containers": [{"image": f"us-central1-docker.pkg.dev/{PROYECTO}/semana22/{nombre}@sha256:{'a' * 64}"}]}}},
            "status": {"conditions": [{"type": "Ready", "status": "True"}, {"type": "RoutesReady", "status": "True"}]}}


def _invocan(*miembros: str) -> dict:
    return {"bindings": [{"role": "roles/run.invoker", "members": list(miembros)}]}


BUENO = {
    **{f"run services describe semana22-{n}": _servicio(n) for n in INVOCA},
    **{f"run services get-iam-policy semana22-{n}": _invocan(f"serviceAccount:{CORREO.replace('-api', '-' + quien)}")
       for n, quien in INVOCA.items()},
    "config get-value project": PROYECTO,
    "projects describe": NUMERO,
    "sql instances describe": {
        "settings": {"ipConfiguration": {"ipv4Enabled": False, "sslMode": "TRUSTED_CLIENT_CERTIFICATE_REQUIRED",
                                         "pscConfig": {"pscEnabled": True}},
                     "databaseFlags": [{"name": "cloudsql.iam_authentication", "value": "on"}]},
        "diskEncryptionConfiguration": {"kmsKeyName": f"projects/{PROYECTO}/locations/x/keyRings/r/cryptoKeys/semana22"}},
    "iam service-accounts list": [CORREO, CORREO.replace("-api", "-operador"), CORREO.replace("-api", "-cargador"), COMPUTO, f"ais-gemini-key-1@{NUMERO}.iam.gserviceaccount.com"],
    "iam service-accounts keys list": [],
    "projects get-iam-policy": {"bindings": [{"role": "roles/datastore.user", "members": [f"serviceAccount:{CORREO}"]}]},
    "billing budgets list": [{"displayName": "otro"}, {
        "displayName": "semana22", "amount": {"specifiedAmount": {"currencyCode": "MXN", "units": "200"}},
        "budgetFilter": {"projects": [f"projects/{NUMERO}"]},
        "thresholdRules": [{"thresholdPercent": 0.5}, {"thresholdPercent": 0.9}, {"thresholdPercent": 1.0},
                           {"thresholdPercent": 1.0, "spendBasis": "FORECASTED_SPEND"}]}],
    "run jobs executions list": [{"metadata": {"name": "semana22-cargador-abc12"}, "status": {"succeededCount": 1}}],
    "logging read": [{"jsonPayload": {"cargador": {"ok": True, "filas": {"suppliers": 12}}}}],
}


def _informe(cambios=None):
    respuestas, pedidas = {**copy.deepcopy(BUENO), **(cambios or {})}, []

    def consultar(orden):
        pedidas.append(orden)
        texto = " ".join(orden[1:])
        valor = respuestas[max((k for k in respuestas if texto.startswith(k)), key=len)]
        if valor is None or (isinstance(valor, list) and all(isinstance(x, str) for x in valor)):
            return valor
        return [valor if isinstance(valor, str) else json.dumps(valor)]
    return C.comprobar(consultar, PROYECTO, CUENTA), pedidas


def _con(clave, cambio):
    valor = copy.deepcopy(BUENO[clave])
    cambio(valor)
    return {clave: valor}


def test_un_despliegue_correcto_pasa_y_su_informe_no_lleva_identificadores():
    informe, pedidas = _informe()
    assert informe["ok"] is True, informe
    assert set(informe["comprobaciones"]) == {"base_de_datos", "llaves_de_cuentas", "cuenta_de_computo", "presupuesto",
                                              "cargador", "servicios"}
    assert informe["comprobaciones"]["cargador"]["informe"]["filas"] == {"suppliers": 12}
    texto = json.dumps(informe)
    assert PROYECTO not in texto and NUMERO not in texto and CUENTA not in texto
    assert not [o for o in pedidas if any("ais-gemini" in x for x in o)]       # not this lab's accounts: not touched
    assert all({"list", "describe", "get-iam-policy", "read", "get-value"} & set(o) for o in pedidas)      # it only reads


def test_bastan_las_cuentas_que_todo_despliegue_tiene():
    cuentas = [c for c in BUENO["iam service-accounts list"] if "operador" in c or "cargador" in c]
    informe, _ = _informe({"iam service-accounts list": cuentas})
    assert informe["comprobaciones"]["llaves_de_cuentas"] == {"ok": True, "cuentas_revisadas": 2, "llaves": 0}


def _sql(cambio):
    return _con("sql instances describe", cambio)


def _run(nombre, cambio):
    return _con(f"run services describe semana22-{nombre}", cambio)


def _presupuesto(cambio):
    return _con("billing budgets list", lambda v: cambio(v[1]))


@pytest.mark.parametrize("categoria, cambios", [
    ("base_de_datos", _sql(lambda v: v["settings"]["ipConfiguration"].update(ipv4Enabled=True))),
    ("base_de_datos", _sql(lambda v: v["settings"]["ipConfiguration"].pop("ipv4Enabled"))),
    ("base_de_datos", _sql(lambda v: v.update(ipAddresses=[{"type": "PRIMARY", "ipAddress": "34.0.0.1"}]))),
    ("base_de_datos", _sql(lambda v: v["settings"]["ipConfiguration"].update(sslMode="ENCRYPTED_ONLY"))),
    ("base_de_datos", _sql(lambda v: v["settings"]["ipConfiguration"].pop("pscConfig"))),
    ("base_de_datos", _sql(lambda v: v.pop("diskEncryptionConfiguration"))),
    ("base_de_datos", _sql(lambda v: v["settings"].pop("databaseFlags"))),
    ("llaves_de_cuentas", {"iam service-accounts keys list": ["una-llave"]}),
    ("cuenta_de_computo", {"projects get-iam-policy": {"bindings": [
        {"role": "roles/editor", "members": [f"serviceAccount:{COMPUTO}"]}]}}),
    ("presupuesto", {"billing budgets list": [{"displayName": "otro"}]}),
    ("presupuesto", _presupuesto(lambda b: b["budgetFilter"].pop("projects"))),
    ("presupuesto", _presupuesto(lambda b: b["budgetFilter"]["projects"].append("projects/999999999999"))),
    ("presupuesto", _presupuesto(lambda b: b["thresholdRules"].pop())),
    ("cargador", {"logging read": [{"jsonPayload": {"cargador": {"ok": False}}}]}),
    ("cargador", {"logging read": []}),
    ("cargador", {"run jobs executions list": []}),
    ("cargador", {"run jobs executions list": [{"metadata": {"name": "semana22-cargador-abc12"}, "status": {"failedCount": 1}}]}),
    ("servicios", {"run services get-iam-policy semana22-api": _invocan("allUsers")}),
    ("servicios", {"run services get-iam-policy semana22-herramientas": _invocan(
        f"serviceAccount:{CORREO.replace('-api', '-worker')}", "allAuthenticatedUsers")}),
    ("servicios", {"run services get-iam-policy semana22-worker": _invocan(f"serviceAccount:{CORREO}")}),
    ("servicios", {"run services get-iam-policy semana22-worker": {}}),
    ("servicios", {"run services get-iam-policy semana22-api": {"bindings": [
        *BUENO["run services get-iam-policy semana22-api"]["bindings"], {"role": "roles/run.admin", "members": ["allUsers"]}]}}),
    ("servicios", _run("worker", lambda v: v["metadata"]["annotations"].update({"run.googleapis.com/ingress": "all"}))),
    ("servicios", _run("worker", lambda v: v["metadata"].pop("annotations"))),
    ("servicios", _run("api", lambda v: v["spec"]["template"]["spec"].update(serviceAccountName=COMPUTO))),
    ("servicios", _run("api", lambda v: v["spec"]["template"]["spec"]["containers"][0].update(image="x/api:latest"))),
    ("servicios", _run("herramientas", lambda v: v["status"]["conditions"][0].update(status="False"))),
    ("servicios", _run("herramientas", lambda v: v.pop("status"))),
    ("llaves_de_cuentas", {"iam service-accounts list": []}),
    ("llaves_de_cuentas", {"iam service-accounts list": [COMPUTO]}),
])
def test_cada_defecto_hace_fallar_su_comprobacion_y_solo_esa(categoria, cambios):
    informe, _ = _informe(cambios)
    assert informe["ok"] is False
    assert [c for c, r in informe["comprobaciones"].items() if not r["ok"]] == [categoria]


@pytest.mark.parametrize("clave, categoria", [
    ("sql instances describe", "base_de_datos"), ("iam service-accounts keys list", "llaves_de_cuentas"),
    ("iam service-accounts list", "llaves_de_cuentas"), ("projects get-iam-policy", "cuenta_de_computo"),
    ("run services describe semana22-worker", "servicios"), ("run services get-iam-policy semana22-api", "servicios"),
    ("billing budgets list", "presupuesto"), ("logging read", "cargador"), ("run jobs executions list", "cargador")])
def test_lo_que_no_se_pudo_leer_no_pasa(clave, categoria):
    informe, _ = _informe({clave: None})
    assert informe["ok"] is False and informe["comprobaciones"][categoria] == {"ok": False, "medido": False}


def test_el_informe_del_cargador_es_el_de_su_ultima_ejecucion():
    """The report of an earlier session of the same day must not pass for this one's."""
    _, pedidas = _informe()
    [lista], [registro] = ([o for o in pedidas if clave in " ".join(o)] for clave in ("executions list", "logging read"))
    assert "--sort-by=~metadata.creationTimestamp" in lista and "--limit=1" in lista
    assert 'labels."run.googleapis.com/execution_name"="semana22-cargador-abc12"' in registro[3]


def test_main_necesita_proyecto_y_su_codigo_dice_si_paso(monkeypatch, capsys):
    monkeypatch.setattr(C.INV, "consultar", lambda orden: None)
    assert C.main(["--cuenta-facturacion", CUENTA]) == 1 and "no active" in capsys.readouterr().err
    monkeypatch.setattr(C.INV, "proyecto_activo", lambda consultar: PROYECTO)
    for ok, codigo in ((True, 0), (False, 1)):
        monkeypatch.setattr(C, "comprobar", lambda *a, ok=ok: {"ok": ok})
        assert C.main(["--cuenta-facturacion", CUENTA]) == codigo
        assert json.loads(capsys.readouterr().out) == {"ok": ok}
