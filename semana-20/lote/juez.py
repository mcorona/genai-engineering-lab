"""Week 20, activity 5, step 5 (ADR 0016): the week 19 judge over a sample of the answers.

The same mechanism as week 19's activity 8 (semana-19/eval/juez_bedrock.py): a Bedrock model evaluation job that only
judges answers that already exist (bring your own inference responses), with Amazon Nova Pro as the judge, a model
different from the one that answered (Claude Haiku 4.5). It runs with the role and bucket of the stack semana19-eval.

- Metrics: Builtin.Faithfulness (does the answer invent anything the facts in the prompt do not support? no
  deterministic rule can tell) and Builtin.Correctness (against the audit's meaning, the reference).
- Sample, 30 records (TAMANO_MUESTRA): every record that fails the deterministic check, every answer with confidence
  "baja", and the rest drawn at random with seed 42. Why 30: if the judge finds no unfaithful answer, the rule of three
  bounds the true rate below 10% at 95%; judging all 101 would cost about 3.4 times as much.
- The judged response is the answer's JSON without its code fence (the fence is step 5's format finding, not the
  judge's).
- Cap over this script's own file (resultados/lote/juez.json): the bound (characters / 2.0, 1,500 tokens of the
  judge's own instructions and 1,000 of output per metric and record, at Nova Pro's price) plus what an earlier run
  recorded must stay within TOPE_USD, or no job is created. Expected figure: characters / 3.64, the ratio the
  on-demand run measured on these prompts, and 400 output tokens.

    .venv/bin/python semana-20/lote/juez.py                                 simulation: the sample and the estimate
    S19_PERFIL=manuel-admin .venv/bin/python semana-20/lote/juez.py --si    upload, create, wait, download (Manuel)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import random
import sys
import time
from pathlib import Path

LOTE = Path(__file__).resolve().parent
S20 = LOTE.parent
RAIZ = S20.parent
SALIDA = S20 / "resultados" / "lote" / "juez.json"
S19 = RAIZ / "semana-19"
if str(S19) not in sys.path:
    sys.path.insert(0, str(S19))

TAMANO_MUESTRA = 30
SEMILLA = 42
METRICAS = ("Builtin.Faithfulness", "Builtin.Correctness")
ID_RESPUESTAS = "semana20-enriquecimiento"
TOPE_USD = 0.34                   # the bound is 0.333 USD for the 30 records; Manuel's OK on 2026-11-30
CARACTERES_POR_TOKEN = {"esperado": 3.64, "cota": 2.0}
SALIDA_POR_METRICA = {"esperado": 400, "cota": 1_000}


def _cargar(nombre: str, ruta: Path):
    if nombre in sys.modules:
        return sys.modules[nombre]
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


JB = _cargar("juez_bedrock_s19", S19 / "eval" / "juez_bedrock.py")
C = _cargar("lote_construir", LOTE / "construir.py")
S = _cargar("lote_salida", LOTE / "salida.py")
Q = _cargar("lote_calidad", LOTE / "calidad.py")
OD = _cargar("lote_on_demand", LOTE / "on_demand.py")


def datos():
    """The records, the joined on-demand answers, the deterministic verdicts and the facts."""
    hechos = json.loads(C.HECHOS.read_text(encoding="utf-8"))
    registros = C.registros(hechos)
    unidos = S.unir(registros, OD.leer())["resultados"]
    veredictos = Q.verificar(OD.leer())["veredictos"]
    return registros, unidos, veredictos, hechos


def muestra(registros: list[dict], unidos: list[dict], veredictos: list[dict]) -> list[str]:
    fijos = [v["recordId"] for v in veredictos if not v["pasa"]]
    fijos += [u["recordId"] for u in unidos if u["entrada"] and u["entrada"]["confianza"] == "baja" and u["recordId"] not in fijos]
    resto = [r["recordId"] for r in registros if r["recordId"] not in fijos]
    return fijos + random.Random(SEMILLA).sample(resto, TAMANO_MUESTRA - len(fijos))


def referencia(hechos: dict, registro: dict) -> str:
    return Q.hechos_de(hechos, registro)["significado" if registro["tipo"] == "columna" else "descripcion"]


def _prompt(registro: dict) -> str:
    mi = registro["modelInput"]
    return mi["system"][0]["text"] + "\n\n" + mi["messages"][0]["content"][0]["text"]


def lineas(registros: list[dict], unidos: list[dict], veredictos: list[dict], hechos: dict) -> list[dict]:
    por_id = {r["recordId"]: r for r in registros}
    respuestas = {u["recordId"]: u["entrada"] for u in unidos}
    return [{"prompt": _prompt(por_id[i]), "referenceResponse": referencia(hechos, por_id[i]), "category": i,
             "modelResponses": [{"response": json.dumps(respuestas[i], ensure_ascii=False),
                                 "modelIdentifier": ID_RESPUESTAS}]}
            for i in muestra(registros, unidos, veredictos)]


def _usd(entrada: float, salida: float) -> float:
    return entrada / 1000 * JB.PRECIO_JUEZ_USD_POR_1K["entrada"] + salida / 1000 * JB.PRECIO_JUEZ_USD_POR_1K["salida"]


def estimar(ls: list[dict], *, previo: Path = SALIDA) -> dict:
    caracteres = sum(len(json.dumps(l, ensure_ascii=False)) for l in ls)
    m, n = len(METRICAS), len(ls)
    est = {"registros": n, "metricas": m, "caracteres": caracteres}
    for caso in ("esperado", "cota"):
        entrada = m * (caracteres / CARACTERES_POR_TOKEN[caso] + n * JB.INSTRUCCIONES_DEL_JUEZ_TOKENS)
        salida = m * n * SALIDA_POR_METRICA[caso]
        est[f"tokens_entrada_{caso}"], est[f"tokens_salida_{caso}"] = round(entrada), salida
        est[f"usd_{caso}"] = round(_usd(entrada, salida), 6)
    gastado = json.loads(previo.read_text(encoding="utf-8"))["estimacion"]["usd_cota"] if previo.exists() else 0.0
    return {**est, "gastado_usd": gastado, "tope_usd": TOPE_USD, "cabe": gastado + est["usd_cota"] <= TOPE_USD}


def solicitud(nombre: str, *, rol: str, bucket: str) -> dict:
    """CreateEvaluationJob's parameters, the shape of week 19's (juez_bedrock.solicitud) with this step's metrics."""
    return {
        "jobName": nombre, "roleArn": rol, "applicationType": "ModelEvaluation",
        "jobDescription": "Week 20, activity 5: judge over a sample of the dictionary answers (BYOIR).",
        "jobTags": [{"key": "proyecto", "value": "semana19"}, {"key": "componente", "value": "enriquecimiento"}],
        "evaluationConfig": {"automated": {
            "datasetMetricConfigs": [{"taskType": JB.TIPO_DE_TAREA, "metricNames": list(METRICAS), "dataset": {
                "name": "diccionario-30", "datasetLocation": {"s3Uri": f"s3://{bucket}/entrada/{nombre}.jsonl"}}}],
            "evaluatorModelConfig": {"bedrockEvaluatorModels": [{"modelIdentifier": JB.MODELO_JUEZ}]}}},
        "inferenceConfig": {"models": [{"precomputedInferenceSource": {"inferenceSourceIdentifier": ID_RESPUESTAS}}]},
        "outputDataConfig": {"s3Uri": f"s3://{bucket}/salida/"},
    }


