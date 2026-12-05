"""Tests for the grid-ingest CLI (arg parsing and source dispatch)."""
from __future__ import annotations

import datetime as dt

import pytest

from grid_intelligence import ingest
from grid_intelligence.sources import eia930, nrc, weather


def test_date_parses_iso():
    assert ingest._date("2026-07-01") == dt.date(2026, 7, 1)


def test_inverted_range_is_rejected(capsys):
    with pytest.raises(SystemExit) as exc:
        ingest.main(
            ["all", "--start", "2026-12-05", "--end", "2026-12-01"])
    assert exc.value.code == 2
    assert "--start must not be after --end" in capsys.readouterr().err


def test_dispatch_all_calls_every_source(monkeypatch, tmp_path):
    calls = {}
    monkeypatch.setattr(
        eia930, "ingest",
        lambda start, end, bas, raw_dir, bronze_dir: calls.setdefault(
            "eia930", (start, end, bas, raw_dir, bronze_dir)) or [])
    monkeypatch.setattr(
        nrc, "ingest",
        lambda start, end, bronze_dir: calls.setdefault(
            "nrc", (start, end, bronze_dir)) or [])
    monkeypatch.setattr(
        weather, "ingest",
        lambda start, end, dest_dir: calls.setdefault(
            "weather", (start, end, dest_dir)) or tmp_path / "w.parquet")

    ingest.main(
        ["all", "--start", "2026-07-01", "--end", "2026-07-02",
         "--ba", " pjm,ercot ", "--bronze-dir", str(tmp_path / "b"),
         "--raw-dir", str(tmp_path / "r")])

    assert calls["eia930"] == (dt.date(2026, 7, 1), dt.date(2026, 7, 2),
                               ("PJM", "ERCOT"),
                               tmp_path / "r", tmp_path / "b")
    assert calls["nrc"] == (dt.date(2026, 7, 1), dt.date(2026, 7, 2),
                            tmp_path / "b")
    assert calls["weather"] == (dt.date(2026, 7, 1), dt.date(2026, 7, 2),
                                tmp_path / "b")


def test_dispatch_single_source_only(monkeypatch, tmp_path):
    monkeypatch.setattr(
        nrc, "ingest",
        lambda *a: pytest.fail("nrc.ingest should not run"))
    monkeypatch.setattr(
        weather, "ingest",
        lambda *a, **k: pytest.fail("weather.ingest should not run"))
    seen = {}
    monkeypatch.setattr(
        eia930, "ingest",
        lambda start, end, bas, raw_dir, bronze_dir: seen.setdefault(
            "bas", bas) or [])
    ingest.main(
        ["eia930", "--start", "2026-01-01", "--end", "2026-01-31",
         "--ba", "pjm"])
    assert seen["bas"] == ("PJM",)


def test_end_defaults_to_today(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(
        nrc, "ingest",
        lambda start, end, bronze_dir: seen.update(end=end) or [])
    ingest.main(["nrc", "--start", "2026-12-01"])
    assert seen["end"] == dt.date.today()
