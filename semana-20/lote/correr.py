"""Week 20, activity 5, step 4 (ADR 0016): the batch inference job over the 101 records.

What it does with --si, under Manuel's admin profile:
1. checks the caps before anything is created: the record count (MINIMO..TOPE_REGISTROS) and the upper bound of the
   tokens and USD at the batch price, plus what this script's own files already record (earlier jobs' manifests);
2. uploads resultados/lote/entrada.jsonl to s3://<semana19-eval bucket>/lote/entrada/registros.jsonl (SSE-KMS, the
   base key), the one object the job's role may read;
3. creates the job: Converse format, the application inference profile semana19-enriquecimiento, the role RolLote,
   output under lote/salida/ encrypted with the base key, timeout 24 h, tags proyecto and componente. If the create is
   refused with a ValidationException about the model, it is created once more with the us. profile (ADR 0016 §4);
4. waits with spaced polls (every 60 s for the first 10 minutes, then every 300 s), at most until the job's timeout
   plus one hour: never an endless loop. Each state change goes to estados.jsonl with its time;
5. downloads the output JSONL and manifest.json.out, then deletes the job's objects under lote/;
6. joins the output to the records by recordId (salida.py) and writes the summary: records, failures, tokens.

    .venv/bin/python semana-20/lote/correr.py                                    simulation: plan and caps, no AWS
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/lote/correr.py --si       submit, wait, download (Manuel)
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/lote/correr.py --esperar  resume the wait for the last job
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

S20 = Path(__file__).resolve().parents[1]
RAIZ = S20.parent
DIRECTORIO = S20 / "resultados" / "lote" / "batch"
REGION = "us-east-1"
ENTRADA_S3 = "lote/entrada/registros.jsonl"   # app.py ENTRADA_LOTE: the role reads this object only
SALIDA_S3 = "lote/salida/"                    # app.py SALIDA_LOTE
PERFIL_DE_SISTEMA = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
TOPE_REGISTROS = 110
TOPE_USD = 0.27        # the batch bound, 0.262216 USD (costo.estimar), rounded up; Manuel's OK in step 3
TOPE_TOKENS = 200_000  # the bound is 193,957 tokens (123,257 in, 70,700 out)
TIMEOUT_H = 24
TERMINALES = {"Completed", "PartiallyCompleted", "Failed", "Stopped", "Expired"}
ETIQUETAS = [{"key": "proyecto", "value": "semana19"}, {"key": "componente", "value": "enriquecimiento"}]


if str(RAIZ / "semana-19") not in sys.path:
    sys.path.append(str(RAIZ / "semana-19"))   # last, for comun (shared): never ahead of what is already there
from comun.cargar import cargar  # noqa: E402

C = cargar("lote_construir", S20 / "lote" / "construir.py", registrar=True)
S = cargar("lote_salida", S20 / "lote" / "salida.py", registrar=True)
costo = cargar("lote_costo", S20 / "lote" / "costo.py", registrar=True)


# ---------------------------------------------------------------- the caps

def gastado(directorio: Path = DIRECTORIO) -> dict:
    """What this script's own files record: every earlier job's manifest, at the batch price."""
    te = ts = 0
    for m in sorted(directorio.glob("*/manifest.json.out")):
        man = S.manifest(m.read_text(encoding="utf-8"))
        te, ts = te + man["tokens_entrada"], ts + man["tokens_salida"]
    return {"usd": costo.usd("lote", te, ts), "tokens": te + ts}


def revisar(registros: list[dict], directorio: Path = DIRECTORIO) -> list[str]:
    motivos = []
    if not C.MINIMO_REGISTROS <= len(registros) <= TOPE_REGISTROS:
        motivos.append(f"{len(registros)} records outside {C.MINIMO_REGISTROS}..{TOPE_REGISTROS}")
    return motivos + costo.dentro_del_tope(gastado(directorio), costo.estimar(registros, "lote"),
                                           tope_usd=TOPE_USD, tope_tokens=TOPE_TOKENS)


# ---------------------------------------------------------------- the job

def nombre_del_trabajo(ahora: float) -> str:
    return time.strftime("semana19-lote-%Y%m%d-%H%M%S", time.gmtime(ahora))


def solicitud(nombre: str, *, modelo: str, rol: str, bucket: str, llave: str) -> dict:
    return {"jobName": nombre, "roleArn": rol, "modelId": modelo, "modelInvocationType": "Converse",
            "inputDataConfig": {"s3InputDataConfig": {"s3Uri": f"s3://{bucket}/{ENTRADA_S3}", "s3InputFormat": "JSONL"}},
            "outputDataConfig": {"s3OutputDataConfig": {"s3Uri": f"s3://{bucket}/{SALIDA_S3}", "s3EncryptionKeyId": llave}},
            "timeoutDurationInHours": TIMEOUT_H, "tags": ETIQUETAS}


def _rechazo_del_modelo(error: Exception) -> bool:
    e = getattr(error, "response", {}).get("Error", {})
    texto = e.get("Message", "").lower()
    return e.get("Code") == "ValidationException" and any(p in texto for p in ("model", "inference profile", "modelid"))


def crear(bedrock, nombre: str, *, perfil: str, rol: str, bucket: str, llave: str) -> dict:
    """The job's ARN and the model it runs on; one fallback to the us. profile if the application profile is refused."""
    try:
        r = bedrock.create_model_invocation_job(**solicitud(nombre, modelo=perfil, rol=rol, bucket=bucket, llave=llave))
        return {"arn": r["jobArn"], "modelo": "perfil_de_aplicacion", "rechazo": None}
    except Exception as e:  # noqa: BLE001 - only the model refusal falls back; anything else stops the run
        if not _rechazo_del_modelo(e):
            raise
        rechazo = str(e)[:500]
    r = bedrock.create_model_invocation_job(**solicitud(nombre, modelo=PERFIL_DE_SISTEMA, rol=rol, bucket=bucket,
                                                        llave=llave))
    return {"arn": r["jobArn"], "modelo": "perfil_de_sistema", "rechazo": rechazo}


