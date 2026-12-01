from unittest import TestCase
from unittest.mock import patch

from modules.restaurants import recommend
from modules.restaurants.provider import DiscoveryError, search_live
from tests.test_integration import data


class ProviderTests(TestCase):
    @patch("modules.restaurants.provider.search_google", return_value=[])
    def test_coordinator_uses_google(self, google):
        self.assertEqual(search_live(data()), [])
        self.assertEqual(google.call_args.args[0].destination.city, data()["destination"]["city"])

    @patch("modules.restaurants.main_restaurant.settings", return_value={})
    def test_missing_google_key(self, settings):
        with self.assertRaisesRegex(DiscoveryError, "GOOGLE_PLACES_API_KEY"):
            search_live(data())

    @patch("modules.restaurants.main_restaurant.settings", return_value={"GOOGLE_PLACES_API_KEY": "test"})
    @patch("modules.restaurants.main_restaurant.urlopen", side_effect=TimeoutError)
    def test_google_timeout(self, request, settings):
        result = recommend(data())
        self.assertEqual(result.status, "error")
        self.assertFalse(result.recommendations)
        self.assertEqual(request.call_count, 1)
