"""Authoritative shared contract. Coordinate field changes through a reviewed PR."""
from datetime import date, time
from decimal import Decimal
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, model_validator

Money = Decimal

class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class Destination(Model):
    city: str = Field(min_length=1)
    country: str = Field(min_length=1)
    timezone: str
    @model_validator(mode="after")
    def valid_zone(self):
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("Use a valid IANA timezone") from error
        return self

class Travelers(Model):
    adults: int = Field(default=1, ge=1, strict=True)
    children: int = Field(default=0, ge=0, strict=True)
    child_ages: list[int] = Field(default_factory=list)
    @model_validator(mode="after")
    def ages(self):
        if len(self.child_ages) != self.children or any(type(a) is not int or not 0 <= a <= 17 for a in self.child_ages):
            raise ValueError("Provide an integer age 0–17 for each child")
        return self

class Trip(Model):
    arrival_at: AwareDatetime
    departure_at: AwareDatetime
    arrival_location: str = Field(min_length=1)
    departure_location: str = Field(min_length=1)
    arrival_mode: Literal["flight", "train", "bus", "car", "other"] = "train"
    departure_mode: Literal["flight", "train", "bus", "car", "other"] = "train"
    destination_travel_total_cost: Money | None = Field(default=None, ge=0)
    @model_validator(mode="after")
    def chronological(self):
        if self.departure_at.timestamp() <= self.arrival_at.timestamp():
            raise ValueError("Departure must follow arrival")
        return self

class Flights(Model):
    already_booked: bool | None = None
    search_requested: bool = False
    origin_city: str | None = None
    booked_total_cost: Money | None = Field(default=None, ge=0)

class Accommodation(Model):
    needed: bool = True
    already_booked: bool = False
    name: str | None = None
    address: str | None = None
    booked_total_cost: Money | None = Field(default=None, ge=0)
    check_in_time: time | None = None
    check_out_time: time | None = None
    types: list[Literal["hotel", "hostel", "apartment", "guesthouse", "other"]] = Field(default_factory=list)
    preferred_area: str | None = None
    max_price_per_night: Money | None = Field(default=None, gt=0)
    rooms: int = Field(default=1, ge=1, strict=True)
    check_in_date: date | None = None
    check_out_date: date | None = None
    @model_validator(mode="after")
    def conditional(self):
        if not self.needed:
            return self
        if self.check_in_date is None or self.check_out_date is None or self.check_out_date <= self.check_in_date:
            raise ValueError("A stay requires check-out after check-in")
        if self.already_booked:
            if not (self.name or self.address):
                raise ValueError("Booked accommodation requires a name or address")
        elif self.max_price_per_night is None or not self.types:
            raise ValueError("Accommodation search requires a nightly ceiling and types")
        return self

class Budget(Model):
    currency: Literal["DKK", "EUR", "USD", "GBP", "SEK", "NOK"] = "DKK"
    total: Money = Field(gt=0)
    includes_destination_travel: bool = False
    flights_limit: Money | None = Field(default=None, ge=0)
    accommodation_limit: Money | None = Field(default=None, ge=0)
    food_limit: Money | None = Field(default=None, ge=0)
    activities_limit: Money | None = Field(default=None, ge=0)
    transportation_limit: Money | None = Field(default=None, ge=0)
    @model_validator(mode="after")
    def ceilings(self):
        for key in ["accommodation_limit", "food_limit", "activities_limit", "transportation_limit"] + (["flights_limit"] if self.includes_destination_travel else []):
            value = getattr(self, key)
            if value is not None and value > self.total:
                raise ValueError(f"{key} exceeds total budget")
        return self

class Interests(Model):
    categories: list[Literal["museums", "history", "architecture", "nature", "shopping", "nightlife", "adventure", "local_experiences", "other"]] = Field(default_factory=list)
    other: str = ""
    avoid: list[str] = Field(default_factory=list)
    @model_validator(mode="after")
    def other_required(self):
        if "other" in self.categories and not self.other:
            raise ValueError("Describe other interests")
        return self

