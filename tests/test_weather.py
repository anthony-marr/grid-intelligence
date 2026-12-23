import datetime as dt

import duckdb
import pytest

from grid_intelligence.sources import weather


def test_parse_archive_payload():
    payload = {"hourly": {"time": ["2026-11-01T00:00", "2026-11-01T01:00"],
                          "temperature_2m": [7.5, 6.8]}}
    rows = weather.parse_archive_payload(payload)
    assert len(rows) == 2
    assert rows[0].ts_utc == dt.datetime(2026, 11, 1, 0, 0)
    assert rows[0].temperature_c == 7.5


def test_parse_archive_payload_empty():
    with pytest.raises(ValueError):
        weather.parse_archive_payload({"hourly": {"time": [], "temperature_2m": []}})


def test_parse_archive_payload_missing_temperature():
    # Open-Meteo returns null for a missing hour; it must land as None,
    # not fail validation of the whole payload.
    payload = {"hourly": {"time": ["2026-11-01T00:00", "2026-11-01T01:00"],
                          "temperature_2m": [7.5, None]}}
    rows = weather.parse_archive_payload(payload)
    assert len(rows) == 2
    assert rows[0].temperature_c == 7.5
    assert rows[1].temperature_c is None


@pytest.mark.parametrize("temps", [[7.5], [7.5, 6.8, 6.0]])
def test_parse_archive_payload_rejects_unequal_hourly_arrays(temps):
    payload = {"hourly": {"time": ["2026-11-01T00:00", "2026-11-01T01:00"],
                          "temperature_2m": temps}}
    with pytest.raises(ValueError, match="different lengths"):
        weather.parse_archive_payload(payload)


def test_ingest_fixture_preserves_missing_temperature_in_parquet(monkeypatch, tmp_path):
    def unexpected_fetch(*args, **kwargs):
        pytest.fail("Ingest with a supplied payload must not fetch weather")

    monkeypatch.setattr(weather, "fetch_hourly_temperature", unexpected_fetch)
    day = dt.date(2026, 11, 1)
    payload = {"hourly": {"time": ["2026-11-01T02:00", "2026-11-01T03:00"],
                          "temperature_2m": [None, 0.0]}}
    path = weather.ingest(day, day, latitude=38.9, longitude=-77.0,
                          dest_dir=tmp_path, payload=payload)
    assert path == tmp_path / "weather_hourly" / "38.9_-77.0_2026-11-01_2026-11-01.parquet"
    with duckdb.connect() as con:
        assert con.execute(
            "select ts_utc, temperature_c from read_parquet(?) order by ts_utc",
            [str(path)],
        ).fetchall() == [(dt.datetime(2026, 11, 1, 2), None),
                         (dt.datetime(2026, 11, 1, 3), 0.0)]
