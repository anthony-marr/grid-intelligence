import asyncio
import importlib
import json
import os

import pytest


@pytest.fixture(scope="module")
def server(duckdb_path):
    os.environ["GRID_DUCKDB_PATH"] = str(duckdb_path)
    import grid_intelligence.config as config
    importlib.reload(config)
    import grid_intelligence.mcp_server as mcp_server
    importlib.reload(mcp_server)
    return mcp_server.create_server()


def call(server, name, **args):
    result = asyncio.run(server.call_tool(name, args))
    # Depending on the mcp version, call_tool returns the content blocks,
    # or (content blocks, structured result). Tool output is JSON text.
    blocks = result[0] if isinstance(result, tuple) else result
    return json.loads(blocks[0].text)


def test_exposes_the_five_tools(server):
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert names == {"get_fuel_mix", "get_carbon_intensity",
                     "get_reactor_fleet_status",
                     "get_reactor_capacity_factors", "get_demand_vs_weather"}


def test_fuel_mix_uppercases_ba(server):
    out = call(server, "get_fuel_mix", ba="pjm")
    assert out["ba"] == "PJM" and out["rows"]


def test_fuel_mix_unknown_ba_is_empty(server):
    assert call(server, "get_fuel_mix", ba="NOPE")["rows"] == []


def test_carbon_intensity_includes_factors(server):
    out = call(server, "get_carbon_intensity", ba="PJM")
    assert out["factors_kg_co2_per_mwh"]["coal"] == 1025.0
    assert out["rows"] and out["rows"][0]["kg_co2_per_mwh"] > 0


def test_reactor_fleet_status_lists_reactors(server):
    rows = call(server, "get_reactor_fleet_status")["rows"]
    assert len(rows) == 4
    outage = next(row for row in rows if row["unit"] == "Calvert Cliffs 2")
    assert outage["power_pct"] == 0
    assert outage["down_date"] == "10/30/2026"
    assert outage["reason_or_comment"] == "Refueling Outage"


def test_reactor_capacity_factors_includes_minimum_report_days(server):
    # The fixture contains one NRC report. A one-day minimum is inclusive.
    rows = call(server, "get_reactor_capacity_factors", min_days=1)["rows"]
    assert [row["avg_power_pct"] for row in rows] == [0, 87, 100, 100]
    assert all(row["days_reported"] == 1 for row in rows)
    assert rows[0]["days_at_zero"] == 1
    assert call(server, "get_reactor_capacity_factors", min_days=2)["rows"] == []


def test_days_out_of_range_is_rejected(server):
    with pytest.raises(Exception) as exc:
        call(server, "get_carbon_intensity", ba="PJM", days=0)
    assert "days" in str(exc.value)


def test_demand_vs_weather_filters_to_one_ba(server, duckdb_path):
    # The mart holds one row per BA per day; without a ba filter the tool
    # would interleave BAs on the same date. Seed a second BA to prove the
    # filter.
    import duckdb
    con = duckdb.connect(str(duckdb_path))
    con.execute(
        "insert into agg_demand_vs_weather_daily "
        "select 'ERCO', data_date, avg_demand_mw, peak_demand_mw, "
        "avg_temp_c, min_temp_c, max_temp_c from agg_demand_vs_weather_daily")
    con.close()
    out = call(server, "get_demand_vs_weather", ba="pjm")
    assert out["ba"] == "PJM" and out["rows"]
    assert all(r["data_date"] == "2026-11-01" for r in out["rows"])
    assert len(out["rows"]) == 1  # PJM only, not one row per BA
    assert call(server, "get_demand_vs_weather", ba="NOPE")["rows"] == []
