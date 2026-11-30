"""The environment variables the stack sets to choose the agent's behaviour. Absent means the default.

They live in this module, with no imports, so code that must not load the agent's dependencies (the tests' conftest,
which also runs in the CI job that installs only CDK) can name them. construccion.py imports them from here.
"""
PRESUPUESTO_TAREA = "PRESUPUESTO_TAREA"   # week 20: semana17 (default, week 17 calibration) | techo_semana20
CACHE_PROMPT = "CACHE_PROMPT"             # one of construccion.MODOS_CACHE (absent: the default)
RUTEO = "RUTEO"                           # one of construccion.MODOS_RUTEO (absent: the default)
PERILLAS_DEL_STACK = (PRESUPUESTO_TAREA, CACHE_PROMPT, RUTEO)
