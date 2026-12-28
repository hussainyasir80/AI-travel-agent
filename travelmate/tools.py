from __future__ import annotations

import json
from typing import Type
import requests
from pydantic import BaseModel, Field
from crewai.tools import BaseTool
from tavily import TavilyClient

OPEN_METEO_GEOCODING = "https://geocoding-api.open-meteo.com/v1/search"
OPEN_METEO_FORECAST = "https://api.open-meteo.com/v1/forecast"
HTTP_TIMEOUT = 20


def geocode_location(name: str) -> dict | None:
    """Resolve a place name to coordinates with Open-Meteo's free geocoding API."""
    if not name or len(name.strip()) < 2:
        return None
    try:
        response = requests.get(
            OPEN_METEO_GEOCODING,
            params={"name": name.strip(), "count": 1, "language": "en", "format": "json"},
            timeout=HTTP_TIMEOUT,
        )
        response.raise_for_status()
        results = response.json().get("results") or []
        if not results:
            return None
        item = results[0]
        return {
            "name": ", ".join(filter(None, [item.get("name"), item.get("admin1"), item.get("country")])),
            "latitude": item["latitude"],
            "longitude": item["longitude"],
            "timezone": item.get("timezone", "auto"),
        }
    except (requests.RequestException, ValueError, KeyError):
        return None


class DestinationSearchInput(BaseModel):
    query: str = Field(..., description="Specific destination research query, including city/country and travel interest.")
    max_results: int = Field(default=6, ge=1, le=10, description="Maximum number of web results.")


class DestinationSearchTool(BaseTool):
    name: str = "destination_search"
    description: str = (
        "Search the live web for tourist attractions, historical sites, nature spots, restaurants, "
        "local travel advice and destination facts. Use for discovery or current travel research. "
        "Returns concise summaries and source URLs. Requires TAVILY_API_KEY."
    )
    args_schema: Type[BaseModel] = DestinationSearchInput
    api_key: str = ""

    def _run(self, query: str, max_results: int = 6) -> str:
        if not self.api_key:
            return "Destination search unavailable: no Tavily API key was configured. Do not invent current search results."
        try:
            client = TavilyClient(api_key=self.api_key)
            response = client.search(
                query=query,
                search_depth="basic",
                max_results=max_results,
                include_answer=True,
                include_raw_content=False,
            )
            results = []
            for item in response.get("results", []):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "content": item.get("content", ""),
                    "score": item.get("score"),
                })
            return json.dumps({
                "answer": response.get("answer", ""),
                "results": results,
                "notice": "Search results are informational; verify hours, prices and availability with official sources."
            }, ensure_ascii=False)
        except Exception as exc:
            return f"Tavily search error: {type(exc).__name__}: {exc}"


class WeatherInput(BaseModel):
    location: str = Field(..., description="City, town or destination name.")
    forecast_days: int = Field(default=3, ge=1, le=7, description="Number of forecast days (1 to 7).")


class WeatherCheckerTool(BaseTool):
    name: str = "weather_checker"
    description: str = (
        "Get current weather and a short daily forecast for a destination using Open-Meteo. "
        "Use when the user asks about weather, best travel timing or weather-dependent packing. "
        "No API key is required."
    )
    args_schema: Type[BaseModel] = WeatherInput

    def _run(self, location: str, forecast_days: int = 3) -> str:
        place = geocode_location(location)
        if not place:
            return f"Could not find geographic coordinates for {location!r}. Ask the user to clarify the location."
        try:
            response = requests.get(
                OPEN_METEO_FORECAST,
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    "forecast_days": forecast_days,
                    "timezone": place["timezone"],
                },
                timeout=HTTP_TIMEOUT,
            )
            response.raise_for_status()
            data = response.json()
            current = data.get("current", {})
            daily = data.get("daily", {})
            weather = {
                0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
                45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle",
                53: "Moderate drizzle", 55: "Dense drizzle", 61: "Slight rain",
                63: "Moderate rain", 65: "Heavy rain", 71: "Slight snow",
                73: "Moderate snow", 75: "Heavy snow", 80: "Rain showers",
                81: "Moderate rain showers", 82: "Violent rain showers",
                95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
            }
            current["condition"] = weather.get(current.get("weather_code"), "Variable conditions")
            forecast = []
            for i, date in enumerate(daily.get("time", [])):
                code = daily.get("weather_code", [None])[i]
                forecast.append({
                    "date": date,
                    "condition": weather.get(code, "Variable conditions"),
                    "high_c": daily.get("temperature_2m_max", [None])[i],
                    "low_c": daily.get("temperature_2m_min", [None])[i],
                    "precipitation_probability_percent": daily.get("precipitation_probability_max", [None])[i],
                })
            return json.dumps({
                "location": place["name"],
                "current": current,
                "forecast": forecast,
                "units": "Temperature °C; wind km/h; precipitation mm.",
                "source": "Open-Meteo",
            }, ensure_ascii=False)
        except (requests.RequestException, ValueError) as exc:
            return f"Weather API error: {type(exc).__name__}: {exc}"


