import httpx

from src.server.tools.math_tool import calculate
from src.server.tools.sql_tool import read_query
from src.server.tools.weather_tool import weather

def test_sql_read_returns_seeded_inventory():
    result = read_query("SELECT sku, quantity FROM orders WHERE order_id = 4601")
    assert result["columns"] == ["sku", "quantity"]
    assert result["rows"] == [["AUDIO-001", 3]]

def test_math_precision():
    assert calculate("2 + 3 * (4 - 1) ** 2") == {"result": "29"}
    assert calculate("0.1 + 0.2") == {"result": "0.3"}

async def test_mocked_weather_output(monkeypatch):
    monkeypatch.delenv("WEATHER_MODE", raising=False)
    def response(req):
        if req.url.path.endswith("search"):
            assert req.url.params["name"] == "Seattle"
            return httpx.Response(200, json={"results": [
                {"name": "Seattle", "admin1": "Washington", "latitude": 47.6, "longitude": -122.3}
            ]})
        assert "wind_speed_10m" in req.url.params["current"]
        return httpx.Response(200, json={"current": {
            "time": "2026-11-10T12:00", "temperature_2m": 11.5,
            "precipitation": 0.6, "weather_code": 61, "wind_speed_10m": 13.0,
        }})
    result = await weather(" Seattle,  Washington ", httpx.MockTransport(response))
    assert result["source"] == "Open-Meteo"
    assert result["temperature_c"] == 11.5
    assert result["precipitation_mm"] == 0.6

async def test_weather_rate_limit(monkeypatch):
    monkeypatch.delenv("WEATHER_MODE", raising=False)
    transport = httpx.MockTransport(lambda request: httpx.Response(429))
    assert "rate limit" in (await weather("Seattle", transport))["error"]
