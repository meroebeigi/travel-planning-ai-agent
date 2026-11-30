"""Select Google Places or Overpass discovery; never fall back to fictional data."""
import json
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import URLError
from shared.models import TripPreferences

class DiscoveryError(RuntimeError):
    pass

def search_live(preferences):
    p = TripPreferences.model_validate(preferences)
    from .google_places import search_google, settings
    config = settings()
    selected = config.get("RESTAURANT_PROVIDER", "google" if config.get("GOOGLE_PLACES_API_KEY") else "overpass")
    if selected == "google":
        return search_google(p)
    if selected != "overpass":
        raise DiscoveryError("RESTAURANT_PROVIDER must be google or overpass")
    # Only city/country are transmitted, never diets, allergies or traveler details.
    country, city = json.dumps(p.destination.country), json.dumps(p.destination.city)
    query = f'''[out:json][timeout:25];
(area["boundary"="administrative"]["admin_level"="2"]["name"={country}];
 area["boundary"="administrative"]["admin_level"="2"]["name:en"={country}];)->.country;
(area(area.country)["boundary"="administrative"]["name"={city}];
 area(area.country)["boundary"="administrative"]["name:en"={city}];)->.city;
(nwr(area.city)["amenity"~"^(restaurant|cafe|fast_food|food_court|ice_cream)$"]["name"];
 nwr(area.city)["shop"="bakery"]["name"];);
out center tags 1000;'''
    # The Copenhagen course demo uses a bounded centre search, not a full-city directory.
    # Avoid expensive administrative-area resolution on shared public servers.
    if p.destination.city.casefold() == "copenhagen" and p.destination.country.casefold() == "denmark":
        query = '''[out:json][timeout:15];
        (nwr(55.665,12.55,55.69,12.59)["amenity"~"^(restaurant|cafe|fast_food|food_court|ice_cream)$"]["name"];
         nwr(55.665,12.55,55.69,12.59)["shop"="bakery"]["name"];);
        out center tags 300;'''
    endpoint = os.environ.get("OVERPASS_URL", "https://maps.mail.ru/osm/tools/overpass/api/interpreter")
    if not endpoint.startswith("https://"):
        raise DiscoveryError("OVERPASS_URL must use HTTPS")
    request = Request(endpoint, data=urlencode({"data":query}).encode(),
                      headers={"User-Agent":"TravelPlanningCoursePrototype/1.0 (+https://github.com/meroebeigi)",
                               "Content-Type":"application/x-www-form-urlencoded"})
    try:
        with urlopen(request, timeout=40) as response:
            raw=response.read(8_000_001)
        if len(raw)>8_000_000:
            raise DiscoveryError("Restaurant response exceeded the size limit")
        payload=json.loads(raw)
        if payload.get("remark"):
            raise DiscoveryError("Provider returned an incomplete query; retry later")
        if not isinstance(payload.get("elements"),list):
            raise DiscoveryError("Invalid restaurant provider response")
    except (URLError, TimeoutError, ValueError) as error:
        raise DiscoveryError("Live restaurant search unavailable; please retry later") from error
    fetched=datetime.now(timezone.utc).isoformat()
    rows=[]
    for e in payload["elements"]:
        t=e.get("tags",{})
        if not t.get("name"):
            continue
        coords=e.get("center") or e
        address=" ".join(filter(None,[t.get("addr:street"),t.get("addr:housenumber"),t.get("addr:postcode"),t.get("addr:city")])) or None
        diet=[key.removeprefix("diet:") for key,value in t.items() if key.startswith("diet:") and value in ("yes","only")]
        rows.append({"id":f"osm-{e['type']}-{e['id']}", "name":t["name"],
            "city":p.destination.city,"country":p.destination.country,
            "area":t.get("addr:suburb",""),"address":address,
            "coordinates":{"latitude":coords["lat"],"longitude":coords["lon"]} if "lat" in coords else None,
            "cuisine":[v.strip() for v in t.get("cuisine","").split(";") if v.strip()],
            "dietary_options":diet,"dietary_status":"community_reported","allergens":[],
            "price_per_person":None,"currency":p.budget.currency,"opening_hours":None,
            "opening_hours_raw":t.get("opening_hours"),"source_url":f"https://www.openstreetmap.org/{e['type']}/{e['id']}",
            "website":t.get("website") or t.get("contact:website"),
            "venue_type":t.get("amenity") or t.get("shop", "restaurant"),
            "meal_services":{meal:t[meal] for meal in ("breakfast", "lunch", "dinner", "snack") if meal in t},
            "data_status":"live_openstreetmap","checked_at":fetched})
    
    
    
    return rows

