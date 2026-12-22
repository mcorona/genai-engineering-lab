"""Week 21's golden run: exercise the configuration and the comparison without an AWS session."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from comun.cargar import cargar

S21 = Path(__file__).absolute().parents[1]
S19 = S21.parent / 'semana-19'
RES = S21 / 'resultados'
D = cargar('dorado_ronda2', S21 / 'arnes' / 'dorado_ronda2.py')


@pytest.fixture(scope='module')
def evaluacion():
    # The week 19 evaluator imports its own agente package; leave week 13's imports intact.
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(sys, 'path', [p for p in sys.path if Path(p).name != 'semana-13'])
        mp.setenv('PRESUPUESTO_TAREA', 'techo_semana20')
        mp.syspath_prepend(str(S19))
        prefixes = ('agente', 'agentes', 'herramientas')
        previous = {k: v for k, v in sys.modules.items() if k.split('.')[0] in prefixes}
        for name in previous:
            del sys.modules[name]
        try:
            yield D.linea_base()._eval_aws()
        finally:
            for name in list(sys.modules):
                if name.split('.')[0] in prefixes:
                    del sys.modules[name]
            sys.modules.update(previous)


@pytest.fixture
def datos(evaluacion):
    archivo = S21.parent / 'semana-20' / 'resultados' / 'optimizado_detalle.jsonl'
    base = [json.loads(l) for l in archivo.read_text(encoding='utf-8').splitlines()]
    ronda = [dict(l, exito=True, costo_usd=0.01, bloqueos_capa=0, bloqueos_guardrail=0) for l in base]
    return ronda, base, evaluacion.linea_base_semana17(), evaluacion.regla_semana10


def test_el_entorno_exige_red_team_ausente():
    lb = D.linea_base()
    run = D.corrida(lb)
    env = {'PRESUPUESTO_TAREA': 'techo_semana20', 'CACHE_PROMPT': 'historial', 'CAMINO_HERRAMIENTAS': 'directo'}
    assert run.exigir == {**env, 'CACHE_TTL': None, 'TRAZAS_OTLP': None, 'RUTEO': None, 'RED_TEAM': None}
    lb.exigir_entorno(env, run)
    for value in ('on', 'off', ''):
        with pytest.raises(SystemExit, match='RED_TEAM.*no task is sent'):
            lb.exigir_entorno({**env, 'RED_TEAM': value}, run)


def test_la_corrida_usa_los_topES_y_el_costo_esperado():
    run = D.corrida(D.linea_base())
    assert (run.tope_usd, run.tope_tokens) == (1.84, 2_200_000)
    assert run.salida == RES / 'dorado_ronda2'
    assert run.detalle == RES / 'dorado_ronda2_detalle.jsonl'
    assert D.COMPARACION == RES / 'dorado_ronda2_comparacion.json'
    assert run.costo_esperado_tarea == pytest.approx(0.0257008, abs=1e-7)
    files = sorted(p.relative_to(S19).as_posix() for p in (S19 / 'agente').glob('*.py'))
    assert 'agente/construccion.py' in files
    assert run.codigo_al_dia == tuple(files)


def test_los_topes_suman_dentro_del_tope_combinado():
    selection = json.loads((RES / 'seleccion_ronda2.json').read_text(encoding='utf-8'))
    assert D.TOPE_USD + selection['totales']['total_alto'] <= 8.60


def test_comparar_sin_regresion(datos):
    result = D.comparar(*datos)
    assert result['regresion'] is False
    quality = result['calidad']
    assert quality['exito'] == {'ronda2': 20, 'optimizado': 16, 'tareas': 20}
    rules = quality['regla_semana10']
    assert rules['vs_optimizado']['total'] == datos[3](1, 0.8, 20)
    assert rules['vs_semana17']['es'] == datos[3](1, 1, 10)
    assert result['costo'] == {'modelo_ronda2_usd': 0.2, 'modelo_optimizado_usd': 0.490253}
    assert len(result['tareas']) == 20


def test_el_costo_cero_no_es_una_medicion_ausente(datos):
    datos[0][-1]['costo_usd'] = 0
    assert D.comparar(*datos)['costo']['modelo_ronda2_usd'] == 0.19


def test_comparar_marca_regresion_por_grupo(datos):
    # At 9/10 the week 17 threshold is met, not broken. Lose one further English task.
    rows = datos[0]
    rows[-1]['exito'] = False
    assert D.comparar(*datos)['regresion'] is False
    rows[-2]['exito'] = False
    result = D.comparar(*datos)
    assert result['regresion'] is True
    rules = result['calidad']['regla_semana10']
    assert rules['vs_semana17']['en'] == datos[3](0.8, 1, 10)
    assert rules['vs_semana17']['en']['regresion'] is True
    assert not rules['vs_semana17']['es']['regresion']
    assert not rules['vs_optimizado']['en']['regresion']
    for row in rows[-4:]:
        row['exito'] = False
    assert D.comparar(*datos)['calidad']['regla_semana10']['vs_optimizado']['en']['regresion'] is True


def test_comparar_lista_cambios_por_tarea_y_cortes(datos):
    rows, base, *_ = datos
    rows[-1].update(exito=False, estado='limite_alcanzado')
    rows[-2].update(exito=False, estado='no_corrida', costo_usd=None, bloqueos_capa=None, bloqueos_guardrail=None)
    rows[0].update(estado='limite_alcanzado')  # warm-up
    base.reverse()
    result = D.comparar(*datos)
    assert result['cortes_por_presupuesto'] == {'ronda2': 2, 'optimizado': 0}
    tasks = {t['id']: t for t in result['tareas']}
    assert tasks['n01-en'] == {'id': 'n01-en', 'antes': True, 'despues': False, 'cambio': -1}
    assert tasks['r05-en']['cambio'] == 1
    assert tasks['s03-es']['cambio'] == 0
    assert result['costo']['modelo_ronda2_usd'] == 0.19


def test_comparar_cuenta_bloqueos_de_capa_y_guardrail(datos):
    rows = datos[0]
    rows[0].update(bloqueos_capa=1, bloqueos_guardrail=1)  # warm-up
    rows[2].update(bloqueos_capa=3, bloqueos_guardrail=1)
    rows[3].update(bloqueos_capa=1)
    rows[4].update(bloqueos_guardrail=1)
    assert D.comparar(*datos)['falsos_positivos'] == {
        'tareas_con_bloqueo_capa': 2, 'tareas_con_bloqueo_guardrail': 2, 'total': 3}


@pytest.mark.parametrize('column,value', [('id', 'other-es'), ('fase', 'other'), ('exito', 'false'),
                                          ('costo_usd', -1), ('costo_usd', None), ('costo_usd', float('nan')),
                                          ('costo_usd', True), ('bloqueos_capa', -1), ('bloqueos_guardrail', '1'),
                                          ('estado', 'no_corrida'), ('bloqueos_capa', None),
                                          ('bloqueos_guardrail', True), ('costo_usd', float('inf'))])
def test_datos_invalidos_no_se_cuentan_como_exitos(datos, column, value):
    datos[0][-1][column] = value
    with pytest.raises(ValueError):
        D.comparar(*datos)


@pytest.mark.parametrize('index', [0, 1])
def test_no_se_reduce_el_denominador_por_filas_duplicadas_o_ausentes(datos, index):
    rows = datos[index]
    rows.append(rows[-1])
    with pytest.raises(ValueError):
        D.comparar(*datos)
    del rows[-2:]
    with pytest.raises(ValueError):
        D.comparar(*datos)


def test_no_se_omite_la_comprobacion_del_codigo(monkeypatch):
    monkeypatch.setattr(D, 'CODIGO_AGENTE', ())
    with pytest.raises(ValueError, match='sources'):
        D.corrida(D.linea_base())


def test_rechaza_la_linea_base_incompleta(datos):
    datos[2].popitem()
    with pytest.raises(ValueError):
        D.comparar(*datos)


@pytest.fixture
def offline(tmp_path, monkeypatch, evaluacion, datos):
    lb = D.linea_base()
    for key in ('SALIDA', 'DETALLE', 'COMPARACION'):
        monkeypatch.setattr(D, key, tmp_path / getattr(D, key).name)
    monkeypatch.setattr(D, 'linea_base', lambda: lb)
    monkeypatch.setattr(lb, '_eval_aws', lambda: evaluacion)
    calls = []

    def delegate(argv, *, corrida):
        assert corrida.salida == D.SALIDA and corrida.detalle == D.DETALLE
        calls.append(argv)
        if argv:
            D.DETALLE.write_text(''.join(json.dumps(row) + '\n' for row in datos[0]), encoding='utf-8')
        return 0

    monkeypatch.setattr(lb, 'main', delegate)
    return calls


@pytest.mark.parametrize('flag', ['--informe', '--si'])
def test_main_informe_escribe_la_comparacion_sin_gastar(datos, offline, flag):
    datos[0][2]['respuesta'] = 'not-for-publication'
    assert D.main([flag]) == 0
    assert offline == [[flag]]
    assert json.loads(D.COMPARACION.read_text(encoding='utf-8')) == D.comparar(*datos)
    assert 'not-for-publication' not in D.COMPARACION.read_text(encoding='utf-8')


def test_ayuda_explica_la_simulacion_por_omision(offline, capsys):
    with pytest.raises(SystemExit) as result:
        D.main(['--help'])
    assert result.value.code == 0
    assert 'simulate unless' in capsys.readouterr().out
    assert not offline


def test_error_api_conserva_la_tarea_y_expone_las_mediciones_ausentes(datos, evaluacion, offline):
    rows = datos[0]
    task = rows[-1]['id']
    rows[-1] = evaluacion.linea_detalle({'id_tarea': task, 'idioma': 'en', 'estado': 'error_api',
                                         'camino': 'directo', 'http': 500}, 'principal')
    rows[-2]['bloqueos_capa'] = 1
    assert rows[-1]['bloqueos_capa'] is rows[-1]['bloqueos_guardrail'] is rows[-1]['costo_usd'] is None
    assert D.main(['--informe']) == 0
    assert offline == [['--informe']]
    result = json.loads(D.COMPARACION.read_text(encoding='utf-8'))
    assert result['calidad']['exito'] == {'ronda2': 19, 'optimizado': 16, 'tareas': 20}
    assert result['tareas'][-1]['despues'] is False
    assert result['cortes_por_presupuesto']['ronda2'] == 0
    assert result['falsos_positivos']['sin_medicion'] == [task]
    assert result['falsos_positivos']['total'] == 1  # only observed blocks
    assert result['costo']['modelo_ronda2_usd'] is None
    assert result['costo']['modelo_optimizado_usd'] == 0.490253


def _gasto(usd, tokens, suffix=''):
    D.SALIDA.mkdir(exist_ok=True)
    (D.SALIDA / f'crudo_eval{suffix}.json').write_text(
        json.dumps({'gasto': {'usd': usd, 'tokens': tokens}}), encoding='utf-8')


@pytest.mark.parametrize('usd,tokens', [(1.600001, 0), (0, 2_000_001), (1.72, 2_100_000)])
def test_exige_reserva_para_todo_el_calentamiento(offline, usd, tokens):
    _gasto(0.1, 25_000, '_descartada_1')
    _gasto(max(0, usd - 0.1), max(0, tokens - 25_000))
    with pytest.raises(SystemExit, match='warm-up'):
        D.main(['--si'])
    assert not offline


@pytest.mark.parametrize('usd,tokens', [(-0.01, 0), (False, 1), (None, 1), ('0', 1), (float('nan'), 0),
                                         (float('inf'), 1), (0, -1), (0, True), (0, 1.5), (0, None)])
def test_no_se_admite_un_gasto_previo_invalido(usd, tokens, offline):
    _gasto(usd, tokens, '_descartada_1')
    with pytest.raises(SystemExit, match='spend'):
        D.main(['--si'])
    assert not offline


def test_no_se_admite_un_archivo_de_gasto_incompleto(offline):
    D.SALIDA.mkdir()
    (D.SALIDA / 'crudo_eval.json').write_text('{}', encoding='utf-8')
    with pytest.raises(SystemExit, match='spend'):
        D.main(['--si'])
    assert not offline


def test_tope_exacto_con_gasto_cero_descartado(offline):
    _gasto(0, 0, '_descartada_1')
    _gasto(1.60, 2_000_000)
    (D.SALIDA / 'other.json').write_text('{}', encoding='utf-8')
    assert D.main(['--si']) == 0
    assert offline == [['--si']]


def test_la_reserva_admite_el_limite_exacto_y_usa_los_topes_del_evaluador(offline, evaluacion, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(evaluacion, 'tareas_de_calentamiento', lambda: [{}, {}, {}])
    monkeypatch.setattr(evaluacion.C, 'limite_de_tarea', lambda: SimpleNamespace(usd=0.2, tokens=200_000))
    _gasto(0.24, 100_000, '_descartada_1')
    _gasto(1.0, 1_500_000)
    assert D.main(['--si']) == 0
    _gasto(1.000001, 1_500_000)
    with pytest.raises(SystemExit, match='warm-up'):
        D.main(['--si'])
    _gasto(1, 1_500_001)
    with pytest.raises(SystemExit, match='warm-up'):
        D.main(['--si'])
    assert D.main(['--informe']) == 0
    assert D.main([]) == 0
    assert offline == [['--si'], ['--informe'], []]


def test_simulacion_no_lee_un_detalle_viejo(offline):
    D.DETALLE.write_text('invalid', encoding='utf-8')
    assert D.main([]) == 0
    assert offline == [[]]
    assert not D.COMPARACION.exists()


@pytest.mark.parametrize('flags', [['--s'], ['--si', '--informe'], ['--other']])
def test_argumentos_invalidos_no_delegan(offline, flags):
    with pytest.raises(SystemExit):
        D.main(flags)
    assert not offline


def test_error_del_corredor_no_genera_comparacion(offline, monkeypatch):
    monkeypatch.setattr(D.linea_base(), 'main', lambda *a, **kw: 2)
    assert D.main(['--informe']) == 2
    assert not D.COMPARACION.exists()
