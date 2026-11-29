# Course alignment and implementation priorities
Reviewed 9 November 2026. Based on the nine course files supplied by the team. Source materials remain on the user's computer; this guide summarizes their relevance without redistributing the decks.

## Authoritative project expectations
Source: Brief Agentic AI Systems Fall 2026 (2).pdf, pp. 1–5.
- Team project, 3–4 students; team-based assessment (p. 2).
- Final presentation: 2 December, week 49 (p. 2). Presentation lasts 10–15 minutes (p. 4).
- Deliver a demoable code-based prototype, presentation, and lightweight documentation (pp. 2, 4).
- Explain problem/motivation, architecture, demo, learnings/challenges, and ethical/safety/technical reflections (p. 4).
- Document architecture, key decisions, limitations and run instructions (p. 4).
- The solution must benefit from an agentic approach beyond a simple prompt/chatbot (p. 2).
- Demonstrate appropriate tools, memory/context, multistep decisions and goal-directed behavior. Not every feature is mandatory; multi-agent collaboration is optional (p. 3).
- LangChain/LangGraph or alternatives are acceptable; RAG is relevant where useful (p. 1).
- Assessment emphasizes concept alignment, thoughtful design, experimentation/reasoning, clear explanation, collaboration/reflection and theory-to-practice (p. 4).
- Production polish is not the objective (pp. 1, 4–5).

Lecture exercises are teaching examples, not automatically additional final-project requirements. The team's form, three workstreams and Copenhagen demo remain design choices. No need to reproduce every lecture notebook or add a vector database solely for coverage.

## Course concepts mapped to this project
| Material | Relevant pages/slides | Application |
| --- | --- | --- |
| AI System Development 1.pdf | 11, 19–30 | Goal-directed tools and actions; modular Python objects |
| AI System Development 2.pdf | 27–43, 44–55 | Minimal exposed interfaces; shared base models and specialized result classes; safe file handling |
| AI System Development 3.pdf | 16–36, 54–62 | Packages, virtual environments, dependencies, error handling, tests and secret configuration |
| AI System Development 4.pptx.pdf | 8–14, 17–31 | Programmatic model use, supported parameters, output limits, structured output |
| AI System Development 5 new.pdf | 7–18, 24–31 | Model messages, Pydantic, clearly typed/described tools and the model/tool loop |
| AI System Development 6.pdf | 6–25, 30–40, 43–57 | Simplest sufficient architecture; supervisor/specialists; bounded revision; state, memory, recovery and observability |
| Lecture7_2026_working.pptx | 9, 18, 23, 27–40, 47–61 | Separate instructions/data; context budgets; prompt evaluation; untrusted tool content; validated outputs, narrow tools and secret protection |
| AI System Development 8.pptx | 6–20, 23–37, 42–52 | Static dependencies vs dynamic state vs cross-session memory; grounded retrieval; optional RAG/query routing |
| Brief Agentic AI Systems Fall 2026 (2).pdf | 1–5 | Deliverables, assessment and scope |

Some lecture title slides label Spring 2026 while the supplied brief states Fall 2026. Use the Fall brief for project dates and assessment; do not infer new requirements from title-slide inconsistencies. This review used extracted text, not a visual audit of every slide diagram.

## Current implementation: honest status
- Shared preferences schema 1.2 and the standalone form were merged to main through PR #2. The local cleanup reuses one Gradio form layout in standalone/full entry points.
- Restaurant live Google discovery, filtering, meal ranges, photos and grounded Azure explanations work locally. Live Aarhus observations are recorded in [Experiments](EXPERIMENTS.md). Azure explanations have also failed on some retries; deterministic results remain available.
- Restaurant work remains on feature/restaurants and in local unpublished changes; PR #1 is closed without merging.
- No autonomous search/observe/revise loop or LangChain implementation exists. Accommodation, activities and central scheduling still contain scaffolds. Session choices are not long-term memory or itinerary integration.
- Missing prices, holiday hours and dietary/allergy uncertainty remain explicit. General venue ranges are not guaranteed meal costs.

## Recommended next implementation
These are project recommendations derived from the course, not extra instructor mandates.

1. Improve reliability of Azure structured explanations and record reproducible live tests with provider/model/deployment, date, outcomes and failures, without secrets. Successful search and Azure calls have already been observed.
2. Add a restaurant agent with a narrow typed search tool. It receives validated food/location/budget context from the form, calls discovery, observes results, and returns validated candidate IDs and short evidence-based explanations. It must never invent venues, prices or allergy assurances.
3. Keep hard constraints in Python. Model ranking or explanations cannot restore candidates rejected by hard constraints.
4. Add a bounded decision loop: search → evaluate constraints/evidence → refine a permitted search parameter or ask the user about an infeasible request → return. Never relax allergies or explicit dietary requirements without user choice. Cap tool calls, tokens, duration and retries.
5. Store per-trip state: preferences version, candidates with provenance, tool outcomes, selected options, unresolved constraints and revision history. Pass only relevant context to the model. Runtime credentials are dependencies, never prompt content.
6. Integrate specialists under a simple supervisor/coordinator. Define which fields each owns and why this architecture helps; compare with a single-agent baseline rather than asserting three Python functions are three agents.
7. Demonstrate revision after a changed preference or failed constraint. Keep concise decision summaries, observed tool calls and outcomes; no need to expose private chain-of-thought.
8. Add RAG only if retrieving grounded menus, official attraction documents or travel policies helps a concrete requirement. Record provenance and freshness. Do not use a static vector store as a substitute for current restaurant availability.
9. Keep recommendations read-only. No booking/payment tools. Treat web records as untrusted data, allow-list actions, validate output IDs/URLs, redact logs, and test malicious instructions in restaurant descriptions.

## Member 2 evidence to collect
- A successful live discovery with real venue IDs, source URLs and retrieval time.
- Vegetarian request; strict budget; missing prices; no results; closure at a proposed meal time; allergy uncertainty.
- Provider timeout/rate-limit behavior and invalid API credentials, with graceful user-facing errors.
- One preference revision showing that previously saved constraints remain available without re-asking.
- Compare deterministic ranking with model-assisted ranking on the same input set. Record usefulness, constraint adherence, schema-valid output, latency, number of tool/model calls and cost/token usage when available.
- Keep mocked unit tests for reproducibility, but label them separately from live integration evidence. Test-only synthetic records are not user-facing discovery results.

## Lightweight experiment log
For each experiment record: date, author, hypothesis, input/scenario (redacted), configuration/prompt version, tool observations, expected result, actual result, pass/fail, interpretation and next change. A failed live call is valid learning evidence; it is not evidence that live discovery works.

## Presentation plan (suggested 12 minutes)
- 1 minute: traveler problem and why a single prompt is insufficient.
- 2 minutes: architecture, shared contract, tools and state.
- 4 minutes: working demo including one revision and honest missing-data behavior.
- 2 minutes: experiments, comparison and a failure/recovery example.
- 2 minutes: security, limitations and design tradeoffs.
- 1 minute: individual contributions, collaboration and next improvements.

## Working rules for future changes
Consult this guide and relevant source lecture when implementing each feature. Keep assessment facts separate from recommendations. Update status from actual tests, not intentions. Keep course files, extracted lecture text, API keys and personal traveler data out of GitHub. Prioritize a small explainable working agentic loop over more interface polish or unnecessary infrastructure.