class MealBudget(Model):
    minimum: Money = Field(ge=0, allow_inf_nan=False)
    maximum: Money = Field(gt=0, allow_inf_nan=False)
    strict_maximum: bool = False

    @model_validator(mode="after")
    def ordered(self):
        if self.minimum > self.maximum:
            raise ValueError("Minimum meal budget must not exceed maximum")
        return self

class VenuePriceRange(Model):
    minimum: Money = Field(ge=0, allow_inf_nan=False)
    maximum: Money | None = Field(default=None, ge=0, allow_inf_nan=False)
    currency: str = Field(min_length=3, max_length=3)
    upper_exclusive: bool = True

    @model_validator(mode="after")
    def ordered(self):
        if self.maximum is not None and self.maximum <= self.minimum:
            raise ValueError("Restaurant price range must have a positive width")
        return self

class Food(Model):
    cuisines: list[str] = Field(default_factory=list)
    dietary_restrictions: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    preferred_meal_budget: Money | None = Field(default=None, gt=0)
    meals_per_day: int = Field(default=3, ge=1, le=5, strict=True)
    # Per person, in budget.currency; not whole-party or whole-trip limits.
    meal_budgets: dict[Literal["breakfast", "lunch", "dinner", "snacks"], MealBudget] = Field(default_factory=dict)

class TravelStyle(Model):
    pace: Literal["relaxed", "balanced", "busy"] = "balanced"
    transport: list[Literal["walking", "public_transit", "taxi", "bicycle", "car"]] = Field(default_factory=lambda: ["walking", "public_transit"], min_length=1)
    max_walking_minutes_per_day: int = Field(default=90, ge=0, strict=True)
    accessibility_needs: list[str] = Field(default_factory=list)
    must_visit: list[str] = Field(default_factory=list)

class TripPreferences(Model):
    schema_version: Literal["1.1", "1.2"] = "1.2"
    trip_id: str = Field(min_length=1)
    destination: Destination
    travelers: Travelers
    trip: Trip
    flights: Flights = Field(default_factory=Flights)
    accommodation: Accommodation
    budget: Budget
    interests: Interests = Field(default_factory=Interests)
    food: Food = Field(default_factory=Food)
    travel_style: TravelStyle = Field(default_factory=TravelStyle)
    notes: str = ""
    @model_validator(mode="after")
    def consistent(self):
        f, t, a = self.flights, self.trip, self.accommodation
        if f.search_requested:
            raise ValueError("Flight search is outside the MVP")
        if t.arrival_mode == "flight":
            if f.already_booked is None:
                raise ValueError("Specify whether flights are booked")
            if t.destination_travel_total_cost is not None:
                raise ValueError("Use flights.booked_total_cost for flight travel")
        elif f != Flights():
            raise ValueError("Clear flight inputs for non-flight arrivals")
        if f.booked_total_cost is not None and not f.already_booked:
            raise ValueError("Booked flight cost requires booked flights")
        zone = ZoneInfo(self.destination.timezone)
        for value in [t.arrival_at, t.departure_at]:
            if value.utcoffset() != value.astimezone(zone).utcoffset():
                raise ValueError("Timestamp offset must match destination timezone")
        if a.needed:
            start, end = t.arrival_at.astimezone(zone).date(), t.departure_at.astimezone(zone).date()
            if (a.check_in_date < start or a.check_out_date > end) and not self.notes:
                raise ValueError("Explain accommodation dates outside trip in notes")
        return self

class Candidate(Model):
    id: str
    name: str
    address: str | None = None
    source_url: str | None = None
    estimated_party_cost: Money | None = Field(default=None, ge=0)
    currency: str
    explanation: str

class ModuleResult(Model):
    agent: Literal["accommodation", "restaurants", "activities"]
    status: Literal["ok", "partial", "error"]
    recommendations: list[Candidate] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)