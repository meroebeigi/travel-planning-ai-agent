# User preferences form — agreed implementation contract
Version 1.1 · 9 November 2026

This document supersedes the version 1 preferences section and example in PROJECT_SPEC.md. All three modules consume the same validated JSON. UI: Streamlit. Demo defaults: Copenhagen, Denmark, Europe/Copenhagen, DKK. Defaults are editable; dates, times, locations, and budget require user input.

## Shared conventions
Dotted paths below are JSON field names. Required means required at submission. Optional values use null; lists use []; text uses "" unless stated otherwise. Money uses nonnegative decimal values in the selected ISO 4217 currency, rounded to its supported precision. All limits cover the whole travel party, not each person. Maximum price per night covers all rooms combined. Category limits are ceilings, not expenses to add to the total.

Dates use YYYY-MM-DD and local times HH:mm in the destination timezone. After validation, combine arrival/departure into ISO 8601 timestamps with offsets. Do not silently resolve ambiguous or nonexistent daylight-saving times: ask for correction/offset. Hidden conditional fields are cleared to null or [] so stale inputs do not reach agents.

## A. Destination and travelers
| Field | Type | Default | Required and validation |
| --- | --- | --- | --- |
| destination.city | string | Copenhagen | Yes; trim, nonempty |
| destination.country | string | Denmark | Yes; trim, nonempty |
| destination.timezone | IANA timezone string | Europe/Copenhagen | Yes; valid timezone; confirm/update when city changes |
| travelers.adults | integer | 1 | Yes; >= 1 |
| travelers.children | integer | 0 | Yes in JSON; >= 0 |
| travelers.child_ages | integer[] | [] | One age per child when children > 0; each 0–17 |

Child ages support admission and room pricing; do not collect names or birth dates.

## B. Dates and travel details
| Field | Type | Default | Required and validation |
| --- | --- | --- | --- |
| trip.arrival_date | date | null | Yes |
| trip.arrival_time | time | null | Yes |
| trip.arrival_location | string | "" | Yes; airport, station, address, or other arrival point |
| trip.departure_date | date | null | Yes |
| trip.departure_time | time | null | Yes |
| trip.departure_location | string | "" | Yes |
| trip.arrival_mode | enum | train | flight, train, bus, car, other |
| flights.already_booked | boolean or null | null | Required Yes/No if arrival_mode=flight; otherwise null |
| flights.search_requested | boolean | false | Extension only; disabled in MVP with explanation |
| flights.origin_city | string or null | null | Required only when search_requested=true |
| flights.booked_total_cost | money or null | null | Optional known party cost; only when flights already booked |
| trip.destination_travel_total_cost | money or null | null | Optional party cost for non-flight return travel |

Computed JSON fields: trip.arrival_at and trip.departure_at (offset timestamps); omit the four separate date/time UI fields from the submitted JSON. Departure must be strictly after arrival. Arrival/departure refer to destination arrival and destination departure, not the outbound departure from home.

A flight does not need to be booked to plan a trip. If flights are unbooked, collect intended arrival/departure details and label them provisional. No flight booking or flight search in MVP. For non-flight arrivals, hide/clear flight inputs and allow submission.

## C. Accommodation
| Field | Type | Default | Required and validation |
| --- | --- | --- | --- |
| accommodation.already_booked | boolean | false | Yes |
| accommodation.name | string or null | null | Booked: name or address required |
| accommodation.address | string or null | null | Booked: name or address required; resolved location must be confirmed before routing |
| accommodation.booked_total_cost | money or null | null | Optional, booked only; whole stay |
| accommodation.check_in_time | time or null | null | Optional, booked only; unknown stays explicit |
| accommodation.check_out_time | time or null | null | Optional, booked only |
| accommodation.types | enum[] | [hotel] | Recommendations: >=1 of hotel, hostel, apartment, guesthouse, other |
| accommodation.preferred_area | string or null | null | Optional, recommendations only |
| accommodation.max_price_per_night | money or null | null | Recommendations: required, >0 |
| accommodation.rooms | integer | 1 | Recommendations: >=1 |
| accommodation.check_in_date | date | arrival date | Required; user confirms |
| accommodation.check_out_date | date | departure date | Required; user confirms; strictly after check-in |

For a same-day trip, show accommodation.needed (boolean, default false). When false, hide/clear accommodation fields other than needed. For overnight trips needed defaults true; users may set false and explain alternative arrangements in notes. If needed=true, date rules apply. Stay dates outside trip dates require correction or an explicit explanation before scheduling.

