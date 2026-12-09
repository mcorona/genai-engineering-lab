"""CloudWatch custom widget: the AWS Budget semana19, actual and forecast (week 20, activity 9, option c).

DescribeBudget is read when the dashboard loads; no custom metric. The output never carries the account id that
CloudWatch passes in widgetContext, nor an error's details. Inline code (CloudFormation ZipFile): under 4,096 chars."""
import math

import boto3

PRESUPUESTO = "semana19"
DOC = "```yaml\n{}\n```\nThe AWS Budget semana19: its limit, actual and forecast spend this month."
NO_HAY = "not available yet"
_cliente = None


def _budgets():
    global _cliente
    if _cliente is None:
        _cliente = boto3.client("budgets")
    return _cliente


def importe(gasto):
    """'12.35 USD' from a Spend; None unless the unit is USD and the amount a finite number >= 0."""
    try:
        valor = float(gasto["Amount"])
    except (KeyError, TypeError, ValueError):
        return None
    if gasto.get("Unit") != "USD" or not math.isfinite(valor) or valor < 0:
        return None
    return f"{valor:.2f} USD"


def texto(presupuesto):
    calculado = presupuesto.get("CalculatedSpend") or {}
    filas = (("Limit", presupuesto.get("BudgetLimit")), ("Actual", calculado.get("ActualSpend")),
             ("Forecast", calculado.get("ForecastedSpend")))
    tabla = "\n".join(f"| {n} | {importe(g) or NO_HAY} |" for n, g in filas)
    return (f"| Budget `{PRESUPUESTO}` | This month |\n|---|---|\n{tabla}\n\n"
            "AWS Budgets updates these figures up to three times a day.")


def handler(event, context):
    if event.get("describe"):
        return DOC
    cuenta = context.invoked_function_arn.split(":")[4]
    try:
        r = _budgets().describe_budget(AccountId=cuenta, BudgetName=PRESUPUESTO)
        return {"markdown": texto(r["Budget"])}
    except Exception:  # noqa: BLE001 - fail closed: the dashboard shows no detail of the error
        return {"markdown": "The budget could not be read."}
