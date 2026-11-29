# Experiments and live observations

## Current observed outcomes · 18 November 2026

- Google Places initially returned HTTP 403. The allowed server IP did not match the outbound test IP. After the user updated the restriction, Aarhus live discovery succeeded.
- Repeated Aarhus tests returned 13–15 filtered venues as provider responses varied. Each meal category showed up to five choices. Counts are observations, not guarantees of exhaustive coverage.
- Google photo requests displayed actual venue images, available author credits/profile links and original-photo links in the local UI.
- Gradio tests exercised saved-schema validation, invalid destination input, meal switching and a venue choice shared between meal groups.
- Azure structured explanations succeeded on some live tests and failed on others. The UI retained deterministic live recommendations when Azure failed. This is a known reliability limitation, not a claimed resolved failure.
- Runtime discovery never substituted synthetic test restaurants. Unit tests mock HTTP/model calls to remain reproducible and avoid spending API quota.

Record future experiments with date, author, hypothesis, redacted input/configuration, expected/actual results, latency/calls/tokens when available, and interpretation. Do not commit secrets, full provider responses or traveler details.