def intervalo(transcurrido_s: float) -> int:
    return 60 if transcurrido_s < 600 else 300


def esperar(bedrock, arn: str, *, anotar, dormir=time.sleep, reloj=time.time, maximo_s=(TIMEOUT_H + 1) * 3600) -> dict:
    """Polls until a terminal state or maximo_s; each change of state is passed to anotar(time, status, job)."""
    inicio, previo = reloj(), None
    while True:
        j = bedrock.get_model_invocation_job(jobIdentifier=arn)
        if j["status"] != previo:
            anotar(reloj(), j["status"], j)
            previo = j["status"]
        if j["status"] in TERMINALES:
            return j
        transcurrido = reloj() - inicio
        if transcurrido > maximo_s:
            return {**j, "status": "SinTerminar"}
        dormir(intervalo(transcurrido))


def resumen(registros: list[dict], lineas: list[dict], manifest: dict | None, *, trabajo: dict) -> dict:
    u = S.unir(registros, lineas)
    te = sum(x["tokens_entrada"] for x in u["resultados"])
    ts = sum(x["tokens_salida"] for x in u["resultados"])
    return {**trabajo, "registros": len(registros), "lineas_de_salida": len(lineas), "fallas": u["fallas"],
            "fallas_por_motivo": _contar(x["falla"]["motivo"] for x in u["resultados"] if x["falla"]),
            "ajenos": u["ajenos"], "tokens_entrada": te, "tokens_salida": ts, "manifest": manifest,
            "usd_por_tokens": round(costo.usd("lote", te, ts), 6)}


def _contar(motivos) -> dict:
    c = {}
    for m in motivos:
        c[m] = c.get(m, 0) + 1
    return c


class AwsLote:  # pragma: no cover - live only
    def __init__(self, perfil: str):
        import boto3
        self.s = boto3.Session(profile_name=perfil, region_name=REGION)
        self.cuenta = self.s.client("sts").get_caller_identity()["Account"]
        cfn = self.s.client("cloudformation")
        ev = {o["OutputKey"]: o["OutputValue"] for o in cfn.describe_stacks(StackName="semana19-eval")["Stacks"][0]["Outputs"]}
        ia = {o["OutputKey"]: o["OutputValue"] for o in cfn.describe_stacks(StackName="semana19-ia")["Stacks"][0]["Outputs"]}
        self.bucket, self.rol, self.llave = ev["BucketJuez"], ev["ArnRolLote"], ev["ArnLlave"]
        self.perfil = ia["ArnPerfilEnriquecimiento"]
        self.s3, self.bedrock = self.s.client("s3"), self.s.client("bedrock")

    def subir(self, cuerpo: str):
        self.s3.put_object(Bucket=self.bucket, Key=ENTRADA_S3, Body=cuerpo.encode("utf-8"), ServerSideEncryption="aws:kms",
                           SSEKMSKeyId=self.llave, ContentType="application/jsonl")

    def _claves(self) -> list[str]:
        return [o["Key"] for p in self.s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix="lote/")
                for o in p.get("Contents", [])]

    def descargar(self, destino: Path) -> list[str]:
        destino.mkdir(parents=True, exist_ok=True)
        bajadas = []
        for k in self._claves():
            if k.startswith(SALIDA_S3) and (k.endswith(".jsonl.out") or k.endswith("manifest.json.out")):
                cuerpo = self.s3.get_object(Bucket=self.bucket, Key=k)["Body"].read().decode("utf-8")
                (destino / Path(k).name).write_text(S.sin_forma_de_correo(cuerpo), encoding="utf-8")
                bajadas.append(k)
        return bajadas

    def borrar(self) -> int:
        claves = self._claves()
        for i in range(0, len(claves), 1000):
            self.s3.delete_objects(Bucket=self.bucket, Delete={"Objects": [{"Key": k} for k in claves[i:i + 1000]]})
        return len(claves)


