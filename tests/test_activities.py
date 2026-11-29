import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from modules.activities import recommend
from modules.activities.research import search_activities
from tests.test_integration import preferences

class ModuleTests(unittest.TestCase):
    def test_reports_missing_deepseek_key(self):
        with patch.dict("os.environ", {"DEEPSEEK_API_KEY": ""}):
            result = recommend(preferences())
        self.assertEqual(result.agent, "activities")
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.recommendations)
        self.assertIn("DEEPSEEK_API_KEY", result.warnings[0])

    def test_deepseek_search_keeps_only_sourced_activities(self):
        source = "https://museum.example/visit"
        entries = [
            dict(id="museum", name="Museum", description="Local history.", category="Culture", source_url=source),
            dict(id="unknown", name="Unknown museum", description="Art.", category="Culture", source_url="https://unverified.example"),
        ]
        action = Mock()
        action.model_dump.return_value = {"sources": [{"url": source}]}
        response = SimpleNamespace(
            output=[SimpleNamespace(type="web_search_call", status="completed", action=action, model_extra={})],
            output_text=json.dumps({"activities": entries}),
        )
        with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "test-key", "DEEPSEEK_MODEL": "deepseek-flash"}):
            with patch("modules.activities.research.OpenAI") as client:
                request = client.return_value.responses.create
                request.return_value = response
                activities = search_activities("Copenhagen, Denmark", {})
        self.assertEqual([activity.id for activity in activities], ["museum"])
        self.assertEqual(request.call_args.kwargs["tools"], [{"type": "deepseek_web_search"}])
