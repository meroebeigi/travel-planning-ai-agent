"""OpenStreetMap discovery by destination through public Overpass endpoints."""
import json
import logging
import os
import time
from functools import lru_cache
import urllib.parse
import urllib.request
from typing import Any

from shared.models import TripPreferences

logger = logging.getLogger(__name__)

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]

SERVER_TIMEOUT_SECONDS = 60
QUERY_TIMEOUT_SECONDS = 55  # Leave time to receive the response.

CITY_BOUNDS = {
    ("copenhagen", "denmark"): "55.665,12.55,55.69,12.59",
    ("aarhus", "denmark"): "56.10,10.10,56.21,10.27",
}

class OverpassUnavailable(RuntimeError):
    """No endpoint supplied a complete result for this query."""


def search_named_places(preferences: TripPreferences, selector: str, scope=None) -> list[dict[str, Any]]:
    """Fetch named OSM features matching an application-defined tag selector."""
    city = preferences.destination.city
    country = preferences.destination.country

    bounds = CITY_BOUNDS.get((city.casefold(), country.casefold()))

    if scope is not None:
        lat, lon, metres, _ = scope
        query = (f"[out:json][timeout:{QUERY_TIMEOUT_SECONDS}];"
                 f'nwr(around:{metres},{lat:.6f},{lon:.6f}){selector}["name"];out tags 50;')
    elif (city.casefold(), country.casefold()) == ("paris", "france"):
        # Paris municipality, OSM relation 7444. Skip the country and city name scans.
        query = f'''[out:json][timeout:{QUERY_TIMEOUT_SECONDS}];area(3600007444)->.city;
nwr(area.city){selector}["name"];out tags 50;'''
    elif bounds:
        query = f"""[out:json][timeout:{QUERY_TIMEOUT_SECONDS}];
(
  nwr({bounds}){selector}["name"];
);
out tags 50;"""
    else:
        c_json = json.dumps(country)
        city_json = json.dumps(city)
        query = f"""[out:json][timeout:{QUERY_TIMEOUT_SECONDS}];
(
  area["boundary"="administrative"]["admin_level"="2"]["name"={c_json}];
  area["boundary"="administrative"]["admin_level"="2"]["name:en"={c_json}];
)->.country;
(
  area(area.country)["boundary"="administrative"]["name"={city_json}];
  area(area.country)["boundary"="administrative"]["name:en"={city_json}];
)->.city;
(
  nwr(area.city){selector}["name"];
);
out tags 50;"""

    configured_endpoint = os.environ.get("OVERPASS_URL", "")
    # Cache completed map queries across travelers. Prices and budgets are
    # calculated separately on each search. Exceptions are never cached.
    return _fetch_places(query, configured_endpoint, int(time.monotonic() // 900))


@lru_cache(maxsize=128)
def _fetch_places(query: str, configured_endpoint: str, cache_window: int) -> list[dict[str, Any]]:
    deadline = time.monotonic() + SERVER_TIMEOUT_SECONDS * len(OVERPASS_ENDPOINTS)
    endpoints = dict.fromkeys([configured_endpoint, *OVERPASS_ENDPOINTS])
    for endpoint in endpoints:
        if not endpoint.startswith("https://"):
            continue
        remaining = deadline - time.monotonic()
        if remaining < 1:
            break
        try:
            req = urllib.request.Request(
                endpoint,
                data=urllib.parse.urlencode({"data": query}).encode(),
                headers={
                    "User-Agent": "TravelPlanningCoursePrototype/1.0 (+https://github.com/meroebeigi)",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            with urllib.request.urlopen(req, timeout=min(remaining, SERVER_TIMEOUT_SECONDS)) as resp:
                data = json.loads(resp.read().decode())
                elements = data.get("elements")
                if not data.get("remark") and isinstance(elements, list):
                    return elements
                logger.warning("Incomplete Overpass response from %s", endpoint)
        except (OSError, ValueError, AttributeError) as e:
            logger.warning("Overpass endpoint %s failed: %s", endpoint, e)
            continue
    raise OverpassUnavailable()