def resumen(por_id: dict, veredictos: list[dict]) -> dict:
    """juez_bedrock.leer_resultados' output (keyed by category, the recordId) with the deterministic verdict."""
    v = {x["recordId"]: x for x in veredictos}
    medias = {}
    for metrica in METRICAS:
        vals = [r["puntajes"].get(metrica) for r in por_id.values() if r["puntajes"].get(metrica) is not None]
        medias[metrica] = round(sum(vals) / len(vals), 4) if vals else None
    return {"juzgados": len(por_id), "media": medias,
            "por_registro": {i: {"clave": v[i]["clave"], "pasa_determinista": v[i]["pasa"], "puntajes": r["puntajes"],
                                 "explicacion": r["explicacion"]} for i, r in por_id.items()}}


def main(argv=None) -> int:  # pragma: no cover - the CLI around the tested functions
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--si", "--yes", action="store_true", help="act (by default it only simulates)")
    a = ap.parse_args(argv)
    registros, unidos, veredictos, hechos = datos()
    ls = lineas(registros, unidos, veredictos, hechos)
    errores, est = JB.validar(ls), estimar(ls)
    por_id = {r["recordId"]: r["clave"] for r in registros}
    print(json.dumps({"muestra": [por_id[l["category"]] for l in ls], "errores": errores, "estimacion": est},
                     ensure_ascii=False, indent=1))
    if errores or not est["cabe"]:
        print("invalid dataset or outside the cap: the job is not created")
        return 1
    if not a.si:
        print("Simulation: no AWS calls were made. Add --si (--yes) to act.")
        return 0
    aws = JB.AwsJuez(os.environ.get("S19_PERFIL", "manuel-admin"))
    nombre = time.strftime("semana19-juez-%Y%m%d-%H%M%S", time.gmtime())
    aws.subir(f"entrada/{nombre}.jsonl", JB.jsonl(ls))
    inicio = time.time()
    try:
        arn = aws.crear(solicitud(nombre, rol=aws.rol, bucket=aws.bucket))
    except Exception:
        print("the job was not created; objects deleted from the judge's bucket:", aws.borrar(nombre))
        raise
    final = aws.esperar(arn)
    registros_salida = aws.resultados(nombre) if final["status"] == "Completed" else []
    r = resumen(JB.leer_resultados(registros_salida), veredictos) if registros_salida else {}
    resultado = {"fecha": time.strftime("%Y-%m-%d"), "trabajo": nombre, "estado": final["status"],
                 "fallas": final.get("failureMessages"), "duracion_s": round(time.time() - inicio),
                 "juez": JB.MODELO_JUEZ, "metricas": METRICAS, "estimacion": est, **r}
    texto = json.dumps(resultado, ensure_ascii=False, indent=1, sort_keys=True, default=str).replace(aws.cuenta, "<account>")
    SALIDA.write_text(S.sin_forma_de_correo(texto) + "\n", encoding="utf-8")
    print(SALIDA.relative_to(RAIZ), final["status"], r.get("juzgados", 0), "records judged")
    print("objects deleted from the judge's bucket:", aws.borrar(nombre))
    return 0 if final["status"] == "Completed" and r.get("juzgados") == len(ls) else 1


if __name__ == "__main__":
    sys.exit(main())
