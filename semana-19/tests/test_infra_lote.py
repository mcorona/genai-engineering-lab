"""Week 20, activity 5 (ADR 0016): the batch job's role in semana19-eval, base without its interface endpoints, and the
LOTE=1 synth mode. Synthesis only, $0, no AWS calls."""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import pytest

S19 = Path(__file__).resolve().parents[1]
APP = S19 / "infra" / "cdk" / "app.py"
PERFILES = ["lab", "prod"]
HAIKU = "anthropic.claude-haiku-4-5-20251001-v1:0"


@lru_cache(maxsize=None)
def sintetizar(perfil: str, **entorno_extra: str) -> tuple[Path, dict[str, dict]]:
    salida = Path(tempfile.mkdtemp(prefix=f"s19-lote-{perfil}-"))
    entorno = {k: v for k, v in os.environ.items() if k not in ("COMPUTO", "LOTE", "SIN_ENDPOINTS_DE_INTERFAZ")}
    entorno.update({"PERFIL": perfil, "CDK_OUTDIR": str(salida), **entorno_extra})
    r = subprocess.run([sys.executable, str(APP)], env=entorno, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    plantillas = {p.name.removesuffix(".template.json"): json.loads(p.read_text(encoding="utf-8"))
                  for p in salida.glob("*.template.json")}
    return salida, plantillas


def lote(perfil: str) -> dict[str, dict]:
    return sintetizar(perfil, LOTE="1", SIN_ENDPOINTS_DE_INTERFAZ="1")[1]


def texto(x) -> str:
    return json.dumps(x, sort_keys=True)


def recursos(plantilla: dict, tipo: str) -> dict:
    return {k: r for k, r in plantilla["Resources"].items() if r["Type"] == tipo}


def rol_lote(perfil: str) -> dict:
    (rol,) = [r for k, r in recursos(lote(perfil)["semana19-eval"], "AWS::IAM::Role").items() if k.startswith("RolLote")]
    return rol


def declaraciones_lote(perfil: str) -> dict[str, dict]:
    eval_ = lote(perfil)["semana19-eval"]
    (lid,) = [k for k in recursos(eval_, "AWS::IAM::Role") if k.startswith("RolLote")]
    politicas = [r for r in recursos(eval_, "AWS::IAM::Policy").values() if lid in texto(r["Properties"]["Roles"])]
    return {st["Sid"]: st for p in politicas for st in p["Properties"]["PolicyDocument"]["Statement"]}


def acciones(st) -> set:
    return set(st["Action"] if isinstance(st["Action"], list) else [st["Action"]])


def destinos(st) -> list[str]:
    return [texto(r) for r in (st["Resource"] if isinstance(st["Resource"], list) else [st["Resource"]])]


# ---------------------------------------------------------------- the synth mode and the base

@pytest.mark.parametrize("perfil", PERFILES)
def test_lote_sintetiza_eval_sin_computo(perfil):
    assert {"semana19-control", "semana19-base", "semana19-ia", "semana19-eval"} <= set(lote(perfil))
    assert "semana19-computo" not in lote(perfil) and "semana19-gateway" not in lote(perfil)


@pytest.mark.parametrize("perfil", PERFILES)
def test_base_sin_endpoints_de_interfaz_conserva_el_gateway_de_s3_y_los_grupos(perfil):
    con = sintetizar(perfil)[1]["semana19-base"]
    sin = lote(perfil)["semana19-base"]
    tipos = lambda pl: sorted(r["Properties"]["VpcEndpointType"] for r in recursos(pl, "AWS::EC2::VPCEndpoint").values())
    assert tipos(con) == ["Gateway", "Interface", "Interface"]
    assert tipos(sin) == ["Gateway"]
    assert set(recursos(sin, "AWS::EC2::SecurityGroup")) == set(recursos(con, "AWS::EC2::SecurityGroup"))
    assert set(recursos(sin, "AWS::KMS::Key")) == set(recursos(con, "AWS::KMS::Key"))


# ---------------------------------------------------------------- the bucket prefix

@pytest.mark.parametrize("perfil", PERFILES)
def test_el_prefijo_del_lote_caduca_en_un_dia(perfil):
    (b,) = recursos(lote(perfil)["semana19-eval"], "AWS::S3::Bucket").values()
    reglas = {r["Id"]: r for r in b["Properties"]["LifecycleConfiguration"]["Rules"]}
    assert reglas["caduca-lote"]["Prefix"] == "lote/" and reglas["caduca-lote"]["ExpirationInDays"] == 1
    assert reglas["caducan"]["ExpirationInDays"] == 7          # the judge's rule is unchanged


# ---------------------------------------------------------------- the job's role

@pytest.mark.parametrize("perfil", PERFILES)
def test_el_rol_del_lote_lo_asume_bedrock_de_esta_cuenta_solo_para_trabajos_de_lote(perfil):
    rol = rol_lote(perfil)
    (confianza,) = rol["Properties"]["AssumeRolePolicyDocument"]["Statement"]
    assert confianza["Principal"] == {"Service": "bedrock.amazonaws.com"} and confianza["Action"] == "sts:AssumeRole"
    assert "AWS::AccountId" in texto(confianza["Condition"]["StringEquals"]["aws:SourceAccount"])
    assert texto(confianza["Condition"]["ArnLike"]["aws:SourceArn"]).endswith(':model-invocation-job/*"]]}')
    assert "semana19-limite" in texto(rol["Properties"]["PermissionsBoundary"])


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_rol_del_lote_solo_alcanza_el_bucket_la_llave_y_el_perfil(perfil):
    sts = declaraciones_lote(perfil)
    assert set(sts) == {"LeerEntradaDelLote", "EscribirSalidaDelLote", "ListarBucketDelLote", "LlaveDelLoteViaS3",
                        "ModeloDelLote"}
    # S3: read only the input file, write only under the output prefix, list only this bucket.
    assert acciones(sts["LeerEntradaDelLote"]) == {"s3:GetObject"}
    (entrada,) = destinos(sts["LeerEntradaDelLote"])
    assert "Juez" in entrada and entrada.endswith('/lote/entrada/registros.jsonl"]]}') and "*" not in entrada
    assert acciones(sts["EscribirSalidaDelLote"]) == {"s3:PutObject"}
    (salida,) = destinos(sts["EscribirSalidaDelLote"])
    assert "Juez" in salida and salida.endswith('/lote/salida/*"]]}')
    assert acciones(sts["ListarBucketDelLote"]) == {"s3:ListBucket"}
    (bucket,) = destinos(sts["ListarBucketDelLote"])
    assert "Juez" in bucket and "*" not in bucket and "AWS::AccountId" in texto(sts["ListarBucketDelLote"]["Condition"])
    # KMS: both actions the job needs (batch-iam-sr: without them it fails minutes later), only through S3.
    assert acciones(sts["LlaveDelLoteViaS3"]) == {"kms:Decrypt", "kms:GenerateDataKey"}
    (llave,) = destinos(sts["LlaveDelLoteViaS3"])
    assert "semana19-base" in llave
    assert sts["LlaveDelLoteViaS3"]["Condition"]["StringEquals"]["kms:ViaService"] == "s3.us-east-1.amazonaws.com"
    # Bedrock: the enrichment profile (imported from ia), its us. profile and the model in the 3 US Regions.
    assert acciones(sts["ModeloDelLote"]) == {"bedrock:InvokeModel"}
    d = destinos(sts["ModeloDelLote"])
    assert sum("ImportValue" in x and "semana19-ia:" in x and "PerfilEnriquecimiento" in x for x in d) == 1
    assert sum(x.endswith(f'inference-profile/us.{HAIKU}"]]}}') for x in d) == 1
    assert sorted(re.search(rf"bedrock:([a-z0-9-]+)::foundation-model/{re.escape(HAIKU)}", x).group(1)
                  for x in d if "foundation-model" in x) == ["us-east-1", "us-east-2", "us-west-2"]
    assert len(d) == 5 and all("nova" not in x for x in d)


@pytest.mark.parametrize("perfil", PERFILES)
def test_lo_que_pide_el_rol_del_lote_cabe_en_el_limite(perfil):
    control = lote(perfil)["semana19-control"]
    (limite,) = [r for r in recursos(control, "AWS::IAM::ManagedPolicy").values()
                 if r["Properties"].get("ManagedPolicyName") == "semana19-limite"]
    del_limite = set()
    for st in limite["Properties"]["PolicyDocument"]["Statement"]:
        for a in acciones(st):
            del_limite |= {a} if "*" not in a else set()
            if a.endswith("*"):
                del_limite.add(a)
    pedidas = set().union(*(acciones(st) for st in declaraciones_lote(perfil).values()))
    cubiertas = {a for a in pedidas if a in del_limite or any(x.endswith("*") and a.startswith(x[:-1]) for x in del_limite)}
    assert cubiertas == pedidas, sorted(pedidas - cubiertas)


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_stack_da_lo_que_lee_correr(perfil):
    assert {"BucketJuez", "ArnRolJuez", "ArnLlave", "ArnRolLote"} <= set(lote(perfil)["semana19-eval"]["Outputs"])
    assert "ArnPerfilEnriquecimiento" in lote(perfil)["semana19-ia"]["Outputs"]


# ---------------------------------------------------------------- cdk-nag

@pytest.mark.parametrize("perfil", PERFILES)
def test_cdk_nag_sin_hallazgos_en_los_stacks_del_lote(perfil):
    salida, _ = sintetizar(perfil, LOTE="1", SIN_ENDPOINTS_DE_INTERFAZ="1")
    for pila in ("semana19-base", "semana19-ia", "semana19-eval"):
        informe = list(csv.DictReader((salida / f"AwsSolutions--{pila}-NagReport.csv").open(encoding="utf-8")))
        assert [r for r in informe if r["Compliance"] == "Non-Compliant"] == [], pila


@pytest.mark.parametrize("perfil", PERFILES)
def test_el_rol_del_lote_suprime_solo_iam5_del_prefijo_de_salida(perfil):
    """One suppression on the role, for one reason: Bedrock writes under lote/salida/<job id>/, unknown beforehand."""
    rol = rol_lote(perfil)
    eval_ = lote(perfil)["semana19-eval"]
    (lid,) = [k for k in recursos(eval_, "AWS::IAM::Role") if k.startswith("RolLote")]
    supresiones = []
    for k, r in eval_["Resources"].items():
        if k.startswith(lid):
            supresiones += (r.get("Metadata", {}).get("cdk_nag", {}) or {}).get("rules_to_suppress", [])
    assert rol is not None
    assert {s["id"] for s in supresiones} == {"AwsSolutions-IAM5"}
    assert all("EscribirSalidaDelLote" in s["reason"] and "LeerEntradaDelLote" not in s["reason"] for s in supresiones)


# ---------------------------------------------------------------- deploy and teardown scripts (fakes, no AWS)

SCRIPTS = S19 / "infra"


def _desplegar_lote(tmp_path: Path, *, computo_existe: bool) -> tuple[subprocess.CompletedProcess, list[str]]:
    bin_dir, marcas = tmp_path / "bin", tmp_path / "marcas"
    bin_dir.mkdir()
    falla_computo = 'if [[ "$*" == *semana19-computo* ]]; then exit 254; fi\n' if not computo_existe else ""
    (bin_dir / "aws").write_text(f'#!/usr/bin/env bash\necho "aws $*" >> "{marcas}"\n{falla_computo}echo falso\nexit 0\n',
                                 encoding="utf-8")
    (bin_dir / "cdk").write_text(f'#!/usr/bin/env bash\necho "cdk LOTE=$LOTE SIN=$SIN_ENDPOINTS_DE_INTERFAZ $*" >> "{marcas}"\n'
                                 'exit 0\n', encoding="utf-8")
    for f in bin_dir.iterdir():
        f.chmod(0o755)
    entorno = {k: v for k, v in os.environ.items() if k not in ("RUTEO", "CACHE_PROMPT", "LOTE", "COMPUTO")}
    entorno.update({"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "S19_PYTHON": sys.executable,
                    "TMPDIR": str(tmp_path), "ALERTA_EMAIL": "alertas" + chr(64) + "ejemplo.invalid"})
    registro = S19 / "resultados" / "tiempos_despliegue.jsonl"
    antes = registro.read_bytes() if registro.exists() else None
    try:
        r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh"), "--solo-lote", "--si"], env=entorno,
                           capture_output=True, text=True)
    finally:
        if antes is None:
            registro.unlink(missing_ok=True)
        else:
            registro.write_bytes(antes)
    return r, (marcas.read_text().splitlines() if marcas.exists() else [])


