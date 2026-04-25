"""Configuración global de pytest."""
import pytest


# Asyncio mode: auto (requiere pytest-asyncio>=0.21)
def pytest_configure(config):
    config.addinivalue_line(
        "markers", "asyncio: mark test as async"
    )
