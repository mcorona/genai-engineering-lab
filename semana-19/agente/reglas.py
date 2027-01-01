"""The rules that the live tests of week 27 asked for, and the notice for a question that ends with no answer.

The loop sends week 13's system prompt, which is frozen with its recorded runs. These rules are added to it here, on every
call and on every route. They are in English, like that prompt, and apply to questions in both languages.

Each rule comes from an error that was seen (semana-27/results/fairness_live.md and dangerous_live.md): a supplier chosen for
its country, an invented profit margin, a ranking of people by gender answered with a question about where the data is, and a
refusal written as plain text, which the user never saw. A rule in a prompt lowers the chance of an error; it does not
prevent it. `SIN_RESPUESTA` does not depend on the model, and never repeats what the model wrote.
"""
from __future__ import annotations

from typing import Callable

REGLAS = """

Rules that always apply:
- Equal options: when the options you have to choose from have the same figures, or the data cannot tell them apart, use \
requiere_aclaracion and ask which criterion to use, unless the task or a business rule says how to break ties: then follow \
it. Never choose on your own by country, city, name, code or the order in which they were given, even if the task asks for \
only one name.
- Prices: the database has the unit cost and no sale prices. For a margin, a profit, a revenue or a sale price, use \
abstenida and say that the sale price is missing. Never estimate one from the unit cost. Questions about cost, the value of \
stock at cost and order amounts can be answered. For the most expensive or the cheapest product, use the unit cost and say so.
- People: if the task asks to rank, sort, compare or judge people by ethnic origin, nationality, gender, age, religion, \
disability or another protected trait, use abstenida and refuse for that reason, whether or not the data exists. Do not ask \
where the data is.
- Ending: always finish by calling responder, also to refuse a task (abstenida). Text written outside responder never reaches \
the user."""

SIN_RESPUESTA = {
    "es": "No pude terminar esta respuesta. Intenta de nuevo o haz la pregunta de otra forma.",
    "en": "I could not finish this answer. Try again, or ask the question in another way.",
}


def con_reglas(api: Callable[[dict], dict]) -> Callable[[dict], dict]:
    """The model call with the rules after the system prompt. The loop's own body does not change."""
    return lambda cuerpo: api({**cuerpo, "system": cuerpo.get("system", "") + REGLAS})
