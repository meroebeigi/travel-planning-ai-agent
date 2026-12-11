# Live discovery verification

12 November 2026 · Run from the local project machine. No LLM calls, credentials, or personal preferences were sent.

| Check | Result | Elapsed |
| --- | --- | --- |
| Private.coffee /api/status | Read timeout | 12.29 s |
| Private.coffee homepage | HTTP 200 | 0.19 s |
| Private.coffee interpreter: small Copenhagen bounding box, three-record output, five-second query timeout | Read timeout | 12.14 s |
| Same query through overpass.kumi.systems | Read timeout | 12.18 s |

Conclusion: the website is reachable, but live API retrieval is not verified. The failure occurs with a tiny request independent of the application's city boundary resolution, filtering and Azure selection. This does not establish whether the cause is provider load/outage or the API route from this network. No restaurant records were retrieved, so venue accuracy and the end-to-end discovery workflow cannot be marked passed.

Next: test the tiny query from another network or configure a different suitable provider. Keep the existing error response; never replace failed requests with fictional results. Once a live query succeeds, inspect real records and source links before testing diet, meal group and app integration.

## Alternative provider: VK Maps

- Endpoint: https://maps.mail.ru/osm/tools/overpass/api/interpreter
- Small Copenhagen box (55.675,12.565,55.68,12.575), restaurants only, three-record output: HTTP 200 in 24.82 seconds.
- Returned OSM nodes: Il Ponte (279472282), La Galette (280466297), L'education Nationale (280466425), with coordinates, cuisine and source website tags.
- Cross-checked Il Ponte and L'education Nationale against https://www.ilponteitaliano.dk/ and https://www.leducation.dk/. Their websites identify Copenhagen restaurants; Il Ponte lists 16:00–23:00 and L'education lists 11:30–24:00. This is a spot-check, not complete menu/allergy verification.
- Full administrative city query: HTTP 504. Bounded centre query with up to 300 venues: client read timeout.
- Default endpoint changed to VK Maps, still configurable using OVERPASS_URL. Copenhagen uses a bounded centre query and explicitly discloses its scope. Other city boundary resolution remains unverified.
- 21 deterministic restaurant/provider/reasoning/meal tests pass. Successful broad-query end-to-end app retrieval remains unverified. Do not describe this provider as reliably working yet.