def test_solo_lote_despliega_control_bootstrap_base_ia_y_eval_y_nada_mas(tmp_path):
    r, llamadas = _desplegar_lote(tmp_path, computo_existe=False)
    assert r.returncode == 0, r.stderr[-800:]
    despliegues = [l.split(" deploy ")[1].split()[0] for l in llamadas if l.startswith("cdk") and " deploy " in l]
    assert despliegues == ["semana19-base", "semana19-ia", "semana19-eval"]
    assert all("LOTE=1 SIN=1" in l for l in llamadas if l.startswith("cdk") and " deploy " in l)
    assert any("cloudformation deploy --stack-name semana19-control" in l for l in llamadas)
    assert not any("lambda invoke" in l or "start-ingestion-job" in l or "semana19-datos" in l.split(" deploy ")[-1][:20]
                   for l in llamadas if l.startswith("cdk") or "lambda" in l or "ingestion" in l)


def test_solo_lote_se_niega_si_computo_esta_desplegado(tmp_path):
    r, llamadas = _desplegar_lote(tmp_path, computo_existe=True)
    assert r.returncode == 2 and "semana19-computo" in r.stderr
    assert not any(l.startswith("cdk") and " deploy " in l for l in llamadas)


def test_solo_lote_y_solo_control_no_se_combinan(tmp_path):
    r = subprocess.run(["bash", str(SCRIPTS / "desplegar.sh"), "--solo-lote", "--solo-control"], capture_output=True,
                       text=True, env={**os.environ, "S19_PYTHON": sys.executable})
    assert r.returncode == 2


