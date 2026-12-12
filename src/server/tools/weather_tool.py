"""Look up current conditions using fixed Open-Meteo HTTPS endpoints."""
from datetime import datetime
import os
import re

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

FIELDS = "temperature_2m,precipitation,weather_code,wind_speed_10m"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"

class Place(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    name: str = Field(max_length=100)
    admin1: str = Field(default="", max_length=100)

class Conditions(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    time: datetime
    temperature_2m: float = Field(ge=-100, le=100)
    precipitation: float = Field(ge=0, le=1000)
    weather_code: int = Field(ge=0, le=99)
    wind_speed_10m: float = Field(ge=0, le=500)

def clean_name(text: str) -> str:
    return "".join(char for char in text if char.isalnum() or char in " -.'").strip()

async def weather(city: str, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    """Normalize a city, validate upstream data, and expose numeric observations."""
    city = " ".join(city.split())
    if not 2 <= len(city) <= 65 or not re.fullmatch(r"[\w .,'-]+", city):
        return {"error": "Enter a city name, optionally followed by a region."}
    if os.getenv("WEATHER_MODE") == "fixture":
        return {"source": "offline fixture", "location": city, "time": "fictional sample",
                "temperature_c": 11.5, "precipitation_mm": 0.6, "weather_code": 61,
                "wind_kmh": 13.0}
    name, _, region = city.partition(",")
    try:
        async with httpx.AsyncClient(timeout=5, transport=transport, follow_redirects=False) as http:
            response = await http.get(GEOCODE, params={"name": name.strip(), "count": 10, "language": "en"})
            response.raise_for_status()
            places = [Place.model_validate(item) for item in response.json().get("results", [])]
            matching = [place for place in places if not region.strip() or
                        place.admin1.casefold() == region.strip().casefold()]
            if not matching:
                return {"error": "City or region was not found."}
            place = matching[0]
            response = await http.get(FORECAST, params={"latitude": place.latitude,
                                      "longitude": place.longitude, "current": FIELDS, "timezone": "UTC"})
            response.raise_for_status()
            current = Conditions.model_validate(response.json().get("current"))
        return {"source": "Open-Meteo", "location": clean_name(place.name),
                "time_utc": current.time.isoformat(), "temperature_c": current.temperature_2m,
                "precipitation_mm": current.precipitation, "weather_code": current.weather_code,
                "wind_kmh": current.wind_speed_10m}
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 429:
            return {"error": "Weather provider rate limit reached. Try again later."}
        return {"error": "Weather provider is unavailable."}
    except (httpx.HTTPError, ValidationError, ValueError, TypeError, AttributeError):
        return {"error": "Weather data is unavailable or failed validation."}
