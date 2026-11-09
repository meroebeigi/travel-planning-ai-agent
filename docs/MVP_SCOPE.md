# MVP scope
9 November 2026 · Target completion: 2 December 2026

Build a Streamlit travel planner for one city per trip, using Copenhagen as the demo. Users enter destination, party composition, dates, arrival/departure points, accommodation, budget, interests, food requirements, and travel style. The authoritative input contract is [FORM_SPEC.md](FORM_SPEC.md), version 1.1.

## Included
Accept booked or provisional flight details and non-flight arrivals. Accept an existing hotel or recommend accommodation. Recommend restaurants using location, budget, diet, and allergies; recommend activities using interests, dates, and budget. Estimate local travel times and produce a day-by-day itinerary with locations/map links and a cost breakdown. Label estimated or unverified data.

## Outside MVP
Flight search is a later extension. No actual reservations, payments, ticket purchases, multi-city optimization, or production user accounts. A working course prototype is the target.

## What makes it agentic
A central coordinator delegates to accommodation, restaurant, and activity agents. Agents call external information/location tools and return structured, sourced candidates. The coordinator maintains trip context and revision history, checks hours, travel time, conflicts, and budgets, then requests revised candidates when constraints fail. It records the reason for a revision and flags unresolved conflicts to the user. A single generated text response alone does not demonstrate this workflow.

## Team
Nariman: Flights & Accommodation (MVP: flight details only), codex/accommodation.
Meroe: Restaurants, codex/restaurants.
Luiza: Activities & Sightseeing, codex/activities.
Shared: form, contracts, coordinator, integration, and presentation.

## Foundation: 9–11 November
Read and agree the form contract; resolve any changes together before module coding. Implement validation and fictional fixtures, then confirm each module accepts the same JSON and returns the existing shared module response contract. Use main for integration and pull requests for module work.

## Evidence for the course
Deliver a working agentic prototype, a 10–15-minute presentation, and lightweight documentation. Keep a short experiment log showing tool calls, context updates, failed constraints and revisions, and collaboration through pull requests. Demonstrate a normal Copenhagen trip and a constrained trip that forces revision.
