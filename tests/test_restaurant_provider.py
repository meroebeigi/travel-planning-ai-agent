import json
import unittest
from unittest.mock import patch
from pathlib import Path
from modules.restaurants.main_restaurant import search_live, DiscoveryError
from modules.restaurants import recommend

def prefs():
    return json.loads((Path(__file__).parent / "fixtures/preferences_v1_1.json").read_text())

class ProviderTests(unittest.TestCase):
    def test_missing_key_stops_before_network_request(self):
        with patch("modules.restaurants.main_restaurant.settings", return_value={}), patch(
            "modules.restaurants.main_restaurant.urlopen"
        ) as request:
            with self.assertRaisesRegex(DiscoveryError, "GOOGLE_PLACES_API_KEY"):
                search_live(prefs())
            result = recommend(prefs())
        request.assert_not_called()
        self.assertEqual(result.status, "error")
        self.assertFalse(result.recommendations)