def _escribir_json(ruta: Path, valor, cuentas) -> None:
    sys.path.insert(0, str(RAIZ / "semana-19"))
    from comun.redaccion import redactar
    ruta.write_text(json.dumps(redactar(valor, cuentas), ensure_ascii=False, indent=2, sort_keys=True, default=str) + "\n",
                    encoding="utf-8")


def _ultimo() -> Path | None:
    previos = sorted(p for p in DIRECTORIO.glob("semana19-lote-*") if (p / "trabajo.json").exists())
    return previos[-1] if previos else None


def main(argv=None) -> int:  # pragma: no cover - the CLI around the tested functions
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    ap.add_argument("--esperar", "--wait", action="store_true", help="resume the wait for the last job created")
    a = ap.parse_args(argv)
    registros = C.cargar()
    texto = C.jsonl(registros)
    motivos = revisar(registros)
    print(json.dumps({"registros": len(registros), "bytes": len(texto.encode("utf-8")),
                      "estimacion": costo.estimar(registros, "lote"), "gastado": gastado(), "tope_usd": TOPE_USD,
                      "tope_tokens": TOPE_TOKENS, "tope_registros": TOPE_REGISTROS, "fuera_del_tope": motivos},
                     ensure_ascii=False, indent=2))
    if not (a.si or a.esperar):
        print("Simulation: no AWS calls were made. Add --si (--yes) to act.")
        return 0
    aws = AwsLote(os.environ.get("S19_PERFIL", "manuel-admin"))
    if a.esperar:
        carpeta = _ultimo()
        if carpeta is None:
            raise SystemExit("no earlier job to wait for")
        trabajo = json.loads((carpeta / "trabajo.json").read_text(encoding="utf-8"))
        (j,) = aws.bedrock.list_model_invocation_jobs(nameContains=carpeta.name)["invocationJobSummaries"]
        return terminar(aws, registros, carpeta, trabajo, j["jobArn"])
    if motivos:
        print("outside the caps: the job is not created")
        return 1
    nombre = nombre_del_trabajo(time.time())
    carpeta = DIRECTORIO / nombre
    carpeta.mkdir(parents=True, exist_ok=True)
    aws.subir(texto)
    enviado = time.time()
    try:
        creado = crear(aws.bedrock, nombre, perfil=aws.perfil, rol=aws.rol, bucket=aws.bucket, llave=aws.llave)
    except Exception:
        print("the job was not created; objects deleted under lote/:", aws.borrar())
        raise
    trabajo = {"trabajo": nombre, "enviado": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(enviado)),
               "enviado_epoch": round(enviado), **creado}
    _escribir_json(carpeta / "trabajo.json", trabajo, [aws.cuenta])
    return terminar(aws, registros, carpeta, trabajo, creado["arn"])


def terminar(aws, registros: list[dict], carpeta: Path, trabajo: dict, arn: str) -> int:  # pragma: no cover - live only
    enviado = trabajo["enviado_epoch"]
    estados = carpeta / "estados.jsonl"

    def anotar(t, estado, j):
        fila = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)), "segundos": round(t - enviado), "estado": estado,
                "mensaje": j.get("message")}
        with estados.open("a", encoding="utf-8") as f:
            f.write(json.dumps(fila, ensure_ascii=False) + "\n")
        print(fila)

    final = esperar(aws.bedrock, arn, anotar=anotar)
    bajadas = aws.descargar(carpeta) if final["status"] in ("Completed", "PartiallyCompleted") else []
    lineas = [json.loads(l) for p in sorted(carpeta.glob("*.jsonl.out"))
              for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    man = carpeta / "manifest.json.out"
    res = resumen(registros, lineas, S.manifest(man.read_text(encoding="utf-8")) if man.exists() else None,
                  trabajo={**trabajo, "estado": final["status"], "segundos_hasta_terminal": round(time.time() - enviado),
                           "descargados": bajadas})
    _escribir_json(carpeta / "resumen.json", res, [aws.cuenta])
    if final["status"] in TERMINALES:
        print("objects deleted under lote/:", aws.borrar())
    print(json.dumps({k: res[k] for k in ("estado", "registros", "fallas", "tokens_entrada", "tokens_salida")}, indent=2))
    return 0 if final["status"] == "Completed" and res["fallas"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
