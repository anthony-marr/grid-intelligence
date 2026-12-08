"""Tests for the env-overridable configuration module.

config reads os.environ at import time, so each test sets the env, reloads
the module, and the fixture restores a clean reload afterwards.
"""
from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from grid_intelligence import config

GRID_VARS = [
    "GRID_DATA_DIR", "GRID_BRONZE_DIR", "GRID_RAW_DIR", "GRID_DUCKDB_PATH",
    "GRID_BAS", "GRID_WEATHER_LAT", "GRID_WEATHER_LON", "GRID_HTTP_TIMEOUT",
]


@pytest.fixture
def reload_config(monkeypatch):
    """Reload config against the monkeypatched env; restore after the test."""
    yield importlib.reload
    monkeypatch.undo()
    importlib.reload(config)


def test_defaults(monkeypatch, reload_config):
    for var in GRID_VARS:
        monkeypatch.delenv(var, raising=False)
    cfg = reload_config(config)
    assert cfg.DATA_DIR == Path("data")
    assert cfg.BRONZE_DIR == Path("data/bronze")
    assert cfg.RAW_DIR == Path("data/raw")
    assert cfg.DUCKDB_PATH == "data/grid.duckdb"
    assert cfg.DEFAULT_BAS == ("PJM",)
    assert cfg.WEATHER_LATITUDE == pytest.approx(38.9072)
    assert cfg.WEATHER_LONGITUDE == pytest.approx(-77.0369)
    assert cfg.HTTP_TIMEOUT == 120.0


def test_data_dir_override_derives_dependent_paths(monkeypatch, reload_config):
    for var in GRID_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("GRID_DATA_DIR", "/srv/grid")
    cfg = reload_config(config)
    assert cfg.DATA_DIR == Path("/srv/grid")
    assert cfg.BRONZE_DIR == Path("/srv/grid/bronze")
    assert cfg.RAW_DIR == Path("/srv/grid/raw")
    assert cfg.DUCKDB_PATH == "/srv/grid/grid.duckdb"


def test_layer_dirs_override_independently(monkeypatch, reload_config):
    for var in GRID_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("GRID_DATA_DIR", "/srv/grid")
    monkeypatch.setenv("GRID_BRONZE_DIR", "/elsewhere/bronze")
    cfg = reload_config(config)
    assert cfg.BRONZE_DIR == Path("/elsewhere/bronze")
    assert cfg.RAW_DIR == Path("/srv/grid/raw")  # still derived from DATA_DIR


def test_bas_list_is_split_and_stripped(monkeypatch, reload_config):
    monkeypatch.setenv("GRID_BAS", " pjm,,ercot , CISO")
    cfg = reload_config(config)
    assert cfg.DEFAULT_BAS == ("pjm", "ercot", "CISO")


def test_weather_coords_and_timeout_parse_as_floats(monkeypatch, reload_config):
    monkeypatch.setenv("GRID_WEATHER_LAT", "41.5")
    monkeypatch.setenv("GRID_WEATHER_LON", "-81.7")
    monkeypatch.setenv("GRID_HTTP_TIMEOUT", "5")
    cfg = reload_config(config)
    assert cfg.WEATHER_LATITUDE == 41.5
    assert cfg.WEATHER_LONGITUDE == -81.7
    assert cfg.HTTP_TIMEOUT == 5.0
