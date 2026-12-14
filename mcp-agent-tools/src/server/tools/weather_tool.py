"""Fetch live current conditions from Open-Meteo over fixed HTTPS endpoints."""

import asyncio
import math
from datetime import datetime

import httpx

GEOCODING = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
MAX_CITY = 100
TRANSIENT = {429, 500, 502, 503, 504}
CONDITIONS = {
    0: "Clear", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 53: "Moderate drizzle",
    55: "Dense drizzle", 56: "Light freezing drizzle", 57: "Dense freezing drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain", 66: "Light freezing rain",
    67: "Heavy freezing rain", 71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
    77: "Snow grains", 80: "Slight rain showers", 81: "Moderate rain showers",
    82: "Violent rain showers", 85: "Slight snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail",
}


async def fetch(client: httpx.AsyncClient, url: str, params: dict) -> dict:
    for attempt in range(3):
        try:
            response = await client.get(url, params=params, timeout=3, follow_redirects=False)
        except httpx.TransportError:
            if attempt == 2:
                raise
        else:
            if response.status_code not in TRANSIENT or attempt == 2:
                response.raise_for_status()
                if len(response.content) > 50_000:
                    raise ValueError
                payload = response.json()
                if not isinstance(payload, dict):
                    raise ValueError
                return payload
        await asyncio.sleep(0.15 * (attempt + 1))
    raise RuntimeError("Unreachable retry state")


def number(value, minimum, maximum):
    if type(value) not in (int, float) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError
    return value


async def get_current_weather(city: str, *, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    if len(city) > MAX_CITY or not city.strip() or any(ord(char) < 32 for char in city):
        return {"ok": False, "error": "Enter a valid city name up to 100 characters."}
    name, _, country_code = " ".join(city.split()).partition(",")
    country_code = country_code.strip().upper()
    if not name.strip() or (country_code and (len(country_code) != 2 or
                            not country_code.isascii() or not country_code.isalpha())):
        return {"ok": False, "error": "Use a city name or city followed by a two-letter country code."}
    params = {"name": name.strip(), "count": 1, "language": "en"}
    if country_code:
        params["countryCode"] = country_code
    try:
        async with asyncio.timeout(15), httpx.AsyncClient(transport=transport) as client:
            locations = (await fetch(client, GEOCODING, params)).get("results", [])
            if locations == []:
                return {"ok": False, "error": "City not found by Open-Meteo."}
            location = locations[0]
            data = await fetch(client, FORECAST, {
                "latitude": number(location["latitude"], -90, 90),
                "longitude": number(location["longitude"], -180, 180),
                "current": "temperature_2m,precipitation,weather_code,wind_speed_10m",
                "timezone": "GMT", "temperature_unit": "celsius",
                "wind_speed_unit": "kmh", "precipitation_unit": "mm",
            })
            current = data["current"]
            timestamp = datetime.fromisoformat(current["time"])
            if timestamp.tzinfo is not None:
                raise ValueError
            code = number(current["weather_code"], 0, 99)
            return {
                "ok": True,
                "city": str(location["name"])[:100],
                "country": str(location["country"])[:100],
                "temperature_c": number(current["temperature_2m"], -100, 70),
                "precipitation_mm": number(current["precipitation"], 0, 500),
                "precipitation_interval_seconds": number(current["interval"], 1, 3600),
                "condition": CONDITIONS.get(code, "Unknown weather code"),
                "wind_speed_kmh": number(current["wind_speed_10m"], 0, 500),
                "observation_time_utc": timestamp.isoformat() + "Z",
                "source": "Open-Meteo current conditions (weather model data)",
            }
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError, IndexError, OverflowError):
        return {"ok": False, "error": "Current Open-Meteo weather unavailable."}
