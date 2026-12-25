"""Ningún test sale a la red: tampoco a los avisos de la EMT, que pide /incidencias."""

import pytest

from backend import emt_avisos


@pytest.fixture(autouse=True)
def avisos_de_la_emt_sin_red(monkeypatch):
    monkeypatch.setattr(emt_avisos, "obtener_avisos", list)