## D. Budget
| Field | Type | Default | Required and validation |
| --- | --- | --- | --- |
| budget.currency | ISO currency string | DKK | Yes; supported currency code |
| budget.total | money | null | Yes; >0 |
| budget.includes_destination_travel | boolean | false | Yes; includes travel to/from destination if true |
| budget.flights_limit | money or null | null | Optional; meaningful only for flight travel included in total |
| budget.accommodation_limit | money or null | null | Optional; whole stay |
| budget.food_limit | money or null | null | Optional; whole trip |
| budget.activities_limit | money or null | null | Optional; whole trip |
| budget.transportation_limit | money or null | null | Optional; local transportation for whole trip |

Each category ceiling must be <= total when that category is included. Do not require category ceilings to sum to total: overlapping ceilings do not represent planned spending. Known committed costs above total produce a constraint conflict, not a fabricated feasible plan. Unknown booked costs remain null and trigger an incomplete-budget warning.

Use flights.booked_total_cost for flight travel and trip.destination_travel_total_cost for non-flight travel, never both. Exclude destination travel when includes_destination_travel=false. Accommodation is counted once as whole-stay cost; food and activity estimates must explicitly state party cost. Show a cost breakdown and unknown costs. Currency conversion requires a sourced rate and timestamp; otherwise flag mismatched currencies.

## E. Interests
| Field | Type | Default | Required and validation |
| --- | --- | --- | --- |
| interests.categories | enum[] | [] | Optional; museums, history, architecture, nature, shopping, nightlife, adventure, local_experiences, other |
| interests.other | string | "" | Required nonempty if other selected |
| interests.avoid | string[] | [] | Optional; trim and remove blank entries |

If no interests are selected, use a varied plan and explain the assumption.

## F. Food
| Field | Type | Default | Required and validation |
| --- | --- | --- | --- |
| food.cuisines | string[] | [] | Optional; empty means no preference |
| food.dietary_restrictions | string[] | [] | Optional; e.g. vegetarian, vegan, halal, gluten-free |
| food.allergies | string[] | [] | Optional; empty means none reported |
| food.preferred_meal_budget | money or null | null | Optional; per meal for entire party, >0 when supplied |
| food.meals_per_day | integer | 3 | 1–5 |

Allergies are hard filtering constraints; provider claims must include evidence/verification status. Never promise allergen-free food. Flag uncertainty and recommend direct restaurant confirmation. A per-meal target does not replace the whole-trip food ceiling. Count meals inside the actual trip window, not blindly three meals on arrival/departure days.

## G. Travel style
| Field | Type | Default | Required and validation |
| --- | --- | --- | --- |
| travel_style.pace | enum | balanced | relaxed, balanced, busy |
| travel_style.transport | enum[] | [walking, public_transit] | >=1 of walking, public_transit, taxi, bicycle, car |
| travel_style.max_walking_minutes_per_day | integer | 90 | >=0; zero means no walking legs |
| travel_style.accessibility_needs | string[] | [] | Optional; wheelchair access, step-free routes, etc. |
| travel_style.must_visit | string[] | [] | Optional; trim, remove blank entries |
| notes | string | "" | Optional |

Must-visit places that conflict with budget, opening hours, or accessibility are reported for user choice. Do not silently drop them.

## Submission and revision
1. Collect inputs and show only relevant conditional fields.
2. Validate types, required fields, date/time relationships, and conditional requirements. Show field-level errors; do not dispatch invalid requests.
3. Show normalized preferences for user review and warn about provisional travel details, unresolved addresses, and unknown costs.
4. Pass one immutable snapshot with schema_version="1.1" to all modules.
5. Coordinator uses tool results, tracks sources and assumptions, checks scheduling/budget constraints, and requests a module revision when a plan fails.
6. Keep preferences, candidate results, itinerary, and revision history in Streamlit session state. On user edits, invalidate affected results before rebuilding. Do not persist personal preferences in the repository.

## Responsibility
Nariman: travel details and accommodation.
Meroe: food fields and restaurant module.
Luiza: interests and activities.
Together: destination, budget, travel style, validation, and coordinator.

## Acceptance scenarios
- A train traveler can submit without any flight data.
- Switching booked accommodation to recommendations clears booked details and requires a nightly limit.
- A booked hotel name without an address is accepted as input but requires confirmed location before routing.
- Departure before arrival, missing child ages, invalid timezone, and negative money block submission.
- A same-day trip can skip accommodation.
- Unknown booked costs remain unknown in the budget summary.
- A three-person meal target of DKK 450 means DKK 450 for the party.
- Infeasible must-visits, allergies, or budgets produce explicit conflicts for revision.