class ItineraryInput(BaseModel):
    destination: str = Field(..., description="Trip destination.")
    days: int = Field(default=2, ge=1, le=14, description="Number of trip days.")
    budget: float = Field(default=0, ge=0, description="Total budget. Use 0 if not supplied.")
    currency: str = Field(default="PKR", description="Currency code, e.g. PKR, USD, EUR.")
    interests: str = Field(default="sightseeing", description="Interests such as history, food, nature, museums.")
    pace: str = Field(default="Balanced", description="Relaxed, Balanced or Packed.")
    places: str = Field(default="", description="Comma-separated researched places/attractions. Use known results when available.")
    available_hours_per_day: int = Field(default=7, ge=2, le=14)
    existing_itinerary: str = Field(default="", description="Existing plan to modify, if any.")
    modification_request: str = Field(default="", description="Specific changes requested by the user.")


class ItineraryGeneratorTool(BaseTool):
    name: str = "itinerary_generator"
    description: str = (
        "Create or modify a practical multi-day itinerary locally in Python. Use when the user asks "
        "to plan, structure, optimize or modify a trip schedule. Provide destination, duration, "
        "budget if known, interests, pace, and researched places if available. All costs are estimates."
    )
    args_schema: Type[BaseModel] = ItineraryInput

    def _run(
        self, destination: str, days: int = 2, budget: float = 0, currency: str = "PKR",
        interests: str = "sightseeing", pace: str = "Balanced", places: str = "",
        available_hours_per_day: int = 7, existing_itinerary: str = "",
        modification_request: str = "",
    ) -> str:
        place_list = [p.strip() for p in places.split(",") if p.strip()]
        if not place_list:
            place_list = [
                f"Top-rated {interests} attraction in {destination}",
                f"Local landmark or cultural site in {destination}",
                f"Popular nature or scenic stop in {destination}",
                f"Local food street or market in {destination}",
                f"Additional point of interest in {destination}",
            ]
        per_day = {"Relaxed": 2, "Balanced": 3, "Packed": 4}.get(pace.title(), 3)
        slots = [
            ("09:00–10:30", "Morning visit"),
            ("11:00–12:30", "Late-morning visit"),
            ("14:00–15:30", "Afternoon visit"),
            ("16:00–17:00", "Flexible stop / rest"),
        ]
        itinerary = []
        cursor = 0
        for day in range(1, days + 1):
            activities = []
            count = min(per_day, len(slots), max(1, len(place_list) - cursor))
            for j in range(count):
                name = place_list[cursor % len(place_list)]
                time, label = slots[j]
                activities.append({
                    "time": time,
                    "activity": name,
                    "type": label,
                    "duration": "60–90 minutes (planning estimate)",
                })
                cursor += 1
            itinerary.append({
                "day": day,
                "theme": f"Day {day} — {interests.title()} and local discovery",
                "activities": activities,
                "note": "Keep travel time between stops flexible; confirm local opening hours."
            })

        # A transparent planning estimate, not a quote or live price.
        cost_estimate = None
        if budget > 0:
            cost_estimate = {
                "total_budget": f"{budget:,.0f} {currency}",
                "planning_guidance": (
                    "Treat this as a spending ceiling. Allocate roughly 35% to accommodation, "
                    "30% to meals, 20% to local transport and 15% to entry fees/miscellaneous; "
                    "adjust to your actual trip style. These are planning assumptions, not verified prices."
                ),
            }
        result = {
            "destination": destination,
            "duration_days": days,
            "interests": interests,
            "pace": pace,
            "available_hours_per_day": available_hours_per_day,
            "itinerary": itinerary,
            "budget": cost_estimate,
            "important": [
                "This is a draft itinerary generated from the supplied place names.",
                "No reservations, ticket availability, opening hours or exact prices have been checked.",
                "Travel times and costs are estimates and should be verified before departure."
            ],
        }
        if existing_itinerary or modification_request:
            result["modification_context"] = {
                "existing_itinerary_received": bool(existing_itinerary),
                "requested_change": modification_request or "Revise the supplied itinerary using the current preferences.",
                "instruction": "Use this revised structure as a proposed update; explain what changed."
            }
        return json.dumps(result, ensure_ascii=False, indent=2)


def build_tools(tavily_api_key: str):
    """Return the three actual CrewAI tools available to the agent."""
    return [
        DestinationSearchTool(api_key=tavily_api_key),
        WeatherCheckerTool(),
        ItineraryGeneratorTool(),
    ]
