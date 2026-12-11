"""Data for test_comun_constante.py: literals the reader returns, and proof it never runs this file."""

ENTERO = 42
TEXTO = "hola"
LISTA = [1, 2, 3]
TUPLA = (1, "dos")
PRIMERA = 1
PRIMERA = 2
LLAMADA = len("x")

raise RuntimeError("the reader parses this file, it does not run it")
