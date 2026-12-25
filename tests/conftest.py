"""Ningún test sale a la red: /ruta pide siempre el horario de Fuenlabrada."""

import pytest
import requests

from backend import fuenlabrada


@pytest.fixture(autouse=True)
def fuenlabrada_sin_red(monkeypatch):
    def caida(*_, **__):
        raise requests.ConnectionError("sin red en los tests")

    monkeypatch.setattr(fuenlabrada._sesion, "get", caida)
    monkeypatch.setattr(fuenlabrada, "_cache", {})
    monkeypatch.setattr(fuenlabrada, "_fallos", {})
    fuenlabrada._patrones.cache_clear()
