"""Compare the normal-mode golden tasks to weeks 20 and 17; simulate unless explicitly requested.

The two warm-ups count toward the run caps but not the paired quality, blocking or cost
comparison. The raw run retains the complete spend, including warm-up, for accounting.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from decimal import Decimal
from pathlib import Path

S21 = Path(__file__).absolute().parents[1]
S20 = S21.parent / 'semana-20'
S19 = S21.parent / 'semana-19'
if str(S19) not in sys.path:
    sys.path.append(str(S19))

from comun.cargar import cargar

SALIDA = S21 / 'resultados' / 'dorado_ronda2'
DETALLE = SALIDA.with_name('dorado_ronda2_detalle.jsonl')
COMPARACION = SALIDA.with_name('dorado_ronda2_comparacion.json')
TOPE_USD = 1.84
TOPE_TOKENS = 2_200_000
TAREAS = 20
EXIGIR = {'PRESUPUESTO_TAREA': 'techo_semana20', 'CACHE_PROMPT': 'historial', 'CACHE_TTL': None,
          'RUTEO': None, 'TRAZAS_OTLP': None, 'CAMINO_HERRAMIENTAS': 'directo', 'RED_TEAM': None}
CODIGO_AGENTE = tuple(sorted(p.relative_to(S19).as_posix() for p in (S19 / 'agente').glob('*.py')))


def linea_base():
    return cargar('linea_base_ronda2', S20 / 'linea_base' / 'corrida.py')


def _optimizado():
    # Week 20 prepends week 19 to sys.path. Keep that precedence local to its import.
    previous = sys.path.copy()
    try:
        return cargar('optimizado_ronda2', S20 / 'optimizado' / 'corrida.py')
    finally:
        sys.path[:] = previous


OPT = _optimizado()


def corrida(LB):
    if not CODIGO_AGENTE:
        raise ValueError('no local agent sources to verify')
    prediction = json.loads(OPT.PREDICCION.read_text(encoding='utf-8'))['por_consulta']
    expected = prediction['escenarios'][prediction['central']]['con_calentamiento_usd']
    return LB.Corrida(salida=SALIDA, detalle=DETALLE, tope_usd=TOPE_USD, tope_tokens=TOPE_TOKENS,
                      costo_esperado_tarea=expected / OPT.TAREAS_CON_CALENTAMIENTO,
                      exigir=EXIGIR, codigo_al_dia=CODIGO_AGENTE)


def _gasto_previo(path: Path) -> tuple[Decimal, int]:
    try:
        spend = json.loads(path.read_text(encoding='utf-8'), parse_float=Decimal)['gasto']
        usd, tokens = spend['usd'], spend['tokens']
        if type(usd) not in (int, Decimal) or not Decimal(usd).is_finite() or usd < 0:
            raise ValueError
        if type(tokens) is not int or tokens < 0:
            raise ValueError
        return Decimal(usd), tokens
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise SystemExit('invalid previous spend; no task is sent') from exc


def _exigir_calentamiento(run, evaluator):
    """The baseline checks concurrent tasks individually, so reserve the full batch first."""
    count = len(evaluator.tareas_de_calentamiento())
    limit = evaluator.C.limite_de_tarea()
    usd = count * Decimal(str(limit.usd))
    tokens = count * limit.tokens
    if run.salida.exists():
        for path in run.salida.iterdir():
            if path.match('crudo_eval*.json'):
                prior_usd, prior_tokens = _gasto_previo(path)
                usd += prior_usd
                tokens += prior_tokens
    if usd > Decimal(str(run.tope_usd)) or tokens > run.tope_tokens:
        raise SystemExit('insufficient budget for the full warm-up; no task is sent')


def _principales(rows: list[dict]) -> dict:
    main = {}
    for row in rows:
        if row['fase'] == 'calentamiento':
            continue
        if row['fase'] != 'principal' or row['id'] in main or type(row['exito']) is not bool:
            raise ValueError('invalid or duplicate golden task')
        if row['estado'] in ('no_corrida', 'error_api') and row['exito']:
            raise ValueError('a failed or skipped task cannot be successful')
        main[row['id']] = row
    return main


def _costo(row: dict) -> float:
    if row['estado'] == 'no_corrida':
        return 0
    value = row['costo_usd']
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError('invalid golden task cost')
    return value


def _bloqueos(rows: dict, key: str) -> set[str]:
    blocked = set()
    for task, row in rows.items():
        count = row[key]
        if type(count) is not int or count < 0:
            raise ValueError('invalid block count')
        if count:
            blocked.add(task)
    return blocked


def _falsos_positivos(rows: dict) -> dict:
    """Count affected tasks, not decisions: a task blocked twice contributes once."""
    measured = {i: row for i, row in rows.items() if row['estado'] not in ('error_api', 'no_corrida')}
    layer = _bloqueos(measured, 'bloqueos_capa')
    guardrail = _bloqueos(measured, 'bloqueos_guardrail')
    result = {'tareas_con_bloqueo_capa': len(layer), 'tareas_con_bloqueo_guardrail': len(guardrail),
              'total': len(layer | guardrail)}
    if len(measured) != len(rows):
        result['sin_medicion'] = sorted(rows.keys() - measured.keys())
    return result


def _cortes(rows: dict) -> int:
    return sum(row['estado'] in ('limite_alcanzado', 'no_corrida') for row in rows.values())


def _calidad(after, before, semana17, regla):
    scores = {'ronda2': sum(after.values()), 'optimizado': sum(before.values()), 'tareas': len(after)}
    comparisons = {'vs_optimizado': OPT._regla(after, before, regla),
                   'vs_semana17': OPT._regla(after, semana17, regla)}
    return {'exito': scores, 'regla_semana10': comparisons}


def _tareas(after, before):
    return [{'id': task, 'antes': before[task], 'despues': success, 'cambio': success - before[task]}
            for task, success in after.items()]


def _total_usd(rows):
    if any(row['estado'] == 'error_api' for row in rows.values()):
        return None  # No model span: the full cost cannot be inferred from the other tasks.
    return round(sum(_costo(row) for row in rows.values()), 6)


def comparar(ronda2, optimizado, semana17, regla) -> dict:
    """Apply the same week 10 rule to each complete pair, never a smaller intersection."""
    current, baseline = _principales(ronda2), _principales(optimizado)
    if len(current) != TAREAS or not current.keys() == baseline.keys() == semana17.keys():
        raise ValueError('golden runs must cover the same 20 tasks')
    after = {i: r['exito'] for i, r in current.items()}
    before = {i: r['exito'] for i, r in baseline.items()}
    quality = _calidad(after, before, semana17, regla)
    regression = any(r['regresion'] for groups in quality['regla_semana10'].values() for r in groups.values())
    return {'calidad': quality, 'regresion': regression, 'tareas': _tareas(after, before),
            'cortes_por_presupuesto': {'ronda2': _cortes(current), 'optimizado': _cortes(baseline)},
            'falsos_positivos': _falsos_positivos(current),
            'costo': {'modelo_ronda2_usd': _total_usd(current), 'modelo_optimizado_usd': _total_usd(baseline)}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--si', '--yes', action='store_true', help='run the golden tasks')
    modes.add_argument('--informe', '--report', action='store_true', help='rebuild locally from saved results')
    args = parser.parse_args(argv)
    lb = linea_base()
    flags = ['--si'] if args.si else (['--informe'] if args.informe else [])
    run = corrida(lb)
    if args.si:
        _exigir_calentamiento(run, lb._eval_aws())
    status = lb.main(flags, corrida=run)
    if status or not flags:
        return status
    evaluator = lb._eval_aws()
    result = comparar(OPT._jsonl(DETALLE), OPT._jsonl(OPT.DETALLE),
                      evaluator.linea_base_semana17(), evaluator.regla_semana10)
    print(evaluator.escribir(COMPARACION.name, result, carpeta=COMPARACION.parent))
    return status


if __name__ == '__main__':
    raise SystemExit(main())
