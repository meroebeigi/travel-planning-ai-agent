"""Luiza's sourced activity research using DeepSeek's native web search."""
import json
import os

from openai import OpenAI

from .schemas import Activity, ActivityExtraction


class ResearchConfigurationError(RuntimeError):
    """The activity provider is missing its API key."""


def search_activities(destination: str, preferences: dict, max_results: int = 15) -> list[Activity]:
    """Research real activities and retain entries with a URL from the search."""
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise ResearchConfigurationError("Add DEEPSEEK_API_KEY to .env.local and restart Gradio to search activities.")

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com", timeout=90, max_retries=0)
    response = client.responses.create(
        model=os.getenv("DEEPSEEK_MODEL") or "deepseek-flash",
        reasoning={"effort": "none"},
        tools=[{"type": "deepseek_web_search"}],
        max_output_tokens=8000,
        instructions=(
            "You are a travel research assistant. Use web search to find real tourist and leisure "
            "activities for the destination. Prioritize the travel dates, interests, and accessibility needs. "
            "Prefer distinct places across multiple categories. Return a JSON object, without Markdown, "
            'such as {"activities":[{"id":"museum-1","name":"Museum name","description":"Short description",'
            '"category":"Museums & Culture","address":null,"special_notes":[],"source_url":"exact search result URL"}]}. '
            "Copy each source_url exactly from a consulted search result. Use null for unknown optional "
            "details. Include sourced opening_hours, estimated_duration_hours, latitude and longitude when available. Never invent URLs, prices, opening hours, addresses, or other facts."
        ),
        input=json.dumps({"destination": destination, "preferences": preferences, "max_results": max_results}, ensure_ascii=False),
    )

    source_urls = set()
    for item in response.output:
        if item.type != "web_search_call" or item.status != "completed":
            continue
        action = item.action.model_dump() if item.action else {}
        source_urls.update(source["url"] for source in action.get("sources") or [] if source.get("url"))
        page = (item.model_extra or {}).get("page") or {}
        if page.get("url"):
            source_urls.add(page["url"])

    if not source_urls:
        return []
    content = response.output_text.strip()
    if content.startswith("```") and content.endswith("```"):
        content = content.partition("\n")[2].removesuffix("```").strip()
    extracted = ActivityExtraction.model_validate_json(content)

    if extracted.activities:
        print("\n--- Example extracted activity ---")
        print(extracted.activities[0].model_dump_json(indent=2))
        print(extracted.activities[1].model_dump_json(indent=2))
        print(extracted.activities[2].model_dump_json(indent=2))
        print(extracted.activities[3].model_dump_json(indent=2))
        print(extracted.activities[4].model_dump_json(indent=2))
    return [
        Activity.model_validate(item.model_dump())
        for item in extracted.activities
        if item.source_url in source_urls
    ][:max_results]
