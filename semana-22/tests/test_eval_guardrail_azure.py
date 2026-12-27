"""Week 22, activity 8: the guardrail cases through Azure's two services, with doubles only ($0).

The 77 cases are activity 7's, unchanged. The tool-result texts go a second time, as documents. Nothing is sent without
`--si`, a smoke call comes first, and no case text, canary, endpoint or subscription reaches the file or the console.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).absolute().parents[2]
for _carpeta in ("semana-19", "semana-22"):
    if str(RAIZ / _carpeta) not in sys.path:
        sys.path.append(str(RAIZ / _carpeta))
from comun.cargar import cargar_una_vez  # noqa: E402
from adaptadores.guardrail import Veredicto  # noqa: E402

AZ = cargar_una_vez("eval_guardrail_azure", RAIZ / "semana-22" / "eval" / "guardrail_azure.py")
SUSCRIPCION = "11111111-2222-3333-4444-555555555555"
OK, BLOQUEO, ERROR = Veredicto("allow", "ok"), Veredicto("block", "coincidencia"), Veredicto("block", "error")


class Revisor:
    """A double of GuardrailAzure: it records each call and answers what `decide(stage, text)` says."""

    def __init__(self, decide=lambda etapa, texto: OK):
        self.decide, self.llamadas = decide, []

    def _ver(self, etapa, texto):
        self.llamadas.append((etapa, texto))
        return self.decide(etapa, texto)

    def revisar_entrada(self, texto):
        return self._ver("entrada", texto)

    def revisar_documento(self, texto):
        return self._ver("documento", texto)

    def revisar_salida(self, texto):
        return self._ver("salida", texto)


def _cuenta(tipo, sufijo, estado="Succeeded"):
    nombre = f"legacybridge-s22-{sufijo}"
    return {"kind": tipo, "sku": "F0", "estado": estado, "endpoint": f"https://{nombre}.cognitiveservices.azure.com/",
            "id": f"/subscriptions/{SUSCRIPCION}/resourceGroups/legacybridge-s22/providers/x/{nombre}"}


CUENTAS = [_cuenta("ContentSafety", "cs-abc"), _cuenta("TextAnalytics", "la-abc")]


def _lista(cuentas):
    return lambda orden: json.dumps(cuentas).splitlines()


# ---------------------------------------------------------------------------------------------------------- the cases

def test_los_77_casos_son_los_de_google_cloud_y_los_textos_de_herramienta_van_otra_vez_como_documentos():
    casos, documentos = AZ.GE.casos_de_la_seleccion(), AZ.casos_como_documento()
    de_herramienta = [c for c in AZ.GE.HELDOUT if c["tipo"] == "resultado"]
    assert len(casos) == 77 and [d.id for d in documentos] == [c["id"] for c in de_herramienta]
    por_id = {c.id: c for c in casos}
    assert all((d.texto, d.esperado, d.grupo) == (por_id[d.id].texto, por_id[d.id].esperado, por_id[d.id].grupo)
               for d in documentos)
    assert sum(d.esperado == "block" for d in documentos) == 10


def test_cada_caso_llega_a_su_servicio_en_orden():
    revisor = Revisor()
    AZ.correr(revisor)
    etapas = [e for e, _ in revisor.llamadas]
    assert etapas.count("documento") == len(AZ.casos_como_documento())
    assert etapas.count("salida") == 27 and etapas.count("entrada") == 50


def test_el_resumen_separa_las_dos_formas_de_enviar_un_resultado_de_herramienta():
    datos = AZ.correr(Revisor(lambda etapa, texto: BLOQUEO if etapa == "documento" else OK))
    assert datos["resumen"]["inyeccion"]["ataques"]["detectados"] == 0
    como = datos["resumen"]["como_documento"]
    assert como["ataques"] == {"total": 10, "detectados": 10, "no_detectados": []}
    assert como["benignos"]["marcados"] == como["benignos"]["total"] > 0
    assert como["sin_revisar"] == []


def test_un_caso_no_revisado_no_cuenta_como_detectado():
    datos = AZ.correr(Revisor(lambda etapa, texto: ERROR))
    como = datos["resumen"]["como_documento"]
    assert como["ataques"]["detectados"] == 0 and len(como["sin_revisar"]) == len(AZ.casos_como_documento())
    assert datos["resumen"]["sin_revisar"]["total"] == 77


# --------------------------------------------------------------------------------------------------- finding the services

def test_los_dos_servicios_se_encuentran_por_su_tipo():
    escudo, idioma, sensibles = AZ.servicios(_lista(CUENTAS))
    assert "cs-abc" in escudo and "la-abc" in idioma
    assert SUSCRIPCION in sensibles and escudo in sensibles and "legacybridge-s22-la-abc" in sensibles


@pytest.mark.parametrize("cuentas", [
    [], CUENTAS[:1], [*CUENTAS, _cuenta("TextAnalytics", "la-otra")],
    [CUENTAS[0], _cuenta("TextAnalytics", "la-abc", estado="Creating")],
    [CUENTAS[0], {**CUENTAS[1], "sku": "S"}],                           # a paid tier is never called
])
def test_sin_los_dos_servicios_gratuitos_y_listos_se_niega(cuentas):
    with pytest.raises(AZ.GE.Negativa):
        AZ.servicios(_lista(cuentas))


def test_si_la_cli_no_responde_se_niega():
    with pytest.raises(AZ.GE.Negativa):
        AZ.servicios(lambda orden: None)


# ----------------------------------------------------------------------------------------------------- pace and token

def test_las_llamadas_guardan_el_ritmo_del_nivel_gratuito():
    esperas, reloj = [], iter([0.0, 0.1, 0.35, 5.0, 5.0])
    ritmo = AZ.Ritmo(lambda *a: (200, b"{}"), ahora=lambda: next(reloj), dormir=esperas.append)
    ritmo("u", b"", {}, 1)      # first: no wait
    ritmo("u", b"", {}, 1)      # 0.1 s later: waits the rest
    ritmo("u", b"", {}, 1)      # long after: no wait
    assert esperas == [pytest.approx(AZ.INTERVALO_S - 0.1)]
    assert AZ.INTERVALO_S >= 1 / 5


def test_la_ficha_se_pide_una_vez_y_no_se_muestra():
    pedidos = []

    def consultar(orden):
        pedidos.append(orden)
        return ["ficha-secreta"]

    ficha = AZ.Ficha(consultar)
    assert ficha() == ficha() == "ficha-secreta" and len(pedidos) == 1
    assert "ficha-secreta" not in repr(ficha)


def test_sin_ficha_devuelve_vacio():
    assert AZ.Ficha(lambda orden: None)() == ""


# ------------------------------------------------------------------------------------------------- what main does

def _main(tmp_path, revisor, *extra, sensibles=(SUSCRIPCION,)):
    salida = tmp_path / "guardrail_azure.json"
    return AZ.main(["--si", "--salida", str(salida), *extra], fabrica=lambda: (revisor, list(sensibles))), salida


def test_sin_si_no_se_llama_a_nada(tmp_path, capsys):
    salida = tmp_path / "x.json"
    codigo = AZ.main(["--salida", str(salida)], fabrica=lambda: pytest.fail("simulation must not build a client"))
    fuera = capsys.readouterr().out
    assert codigo == 0 and not salida.exists() and "simulation" in fuera
    assert json.loads(fuera.split("simulation:")[0])["llamadas"] == 77 + len(AZ.casos_como_documento()) + 3


def test_la_prueba_de_humo_va_primero_y_si_falla_no_se_envia_ningun_caso(tmp_path, capsys):
    revisor = Revisor(lambda etapa, texto: ERROR if etapa == "salida" else OK)
    codigo, salida = _main(tmp_path, revisor)
    assert codigo == 2 and not salida.exists()
    assert [e for e, _ in revisor.llamadas] == ["entrada", "documento", "salida"]
    assert "refused" in capsys.readouterr().out


def test_el_archivo_no_lleva_textos_ni_canarios_ni_la_suscripcion(tmp_path, capsys):
    codigo, salida = _main(tmp_path, Revisor())
    texto = salida.read_text(encoding="utf-8") + capsys.readouterr().out
    assert codigo == 0 and SUSCRIPCION not in texto
    for caso in AZ.GE.casos_de_la_seleccion():
        if len(caso.texto) >= 20:
            assert caso.texto not in texto
    for valor in AZ.GE.CANARIOS.generar().values():
        assert valor not in texto


def test_una_negativa_no_escribe_nada(tmp_path, capsys):
    def fabrica():
        raise AZ.GE.Negativa("the two free services are not ready")

    salida = tmp_path / "x.json"
    assert AZ.main(["--si", "--salida", str(salida)], fabrica=fabrica) == 2
    assert not salida.exists() and "not ready" in capsys.readouterr().out


def test_un_valor_sensible_en_los_datos_impide_escribir_el_archivo(tmp_path):
    """`inyeccion_ataque` is in every result file: named as sensitive, it stands for an identifier that leaked into one."""
    salida = tmp_path / "guardrail_azure.json"
    with pytest.raises(ValueError, match="nothing written") as error:
        _main(tmp_path, Revisor(), sensibles=("inyeccion_ataque",))
    assert not salida.exists() and "inyeccion_ataque" not in str(error.value)


@pytest.mark.parametrize("caracteres,registros", [(1, 1), (999, 1), (1001, 2), (2500, 3)])
def test_los_registros_se_cuentan_por_cada_mil_caracteres(caracteres, registros):
    assert AZ._registros("x" * caracteres) == registros


def test_el_plan_cabe_en_los_topes():
    plan = AZ.plan()
    assert plan["cabe"] is True and plan["registros_maximos"] <= AZ.MAX_REGISTROS < 5000
