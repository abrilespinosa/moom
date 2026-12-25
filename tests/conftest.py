"""Ningún test sale a la red: ni al horario de Fuenlabrada ni a los avisos de la EMT."""

import pytest
import requests

from backend import emt_avisos, fuenlabrada


@pytest.fixture(autouse=True)
def avisos_de_la_emt_sin_red(monkeypatch):
    monkeypatch.setattr(emt_avisos, "obtener_avisos", list)


@pytest.fixture(autouse=True)
def fuenlabrada_sin_red(monkeypatch):
    def caida(*_, **__):
        raise requests.ConnectionError("sin red en los tests")

    monkeypatch.setattr(fuenlabrada._sesion, "get", caida)
    monkeypatch.setattr(fuenlabrada, "_cache", {})
    monkeypatch.setattr(fuenlabrada, "_fallos", {})
    fuenlabrada._patrones.cache_clear()
