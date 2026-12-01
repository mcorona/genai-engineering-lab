"""Week 20, activity 5, step 2 (ADR 0016): the batch and on-demand runners against fake clients, offline ($0).

They check the caps before the job is created, the one fallback to the us. profile, the bounded wait, the summary,
and the on-demand retries, caps and resume."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

S20 = Path(__file__).absolute().parents[1]


def _cargar(nombre: str, ruta: Path):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


R = _cargar("lote_correr", S20 / "lote" / "correr.py")
OD = _cargar("lote_on_demand", S20 / "lote" / "on_demand.py")
costo = _cargar("lote_costo", S20 / "lote" / "costo.py")
REGISTROS = R.C.cargar()


class ErrorAws(Exception):
    def __init__(self, codigo: str, mensaje: str = "x"):
        super().__init__(f"{codigo}: {mensaje}")
        self.response = {"Error": {"Code": codigo, "Message": mensaje}}


def _respuesta(registro, texto=None, entrada=600, salida=200):
    cuerpo = texto or json.dumps({"tabla": registro["tabla"], "columna": registro["columna"], "idioma": registro["idioma"],
                                  "descripcion": "d", "unidad_formato": None, "reglas": [], "pii": False,
                                  "confianza": "media", "nota_confianza": "n"})
    return {"output": {"message": {"role": "assistant", "content": [{"text": cuerpo}]}}, "stopReason": "end_turn",
            "usage": {"inputTokens": entrada, "outputTokens": salida, "totalTokens": entrada + salida},
            "metrics": {"latencyMs": 900}, "ResponseMetadata": {"RequestId": "r"}}


# ---------------------------------------------------------------- prices and caps

def test_los_precios_son_los_del_price_list_y_batch_es_la_mitad():
    assert costo.precios_por_millon("lote") == (0.55, 2.75)
    assert costo.precios_por_millon("on_demand") == (1.10, 5.50)
    assert costo.usd("lote", 1_000_000, 1_000_000) == pytest.approx(costo.usd("on_demand", 1_000_000, 1_000_000) / 2)


def test_el_tope_cabe_con_los_101_registros_y_su_cota(tmp_path):
    assert R.revisar(REGISTROS, tmp_path) == []
    est = costo.estimar(REGISTROS, "lote")
    assert est["registros"] == 101 and est["usd_max"] < R.TOPE_USD


def test_el_tope_cuenta_lo_que_registran_sus_propios_archivos(tmp_path):
    (tmp_path / "semana19-lote-1").mkdir()
    (tmp_path / "semana19-lote-1" / "manifest.json.out").write_text(json.dumps({
        "totalRecordCount": 101, "processedRecordCount": 101, "successRecordCount": 101, "errorRecordCount": 0,
        "inputTokenCount": 60_000, "outputTokenCount": 30_000}), encoding="utf-8")
    assert R.gastado(tmp_path)["tokens"] == 90_000
    assert any("tokens" in m for m in R.revisar(REGISTROS, tmp_path))      # a second full job would pass the token cap


def test_menos_del_minimo_o_mas_del_tope_de_registros_no_se_envia(tmp_path):
    assert any("outside" in m for m in R.revisar(REGISTROS[:99], tmp_path))
    assert any("outside" in m for m in R.revisar(REGISTROS * 2, tmp_path))


# ---------------------------------------------------------------- the job

def test_la_solicitud_es_converse_cifrada_con_la_llave_y_con_etiquetas():
    s = R.solicitud("semana19-lote-x", modelo="arn:perfil", rol="arn:rol", bucket="b", llave="arn:llave")
    assert s["modelInvocationType"] == "Converse" and s["modelId"] == "arn:perfil" and s["timeoutDurationInHours"] == 24
    assert s["inputDataConfig"]["s3InputDataConfig"]["s3Uri"] == "s3://b/lote/entrada/registros.jsonl"
    assert s["outputDataConfig"]["s3OutputDataConfig"] == {"s3Uri": "s3://b/lote/salida/", "s3EncryptionKeyId": "arn:llave"}
    assert {"key": "componente", "value": "enriquecimiento"} in s["tags"]


def test_los_nombres_de_s3_son_los_que_el_rol_permite():
    app = (S20.parent / "semana-19" / "infra" / "cdk" / "app.py").read_text(encoding="utf-8")
    assert f'ENTRADA_LOTE = "{R.ENTRADA_S3}"' in app and f'SALIDA_LOTE = "{R.SALIDA_S3}"' in app


class Bedrock:
    def __init__(self, rechazos=(), estados=()):
        self.rechazos, self.estados, self.creados, self.lecturas = list(rechazos), list(estados), [], 0

    def create_model_invocation_job(self, **kw):
        self.creados.append(kw["modelId"])
        if self.rechazos:
            raise self.rechazos.pop(0)
        return {"jobArn": "arn:aws:bedrock:us-east-1:111122223333:model-invocation-job/abc"}

    def get_model_invocation_job(self, jobIdentifier):
        self.lecturas += 1
        return {"status": self.estados.pop(0) if len(self.estados) > 1 else self.estados[0]}


def _crear(b):
    return R.crear(b, "n", perfil="arn:perfil-de-aplicacion", rol="r", bucket="b", llave="k")


def test_con_el_perfil_de_aplicacion_no_hay_respaldo():
    b = Bedrock()
    assert _crear(b)["modelo"] == "perfil_de_aplicacion" and b.creados == ["arn:perfil-de-aplicacion"]


def test_si_rechaza_el_perfil_de_aplicacion_usa_el_perfil_us_una_vez():
    b = Bedrock(rechazos=[ErrorAws("ValidationException", "The provided model identifier is invalid")])
    c = _crear(b)
    assert c["modelo"] == "perfil_de_sistema" and "model identifier" in c["rechazo"]
    assert b.creados == ["arn:perfil-de-aplicacion", R.PERFIL_DE_SISTEMA]


def test_otro_error_al_crear_no_reintenta():
    b = Bedrock(rechazos=[ErrorAws("AccessDeniedException", "not authorized to perform iam:PassRole")])
    with pytest.raises(ErrorAws):
        _crear(b)
    assert len(b.creados) == 1


def test_la_espera_anota_cada_cambio_y_termina_en_un_estado_final():
    b, notas, durmio = Bedrock(estados=["Submitted", "Validating", "Validating", "Scheduled", "InProgress", "Completed"]), [], []
    reloj = iter(range(0, 10_000, 30))
    final = R.esperar(b, "arn", anotar=lambda t, e, j: notas.append(e), dormir=durmio.append, reloj=lambda: next(reloj))
    assert final["status"] == "Completed"
    assert notas == ["Submitted", "Validating", "Scheduled", "InProgress", "Completed"]
    assert set(durmio) <= {60, 300}


def test_la_espera_tiene_limite_y_no_es_infinita():
    b, durmio = Bedrock(estados=["InProgress"]), []
    reloj = iter(range(0, 10 ** 9, 300))
    final = R.esperar(b, "arn", anotar=lambda *a: None, dormir=durmio.append, reloj=lambda: next(reloj), maximo_s=3600)
    assert final["status"] == "SinTerminar" and b.lecturas <= 20


def test_el_sondeo_se_espacia_tras_diez_minutos():
    assert R.intervalo(0) == 60 and R.intervalo(599) == 60 and R.intervalo(600) == 300


def test_el_resumen_cuenta_registros_fallas_y_tokens():
    lineas = [{"recordId": r["recordId"], "modelInput": r["modelInput"], "modelOutput": _respuesta(r)} for r in REGISTROS]
    lineas[3] = {"recordId": REGISTROS[3]["recordId"], "modelInput": {}, "error": {"errorCode": 400, "errorMessage": "x"}}
    res = R.resumen(REGISTROS, lineas, None, trabajo={"estado": "Completed"})
    assert res["registros"] == 101 and res["fallas"] == 1 and res["fallas_por_motivo"] == {"error_del_modelo": 1}
    assert res["tokens_entrada"] == 600 * 100 and res["tokens_salida"] == 200 * 100
    assert res["usd_por_tokens"] == pytest.approx(costo.usd("lote", 60_000, 20_000), abs=1e-6)


# ---------------------------------------------------------------- on demand

class Runtime:
    def __init__(self, errores=()):
        self.errores, self.llamadas = list(errores), []

    def converse(self, **kw):
        self.llamadas.append(kw)
        if self.errores:
            raise self.errores.pop(0)
        r = next(x for x in REGISTROS if x["modelInput"] == {k: v for k, v in kw.items() if k != "modelId"})
        return _respuesta(r)


def test_on_demand_reintenta_lo_transitorio_con_espera_y_lo_cuenta():
    rt, durmio = Runtime([ErrorAws("ThrottlingException"), ErrorAws("ServiceUnavailableException")]), []
    linea = OD.invocar(rt, REGISTROS[0], "arn:p", dormir=durmio.append, reloj=lambda: 0.0)
    assert linea["intentos"] == 3 and linea["reintentos"] == ["ThrottlingException", "ServiceUnavailableException"]
    assert durmio == [2, 4] and "modelOutput" in linea and "ResponseMetadata" not in linea["modelOutput"]


def test_on_demand_no_reintenta_un_error_de_validacion_y_lo_registra():
    rt = Runtime([ErrorAws("ValidationException", "bad")])
    linea = OD.invocar(rt, REGISTROS[0], "arn:p", dormir=lambda s: None, reloj=lambda: 0.0)
    assert linea["intentos"] == 1 and linea["error"]["errorCode"] == "ValidationException" and len(rt.llamadas) == 1


def test_on_demand_agota_los_reintentos_y_registra_la_falla():
    rt = Runtime([ErrorAws("ThrottlingException")] * 4)
    linea = OD.invocar(rt, REGISTROS[0], "arn:p", dormir=lambda s: None, reloj=lambda: 0.0)
    assert linea["intentos"] == 4 and linea["error"]["errorCode"] == "ThrottlingException" and len(rt.llamadas) == 4


def test_on_demand_corre_todos_y_al_repetir_no_reenvia(tmp_path):
    ruta = tmp_path / "od.jsonl"
    rt = Runtime()
    assert OD.correr(rt, REGISTROS, "arn:p", costo, ruta=ruta, dormir=lambda s: None)["estado"] == "completo"
    assert len(rt.llamadas) == 101 and len(OD.leer(ruta)) == 101
    OD.correr(rt, REGISTROS, "arn:p", costo, ruta=ruta, dormir=lambda s: None)
    assert len(rt.llamadas) == 101


def test_on_demand_para_antes_de_pasar_su_tope(tmp_path, monkeypatch):
    monkeypatch.setattr(OD, "TOPE_USD", 0.02)
    ruta, rt, avisos = tmp_path / "od.jsonl", Runtime(), []
    res = OD.correr(rt, REGISTROS, "arn:p", costo, ruta=ruta, dormir=lambda s: None, escribir=avisos.append)
    assert res["estado"] == "tope" and 0 < len(rt.llamadas) < 101 and avisos
    assert OD.gastado(OD.leer(ruta), costo)["usd"] <= 0.02


def test_el_tope_de_on_demand_cabe_con_los_101():
    assert costo.estimar(REGISTROS, "on_demand")["usd_max"] < OD.TOPE_USD


def test_la_cota_de_entrada_usa_menos_caracteres_por_token_que_el_minimo_medido():
    """chars / 4 under-counted: activity 3 fitted 2.70 to 3.57 characters per token on this project's prompts."""
    medicion = json.loads((S20 / "resultados" / "cache_medicion.json").read_text(encoding="utf-8"))
    assert costo.CARACTERES_POR_TOKEN_COTA < medicion["razon_por_tarea"]["min"]
    r = REGISTROS[0]
    caracteres = len(json.dumps(r["modelInput"], ensure_ascii=False))
    assert costo.tokens_maximos(r)[0] >= caracteres / medicion["razon_por_tarea"]["min"]


