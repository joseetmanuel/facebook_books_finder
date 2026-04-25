"""Tests de value objects del dominio."""
import pytest
from app.domain.value_objects.category import normalize_category, CATEGORIES


def test_normalize_category_exact_code():
    assert normalize_category("general") == "general"
    assert normalize_category("ejercicio") == "ejercicio"
    assert normalize_category("programacion") == "programacion"


def test_normalize_category_display_name():
    assert normalize_category("Programación") == "programacion"
    assert normalize_category("Donde Comer") == "donde_comer"
    assert normalize_category("Que Ver") == "que_ver"
    assert normalize_category("Diversión") == "diversion"


def test_normalize_category_case_insensitive():
    assert normalize_category("GENERAL") == "general"
    assert normalize_category("Ejercicio") == "ejercicio"


def test_normalize_category_fallback():
    assert normalize_category("desconocido") == "general"
    assert normalize_category("") == "general"
    assert normalize_category(None) == "general"


def test_all_categories_present():
    for code in CATEGORIES:
        assert normalize_category(code) == code
