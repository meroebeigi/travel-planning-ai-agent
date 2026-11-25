"""Deterministic restaurant discovery/filter/ranking; no LLM, no scheduling."""
import json
from pathlib import Path
from datetime import datetime, timedelta
from decimal import Decimal
from math import radians, sin, cos, asin, sqrt
from typing import Literal
from zoneinfo import ZoneInfo
from pydantic import Field
from shared.models import Candidate, ModuleResult, TripPreferences, VenuePriceRange
from .provider import search_live, DiscoveryError

class RestaurantCandidate(Candidate):
    coordinates: dict[str, float] | None = None
    cuisine: list[str]
    dietary_options: list[str]
    dietary_status: str
    allergy_status: str
    estimated_meal_price: Decimal | None = None
    price_basis: Literal["whole_party"] = "whole_party"
    opening_hours: dict[str, list[list[str]]] | None = None
    data_status: str
    checked_at: str | None = None
    opening_hours_raw: str | None = None
    website: str | None = None
    venue_type: str = "restaurant"
    meal_services: dict[str, str] = Field(default_factory=dict)
    price_level: str | None = None
    price_range: VenuePriceRange | None = None
    attributions: list[dict] = Field(default_factory=list)
    reason: str
    distance_km: float | None = None
    score: float
    confirmation_required: list[str] = Field(default_factory=list)

class RestaurantResult(ModuleResult):
    recommendations: list[RestaurantCandidate] = Field(default_factory=list)

def search_restaurants(preferences: dict) -> list[dict]:
    """Fetch real venues live. There is no sample-data fallback."""
    return search_live(preferences)

def distance(a, b):
    lat1, lon1, lat2, lon2 = map(radians, [a[0], a[1], b["latitude"], b["longitude"]])
    return 6371 * 2 * asin(sqrt(min(1, sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2)))

def open_for_meal(hours, at, duration):
    """None means unknown. Intervals use local weekday (Monday=0).
    Supports overnight intervals, checking previous day too.
    """
    if hours is None:
        return None
    day = at.date()
    end = at + timedelta(minutes=duration)
    for day_offset in (-1, 0):
        start_day = day + timedelta(days=day_offset)
        key = str(start_day.weekday())
        if key not in hours:
            return None
        for start, finish in hours[key]:
            start_dt = datetime.combine(start_day, datetime.strptime(start, "%H:%M").time(), at.tzinfo)
            end_dt = datetime.combine(start_day, datetime.strptime(finish, "%H:%M").time(), at.tzinfo)
            if end_dt <= start_dt:
                end_dt += timedelta(days=1)
            if start_dt <= at and end <= end_dt:
                return True
    return False

