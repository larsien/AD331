import httpx
import pytest

from src.server.tools.math_tool import calculate_expression
from src.server.tools.sql_tool import query_database
from src.server.tools.weather_tool import FORECAST, GEOCODING, get_current_weather


def test_sql_read_accuracy():
    result = query_database("""
        SELECT o.order_id, o.sku, o.quantity, o.order_value_cents, i.available_quantity,
               o.shipping_insurance_rate, o.currency
        FROM orders AS o JOIN inventory AS i
          ON o.sku=i.sku AND o.dispatch_city=i.warehouse_city
        WHERE o.order_id=4492 AND i.warehouse_city='Seattle'
    """)
    assert result["ok"] and not result["truncated"]
    assert result["rows"] == [(4492, "SKU-90210", 24, 600000, 45, 0.035, "USD")]
    assert sum(query_database(f"SELECT COUNT(*) FROM {table}")["rows"][0][0]
               for table in ("orders", "inventory", "products", "customers")) >= 20


@pytest.mark.parametrize(("limit", "truncated"), [(49, False), (50, False), (51, True)])
def test_sql_row_limit_metadata(limit, truncated):
    result = query_database(f"SELECT a.sku FROM inventory a CROSS JOIN inventory b LIMIT {limit}")
    assert result["ok"] and len(result["rows"]) == min(limit, 50)
    assert result["truncated"] is truncated


@pytest.mark.parametrize(("expression", "value"), [
    ("2 + 3 * (4 - 1) ** 2", 29), ("600000 / 100 * 3.5 / 100", 210),
    ("0.1 + 0.2", 0.3), ("-10 % 3 + +2", 4), ("2 ** 3 ** 2", 512),
])
def test_arithmetic_precedence_and_precision(expression, value):
    assert calculate_expression(expression) == {"ok": True, "result": pytest.approx(value)}


def weather_response(request):
    if str(request.url).startswith(GEOCODING):
        assert request.url.params["name"] == "Seattle"
        assert request.url.params["countryCode"] == "US"
        return httpx.Response(200, json={"results": [{
            "longitude": -122.33, "latitude": 47.61, "name": "Seattle", "country": "United States",
        }]})
    assert str(request.url).startswith(FORECAST)
    assert request.url.params["timezone"] == "GMT"
    assert set(request.url.params["current"].split(",")) == {
        "temperature_2m", "precipitation", "weather_code", "wind_speed_10m",
    }
    return httpx.Response(200, json={"current": {
        "time": "2026-12-13T05:00", "interval": 900, "temperature_2m": 6.5,
        "precipitation": 0.5, "weather_code": 61, "wind_speed_10m": 11.0,
    }})


async def test_mocked_open_meteo_integration():
    result = await get_current_weather(" Seattle , us ", transport=httpx.MockTransport(weather_response))
    assert result == {
        "ok": True, "city": "Seattle", "country": "United States", "temperature_c": 6.5,
        "precipitation_mm": 0.5, "precipitation_interval_seconds": 900, "condition": "Slight rain",
        "wind_speed_kmh": 11.0, "observation_time_utc": "2026-12-13T05:00:00Z",
        "source": "Open-Meteo current conditions (weather model data)",
    }


@pytest.mark.parametrize("failures", [1, 3])
async def test_weather_rate_limit(failures):
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) <= failures:
            return httpx.Response(429, headers={"Retry-After": "120"})
        return weather_response(request)

    result = await get_current_weather("Seattle, US", transport=httpx.MockTransport(handler))
    assert result["ok"] is (failures == 1)
    assert len(calls) == 3


async def test_weather_timeouts_are_bounded_and_sanitized():
    calls = []

    def handler(request):
        calls.append(request)
        assert request.extensions["timeout"]["read"] == 3
        raise httpx.ReadTimeout("private transport details")

    result = await get_current_weather("Seattle", transport=httpx.MockTransport(handler))
    assert result == {"ok": False, "error": "Current Open-Meteo weather unavailable."}
    assert len(calls) == 3


@pytest.mark.parametrize(("fixture", "error"), [
    ({"results": []}, "City not found by Open-Meteo."),
    ({"results": [{"latitude": "bad"}]}, "Current Open-Meteo weather unavailable."),
])
async def test_weather_unavailable(fixture, error):
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=fixture))
    assert await get_current_weather("Seattle", transport=transport) == {"ok": False, "error": error}