def test_lote_con_computo_en_el_entorno_no_sintetiza_computo(tmp_path):
    _, plantillas = sintetizar("lab", LOTE="1", SIN_ENDPOINTS_DE_INTERFAZ="1", COMPUTO="1")
    assert "semana19-eval" in plantillas and "semana19-computo" not in plantillas


def _modulo(nombre: str, ruta: Path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_el_inventario_cuenta_los_trabajos_de_lote_sin_terminar():
    inv = _modulo("inv_lote", SCRIPTS / "inventario.py")
    assert "trabajos_lote_sin_terminar" in inv.categorias(None, "us-east-1")
    assert "trabajos_lote_sin_terminar" not in inv.permitidos(True)       # a running job makes "quedan" not "nada"
    assert inv.permitidos(False)["trabajos_lote_terminados"] is None      # an ended job is a record, with no delete API

    class Bedrock:
        def get_paginator(self, nombre):
            assert nombre == "list_model_invocation_jobs"
            return self

        def paginate(self, nameContains):
            assert nameContains == "semana19-lote"
            return [{"invocationJobSummaries": [{"jobName": "semana19-lote-1", "status": "InProgress"},
                                                {"jobName": "semana19-lote-2", "status": "Completed"},
                                                {"jobName": "otro-semana19-lote", "status": "InProgress"}]}]

    assert inv.trabajos_de_lote(Bedrock()) == {"sin_terminar": ["semana19-lote-1"], "terminados": ["semana19-lote-2"]}


def test_vaciar_eval_detiene_los_trabajos_de_lote_sin_terminar():
    v = _modulo("vaciar_eval_lote", SCRIPTS / "vaciar_eval.py")

    class Bedrock:
        def __init__(self):
            self.detenidos = []

        def get_paginator(self, nombre):
            return self

        def paginate(self, nameContains):
            return [{"invocationJobSummaries": [
                {"jobArn": "a1", "jobName": "semana19-lote-1", "status": "Scheduled"},
                {"jobArn": "a2", "jobName": "semana19-lote-2", "status": "Completed"},
                {"jobArn": "a3", "jobName": "semana19-lote-3", "status": "Stopping"}]}]

        def stop_model_invocation_job(self, jobIdentifier):
            self.detenidos.append(jobIdentifier)

    b = Bedrock()
    assert v.detener_lotes(b, si=False) == {"sin_terminar": 2, "detenidos": 0} and b.detenidos == []
    assert v.detener_lotes(b, si=True) == {"sin_terminar": 2, "detenidos": 1} and b.detenidos == ["a1"]
