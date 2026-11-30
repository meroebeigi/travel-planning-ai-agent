import json
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
from modules.restaurants.provider import search_live, DiscoveryError
from modules.restaurants import recommend

def prefs():
    return json.loads((Path(__file__).resolve().parents[1]/"shared/sample_input.json").read_text())

class ProviderTests(unittest.TestCase):
    def test_live_mapping_and_minimal_query(self):
        payload={"elements":[{"type":"node","id":123,"lat":55.6,"lon":12.5,"tags":{"name":"Test provider record","cuisine":"italian; pizza","diet:vegetarian":"yes","opening_hours":"Mo-Su 12:00-22:00"}}]}
        response=MagicMock()
        response.__enter__.return_value.read.return_value=json.dumps(payload).encode()
        with patch("modules.restaurants.provider.urlopen",return_value=response) as call:
            row=search_live(prefs())[0]
        self.assertEqual(row["data_status"],"live_openstreetmap")
        self.assertEqual(row["dietary_options"],["vegetarian"])
        self.assertIsNone(row["price_per_person"])
        self.assertTrue(row["source_url"].endswith("/node/123"))
        self.assertNotIn(b"allergies",call.call_args.args[0].data)
    def test_timeout_no_fallback(self):
        with patch("modules.restaurants.provider.urlopen",side_effect=TimeoutError):
            result=recommend(prefs())
        self.assertEqual(result.status,"error")
        self.assertFalse(result.recommendations)
    def test_partial_provider_response_rejected(self):
        response=MagicMock()
        response.__enter__.return_value.read.return_value=b'{"elements":[],"remark":"timeout"}'
        with patch("modules.restaurants.provider.urlopen",return_value=response):
            with self.assertRaises(DiscoveryError):
                search_live(prefs())
