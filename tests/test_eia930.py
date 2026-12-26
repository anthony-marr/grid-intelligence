import datetime as dt
from pathlib import Path

import duckdb
import pytest

from grid_intelligence.sources import eia930

FIXTURES = Path(__file__).parent / "data"


def test_halves_for_range():
    assert eia930.halves_for_range(dt.date(2026, 3, 1), dt.date(2026, 4, 1)) == [
        (2026, "Jan_Jun")]
    assert eia930.halves_for_range(dt.date(2025, 6, 30), dt.date(2026, 7, 1)) == [
        (2025, "Jan_Jun"), (2025, "Jul_Dec"), (2026, "Jan_Jun"),
        (2026, "Jul_Dec")]


def test_ingest_balance_csv_filters_and_sums(tmp_path):
    dest = eia930.ingest_balance_csv(
        FIXTURES / "sample_eia930_balance.csv", ("PJM",), tmp_path)
    cur = duckdb.connect().execute(
        f"SELECT * FROM read_parquet('{dest}') ORDER BY hour_ending_utc")
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, row)) for row in cur.fetchall()]
    assert len(rows) == 2  # ERCO row filtered out
    first = rows[0]
    assert first["balancing_authority"] == "PJM"
    assert first["data_date"] == dt.date(2026, 11, 1)
    assert first["hour_ending_utc"] == dt.datetime(2026, 11, 1, 5, 0)
    # solar with + without integrated battery storage are summed
    assert first["ng_solar_mw"] == 15.0
    assert first["ng_wind_mw"] == 1500.0
    # battery + other + unknown storage are summed
    assert first["ng_battery_storage_mw"] == 50.0


def test_ingest_replays_a_cached_half_year_without_network(monkeypatch, tmp_path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    cached = raw_dir / "EIA930_BALANCE_2026_Jul_Dec.csv"
    cached.write_bytes((FIXTURES / "sample_eia930_balance.csv").read_bytes())

    def unexpected_download(*args, **kwargs):
        pytest.fail("Ingest should use the existing raw CSV")

    monkeypatch.setattr(eia930.httpx, "stream", unexpected_download)
    day = dt.date(2026, 11, 1)
    dest_dir = tmp_path / "bronze"
    paths = eia930.ingest(day, day, ("erco",), raw_dir, dest_dir)
    assert paths == [dest_dir / "eia930_balance" / (cached.stem + ".parquet")]
    with duckdb.connect() as con:
        rows = con.read_parquet(str(paths[0])).project("balancing_authority, demand_mw")
        assert rows.fetchall() == [("ERCO", 39500.0)]


def test_ingest_balance_csv_rejects_no_matching_authorities(tmp_path):
    with pytest.raises(ValueError, match="no rows for BAs"):
        eia930.ingest_balance_csv(
            FIXTURES / "sample_eia930_balance.csv", ("MISSING",), tmp_path)


def test_failed_ingest_keeps_the_previous_parquet(tmp_path):
    csv_path = FIXTURES / "sample_eia930_balance.csv"
    dest = eia930.ingest_balance_csv(csv_path, ("PJM",), tmp_path)
    before = dest.read_bytes()

    with pytest.raises(ValueError, match="no rows for BAs"):
        eia930.ingest_balance_csv(csv_path, ("MISSING",), tmp_path)

    assert dest.read_bytes() == before
    assert list(dest.parent.iterdir()) == [dest]
