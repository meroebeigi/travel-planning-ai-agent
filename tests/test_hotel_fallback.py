import os
import tempfile
import unittest
from unittest.mock import patch

from modules.accommodation.accommodation import recommend
from modules.accommodation.overpass import OverpassUnavailable
from tests.test_integration import preferences


class HotelFallbackTests(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        env = patch.dict(os.environ, WANDER_HOTEL_CACHE=cache.name)
        env.start()
        self.addCleanup(env.stop)
        self.trip = preferences()
        self.trip.accommodation.types = ["hotel"]
        self.trip.accommodation.rooms = 1
        self.trip.accommodation.max_price_per_night = 1500

    @patch("modules.accommodation.accommodation.search_osm_accommodations")
    def test_persisted_search_reapplies_budget(self, search):
        search.return_value = [{"id": 1, "tags": {"name": "Fixture", "tourism": "hotel"}}]
        self.assertTrue(recommend(self.trip).recommendations)
        search.side_effect = OverpassUnavailable()
        self.trip.accommodation.max_price_per_night = 100
        result = recommend(self.trip)
        self.assertFalse(result.recommendations)
        self.assertIn("Saved results", " ".join(result.warnings))
        self.assertIn("nightly ceiling", " ".join(result.warnings))

    @patch("modules.accommodation.accommodation.search_osm_accommodations", side_effect=OverpassUnavailable())
    def test_first_run_paris_outage(self, search):
        self.trip.destination.city = "Paris"
        self.trip.destination.country = "France"
        result = recommend(self.trip)
        self.assertTrue(result.recommendations)
        self.assertIn("Opéra area", " ".join(result.warnings))
        self.trip.accommodation.types = ["hostel"]
        self.assertFalse(recommend(self.trip).recommendations)

    @patch("modules.accommodation.accommodation.search_osm_accommodations", return_value=[])
    def test_completed_empty_search_kept(self, search):
        self.trip.destination.city = "Paris"
        self.trip.destination.country = "France"
        self.assertFalse(recommend(self.trip).recommendations)
