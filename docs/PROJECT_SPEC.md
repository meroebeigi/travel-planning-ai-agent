# Travel Planning AI Agent — Shared Starting Point

> Updated 9 November 2026: shared/models.py is the authoritative executable schema. See shared/sample_input.json for a current example. Use feature/integration for shared integration work. [MVP_SCOPE.md](MVP_SCOPE.md) defines the current scope. [FORM_SPEC.md](FORM_SPEC.md), schema version 1.1, supersedes the version 1 preferences section and JSON example below. Use the version 1.1 field names when implementing modules. [TEAM.md](TEAM.md) records ownership. The older preferences and example below are retained as historical context only.

## Architecture
User preferences form → shared preferences JSON → accommodation, restaurant, and activity subagents → central agent → day-by-day itinerary with maps, transportation, and budget.

## Team ownership and branches
| Workstream | Branch | Owned directory |
| --- | --- | --- |
| Accommodation | feature/flights-hotels | modules/flights_hotels.py |
| Restaurants | feature/restaurants | modules/restaurants/recommendations.py |
| Activities | feature/activities | modules/activities.py |

main is the shared integration branch. Each teammate checks out their assigned branch, commits their module, and opens a pull request into main. Another teammate reviews before merging. Sync main into working branches regularly. Branches do not restrict access: collaborators can access the entire private repository.

## Preferences form contract (version 1)
- Destination: city, country, destination IANA timezone, number of travelers (positive integer).
- Dates: arrival and departure timestamps with UTC offsets, arrival and departure locations. Departure must be after arrival.
- Flights: status booked or recommendations; booked flights collect arrival/departure details, recommendations collect origin and flexibility.
- Accommodation: status booked or recommendations. If booked, require name and address; collect check-in/out times and known total cost. If recommendations, require nightly budget, rooms, accommodation types, and preferred area.
- Budget: ISO currency code, total trip budget, daily food budget. All budgets cover the entire travel party; nightly budget covers all rooms together. Record whether flights are included. Unknown booked costs remain null, never zero.
- Interests: museums, nature, history, shopping, art, nightlife, and free-text interests.
- Food: preferred cuisines, allergies, dietary restrictions, meals per day.
- Travel style: pace (relaxed, balanced, busy), maximum walking minutes per day, preferred transport, accessibility needs.
- Optional notes and must-see places.

Use ISO 8601 dates/timestamps, nonnegative monetary values, and the same currency throughout. Validate conditional fields before dispatch. Keep actual traveler details out of committed fixtures.

## Example shared JSON (fictional)
```json
{
  "schema_version": "1.0",
  "destination": {"city": "Rome", "country": "Italy", "timezone": "Europe/Rome"},
  "travelers": 3,
  "trip": {
    "arrival": "2027-06-10T10:00:00+02:00",
    "departure": "2027-06-13T18:00:00+02:00",
    "arrival_location": "FCO airport",
    "departure_location": "FCO airport"
  },
  "flights": {"status": "booked", "booked_total_cost": null},
  "accommodation": {
    "status": "recommendations",
    "nightly_budget": 180,
    "rooms": 2,
    "types": ["hotel"],
    "preferred_area": "city centre"
  },
  "budget": {
    "currency": "EUR",
    "total": 1800,
    "daily_food": 120,
    "includes_flights": false
  },
  "interests": ["history", "museums"],
  "food": {"cuisines": ["Italian"], "allergies": [], "dietary_restrictions": [], "meals_per_day": 3},
  "travel_style": {
    "pace": "balanced",
    "max_walking_minutes_per_day": 90,
    "transport": ["walking", "public_transit"],
    "accessibility_needs": []
  },
  "must_see": [],
  "notes": ""
}
```

## Module interface
Every subagent accepts the same validated preferences object and returns:
- agent: accommodation, restaurants, or activities
- status: ok, partial, or error
- recommendations: list of structured candidates
- warnings: list of missing data or constraint conflicts

Each candidate includes id, name, address, coordinates when verified, source_url, checked_at, estimated cost with currency and basis (per person / party / night), availability status, and fit explanation. Unknown data must be explicit. Never invent prices, availability, opening hours, or allergy assurances.

Accommodation candidates also include check-in/out, rooms, and total stay cost. Booked accommodation returns the existing stay instead of searching for a replacement.
Restaurant candidates include cuisines, dietary suitability, allergy verification status, opening hours, estimated meal duration, and reservation link.
Activity candidates include category, opening hours, duration, booking link, and accessibility information.

## Central agent
Combine results; schedule inside arrival/departure bounds; respect booked stays, travel time, opening hours, pace, accessibility, and budget. Avoid overlaps and double counting. Flag unknown costs or infeasible constraints and request revisions. Flight recommendations are a later integration task; the three initial workstreams above remain the team's scope.

## First deliverables
1. Each teammate implements their module interface with fictional fixtures.
2. Add provider integrations and validate evidence and costs.
3. Integrate the form and coordinator, then test an end-to-end trip.

## Collaborating
Clone the repository, then use:
```sh
git fetch origin
git switch --track origin/feature/flights-hotels
```
Replace accommodation with restaurants or activities for the assigned branch.
Open pull requests targeting main. Coordinate edits to this shared contract before changing it.
Do not commit API keys or .env files; use environment variables and an .env.example with placeholders.