def test_on_demand_no_escribe_formas_de_correo(tmp_path):
    ruta, arroba = tmp_path / "od.jsonl", chr(64)

    class ConCorreo(Runtime):
        def converse(self, **kw):
            r = super().converse(**kw)
            r["output"]["message"]["content"][0]["text"] = r["output"]["message"]["content"][0]["text"].replace(
                '"descripcion": "d"', '"descripcion": "x' + arroba + 'y.example"')
            return r

    OD.correr(ConCorreo(), REGISTROS[:2], "arn:p", costo, ruta=ruta, dormir=lambda s: None)
    texto = ruta.read_text(encoding="utf-8")
    assert arroba not in texto and "x(at)y.example" in texto and len(OD.leer(ruta)) == 2


def test_la_salida_del_lote_bajada_no_guarda_formas_de_correo(tmp_path):
    arroba = chr(64)

    class S3:
        def get_object(self, Bucket, Key):
            import io
            return {"Body": io.BytesIO(('{"recordId": "L1", "t": "a' + arroba + 'b.example"}\n').encode("utf-8"))}

    aws = object.__new__(R.AwsLote)
    aws.s3, aws.bucket = S3(), "b"
    aws._claves = lambda: [R.SALIDA_S3 + "job/registros.jsonl.out"]
    assert aws.descargar(tmp_path) == [R.SALIDA_S3 + "job/registros.jsonl.out"]
    assert (tmp_path / "registros.jsonl.out").read_text(encoding="utf-8") == '{"recordId": "L1", "t": "a(at)b.example"}\n'
