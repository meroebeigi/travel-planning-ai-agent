import unittest
from unittest.mock import patch

from modules.accommodation.area import hotel_scope
from modules.accommodation.overpass import search_named_places
from tests.test_integration import preferences


class HotelRadiusTests(unittest.TestCase):
    def setUp(self):
        self.trip = preferences()
        self.trip.destination.city = "Toronto"
        self.trip.destination.country = "Canada"
        self.trip.accommodation.preferred_area = None

    def test_radius_changes_keep_centre(self):
        city = hotel_scope(self.trip)
        self.assertEqual(city[2], 5000)
        self.trip.accommodation.preferred_area = "Union Station"
        station = hotel_scope(self.trip)
        wider = hotel_scope(self.trip, wider=True)
        self.assertNotEqual(city[:2], station[:2])
        self.assertEqual(station[2], 3000)
        self.assertEqual(wider[:2], station[:2])
        self.assertEqual(wider[2], 10000)

    @patch("modules.accommodation.overpass._fetch_places", return_value=[])
    def test_selected_city_coordinates_reach_query(self, fetch):
        self.trip.destination.city = "Ottawa"
        location = dict(city="Ottawa", country="Canada", latitude=45.42, longitude=-75.69)
        scope = hotel_scope(self.trip, location)
        search_named_places(self.trip, '["tourism"="hotel"]', scope)
        self.assertIn("around:5000,45.420000,-75.690000", fetch.call_args.args[0])