def recommend(preferences: TripPreferences | dict, *, candidates=None,
              meal_at: datetime | None = None, meal_duration_minutes=60,
              area: str | None = None, origin: tuple[float,float] | None = None,
              max_distance_km: float | None = None) -> RestaurantResult:
    """Optional context comes from the coordinator, never a second preferences form.
    Whole-trip food limits are not divided into a made-up daily schedule.
    """
    p = preferences if isinstance(preferences, TripPreferences) else TripPreferences.model_validate(preferences)
    if meal_duration_minutes <= 0:
        raise ValueError("Meal duration must be positive")
    if max_distance_km is not None and (max_distance_km < 0 or origin is None):
        raise ValueError("A nonnegative radius requires an origin")
    if meal_at is not None:
        if meal_at.tzinfo is None or meal_at.utcoffset() is None:
            raise ValueError("Meal time must include a timezone")
        meal_at = meal_at.astimezone(ZoneInfo(p.destination.timezone))
        if meal_at < p.trip.arrival_at or meal_at + timedelta(minutes=meal_duration_minutes) > p.trip.departure_at:
            return RestaurantResult(agent="restaurants", status="partial", warnings=["Proposed meal falls outside the trip"])
    try:
        rows = search_restaurants(p.model_dump(mode="json")) if candidates is None else candidates
    except DiscoveryError as error:
        return RestaurantResult(agent="restaurants", status="error", warnings=[str(error)])
    # A legacy party meal target must not override different per-meal ranges.
    ceilings = [v for v in [None if p.food.meal_budgets else p.food.preferred_meal_budget, p.budget.food_limit, p.budget.total] if v is not None]
    ceiling = min(ceilings)
    party = p.travelers.adults + p.travelers.children
    required = {v.casefold() for v in p.food.dietary_restrictions}
    allergies = {v.casefold() for v in p.food.allergies}
    cuisines = {v.casefold() for v in p.food.cuisines}
    ranked = []
    for row in rows:
        if row["city"].casefold() != p.destination.city.casefold() or row["country"].casefold() != p.destination.country.casefold():
            continue
        if area and row.get("area","").casefold() != area.casefold():
            continue
        options = {v.casefold() for v in row["dietary_options"]}
        if not required <= options:
            continue
        # Explicit known allergen conflicts exclude; missing information never implies safety.
        if allergies & {v.casefold() for v in row.get("allergens", [])}:
            continue
        coords = row.get("coordinates")
        km = distance(origin, coords) if origin and coords else None
        if max_distance_km is not None and (km is None or km > max_distance_km):
            continue
        confirmations = []
        amount = row.get("price_per_person")
        price = Decimal(str(amount)) * party if amount is not None else None
        if row["currency"] != p.budget.currency:
            price = None
            confirmations.append("Currency conversion required before budgeting")
        if price is not None and price > ceiling:
            continue
        if price is None:
            confirmations.append("Price unknown; budget fit requires confirmation")
        hours = row.get("opening_hours")
        is_open = open_for_meal(hours, meal_at, meal_duration_minutes) if meal_at else None
        if is_open is False:
            continue
        if is_open is None:
            confirmations.append("Opening hours and meal-time fit require confirmation")
        if required and row.get("dietary_status") != "verified":
            confirmations.append("Dietary options require restaurant confirmation")
        if allergies:
            confirmations.append("Allergies and cross-contact require direct restaurant confirmation")
        if row.get("data_status") == "fictional_sample":
            confirmations.append("Fictional sample; replace with sourced live venue before travel")
        cuisine_match = bool(cuisines & {v.casefold() for v in row["cuisine"]})
        affordability = float(1-price/ceiling) if price is not None else 0
        score = 4*cuisine_match + 2*affordability + (1/(1+km) if km is not None else 0) + (1 if is_open else 0)
        reason = "; ".join(filter(None, [
            "Matches requested cuisines" if cuisine_match else "Alternative cuisine",
            "Listed dietary options match" if required else "No dietary restriction specified",
            f"Estimated party meal cost {price} {p.budget.currency}" if price is not None else "Price unknown",
            f"{km:.2f} km straight-line distance" if km is not None else "",
            "Open for proposed meal interval" if is_open else "",
        ]))
        ranked.append(RestaurantCandidate(
            id=row["id"], name=row["name"], address=row.get("address"), coordinates=coords,
            source_url=row.get("source_url"), estimated_party_cost=price, currency=p.budget.currency,
            explanation=reason, reason=reason, cuisine=row["cuisine"], dietary_options=row["dietary_options"],
            dietary_status=row.get("dietary_status","unverified"),
            allergy_status="requires_confirmation" if allergies else "none_reported",
            estimated_meal_price=price, opening_hours=hours,
            data_status=row["data_status"], checked_at=row.get("checked_at"),
            opening_hours_raw=row.get("opening_hours_raw"), website=row.get("website"),
            venue_type=row.get("venue_type", "restaurant"), meal_services=row.get("meal_services", {}),
            price_level=row.get("price_level"), attributions=row.get("attributions", []),
            price_range=row.get("price_range"),
            distance_km=round(km,3) if km is not None else None, score=round(score,4),
            confirmation_required=confirmations))
    ranked.sort(key=lambda r: (-r.score, r.id))
    warnings = ["Ranked candidates only; the coordinator must allocate meals and enforce the cumulative food budget."]
    if any(r.data_status == "live_openstreetmap" for r in ranked) and p.destination.city.casefold() == "copenhagen" and p.destination.country.casefold() == "denmark":
        warnings.append("Discovery covers central Copenhagen only (55.665–55.69 N, 12.55–12.59 E), up to 300 venues; not the entire city.")
    if not ranked:
        warnings.append("No candidates match the supplied constraints")
    if any(r.data_status == "fictional_sample" for r in ranked):
        warnings.append("Demo only: all returned sample restaurants are fictional")
    return RestaurantResult(agent="restaurants", status="partial" if not ranked or any(r.confirmation_required for r in ranked) else "ok",
                            recommendations=ranked, warnings=warnings)

