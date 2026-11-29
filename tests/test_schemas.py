"""Tests for the Pydantic row models: validation, normalization, bounds."""
import datetime as dt

import pytest
from pydantic import ValidationError

from grid_intelligence.schemas import (
    Eia930BalanceRow,
    NrcReactorStatusRow,
    WeatherHourRow,
)


def test_ba_is_stripped_and_uppercased():
    row = Eia930BalanceRow(
        balancing_authority="  pjm ",
        data_date="2026-11-01",
        hour_ending_utc="2026-11-01T05:00:00Z",
    )
    assert row.balancing_authority == "PJM"
    assert row.data_date == dt.date(2026, 11, 1)
    assert row.hour_ending_utc == dt.datetime(
        2026, 11, 1, 5, 0, tzinfo=dt.timezone.utc
    )


def test_empty_ba_is_rejected():
    with pytest.raises(ValidationError):
        Eia930BalanceRow(
            balancing_authority="   ",
            data_date="2026-11-01",
            hour_ending_utc="2026-11-01T05:00:00Z",
        )


def test_eia930_optional_generation_fields_default_to_none():
    row = Eia930BalanceRow(
        balancing_authority="PJM",
        data_date="2026-11-01",
        hour_ending_utc="2026-11-01T05:00:00Z",
        demand_mw=81234.5,
    )
    assert row.demand_mw == 81234.5
    assert row.net_generation_mw is None
    assert row.ng_solar_mw is None


def test_nrc_power_pct_accepts_bounds():
    for pct in (0, 120):
        row = NrcReactorStatusRow(
            report_date="2026-11-01", unit="Unit 1", power_pct=pct
        )
        assert row.power_pct == pct


def test_nrc_power_pct_rejects_out_of_bounds():
    for pct in (-1, 121):
        with pytest.raises(ValidationError):
            NrcReactorStatusRow(
                report_date="2026-11-01", unit="Unit 1", power_pct=pct
            )


def test_nrc_optional_fields_default_to_none():
    row = NrcReactorStatusRow(report_date="2026-11-01", unit="Unit 1")
    assert row.power_pct is None
    assert row.reason_or_comment is None
    assert row.scrams is None


def test_weather_temperature_is_nullable():
    row = WeatherHourRow(ts_utc="2026-11-01T04:00:00Z", temperature_c=None)
    assert row.temperature_c is None
    row = WeatherHourRow(ts_utc="2026-11-01T04:00:00Z")
    assert row.temperature_c is None


def test_weather_row_parses_numeric_temperature():
    row = WeatherHourRow(ts_utc="2026-11-01T04:00:00Z", temperature_c="7.5")
    assert row.temperature_c == 7.5
