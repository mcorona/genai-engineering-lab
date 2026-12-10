"""Data for test_comun_cargar.py: a module that records, as it runs, whether its own name is already in sys.modules."""
import sys

EN_SYS_MODULES = __name__ in sys.modules
