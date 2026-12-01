"""OpenStreetMap discovery by destination through public Overpass endpoints."""
import json
import logging
import os
import urllib.parse
import urllib.request
from typing import Any

from shared.models import TripPreferences

logger = logging.getLogger(__name__)

OVERPASS_ENDPOINTS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]

CITY_BOUNDS = {
    ("copenhagen", "denmark"): "55.665,12.55,55.69,12.59",
    ("aarhus", "denmark"): "56.10,10.10,56.21,10.27",
}

class OverpassUnavailable(RuntimeError):
    """No endpoint supplied a complete result for this query."""


def search_named_places(preferences: TripPreferences, selector: str) -> list[dict[str, Any]]:
    """Fetch named OSM features matching an application-defined tag selector."""
    city = preferences.destination.city
    country = preferences.destination.country

    bounds = CITY_BOUNDS.get((city.casefold(), country.casefold()))

    if bounds:
        query = f"""[out:json][timeout:20];
(
  nwr({bounds}){selector}["name"];
);
out tags 50;"""
    else:
        c_json = json.dumps(country)
        city_json = json.dumps(city)
        query = f"""[out:json][timeout:25];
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
    endpoints = dict.fromkeys([configured_endpoint, *OVERPASS_ENDPOINTS])
    for endpoint in endpoints:
        if not endpoint.startswith("https://"):
            continue
        try:
            req = urllib.request.Request(
                endpoint,
                data=urllib.parse.urlencode({"data": query}).encode(),
                headers={
                    "User-Agent": "TravelPlanningCoursePrototype/1.0 (+https://github.com/meroebeigi)",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode())
                elements = data.get("elements")
                if not data.get("remark") and isinstance(elements, list):
                    return elements
                logger.warning("Incomplete Overpass response from %s", endpoint)
        except (OSError, ValueError, AttributeError) as e:
            logger.warning("Overpass endpoint %s failed: %s", endpoint, e)
            continue
    raise OverpassUnavailable()
