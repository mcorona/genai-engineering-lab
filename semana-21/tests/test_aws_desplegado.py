"""Offline tests for the shared deployed-account adapter factory (aws_desplegado): a fake `agentes.comparar` module
is put in sys.modules so no boto3 session or deployed stack is touched."""
from __future__ import annotations

import sys
import types

import pytest

import aws_desplegado as A


def _falso_agentes(monkeypatch, clase=None):
    """Install a fake `agentes.comparar` whose Aws records the profile it was built with; returns (Aws class,
    profiles seen)."""
    vistos = []

    class Aws:
        def __init__(self, perfil):
            vistos.append(perfil)

    modulo = types.ModuleType("agentes.comparar")
    modulo.Aws = clase or Aws
    paquete = types.ModuleType("agentes")
    paquete.comparar = modulo
    monkeypatch.setitem(sys.modules, "agentes", paquete)
    monkeypatch.setitem(sys.modules, "agentes.comparar", modulo)
    return modulo.Aws, vistos


def test_aws_de_construye_el_adaptador_con_el_perfil(monkeypatch):
    clase, vistos = _falso_agentes(monkeypatch)
    adaptador = A.aws_de("perfil-del-operador")
    assert isinstance(adaptador, clase)
    assert vistos == ["perfil-del-operador"]


def test_aws_de_propaga_el_error_del_adaptador(monkeypatch):
    class AwsQueRechaza:
        def __init__(self, perfil):
            raise ValueError("malformed profile")

    _falso_agentes(monkeypatch, AwsQueRechaza)
    with pytest.raises(ValueError, match="malformed profile"):
        A.aws_de("perfil-malo")


def test_aws_de_pone_semana_19_en_sys_path_si_falta(monkeypatch, tmp_path):
    _falso_agentes(monkeypatch)
    monkeypatch.setattr(A, "_RAIZ", tmp_path)
    monkeypatch.setattr(sys, "path", ["otro"])
    A.aws_de("perfil-x")
    assert sys.path[0] == str(tmp_path / "semana-19")


def test_aws_de_no_repite_semana_19_si_ya_esta(monkeypatch):
    _falso_agentes(monkeypatch)
    ruta = str(A._RAIZ / "semana-19")
    monkeypatch.setattr(sys, "path", ["otro", ruta])
    A.aws_de("perfil-x")
    assert sys.path == ["otro", ruta]
