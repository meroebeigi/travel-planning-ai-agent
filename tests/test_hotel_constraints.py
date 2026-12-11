import os
from tempfile import TemporaryDirectory
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

from modules.accommodation.ui import search_accommodations
from tests.test_integration import data


class HotelConstraintTests(TestCase):
    @patch("modules.accommodation.overpass._fetch_places")
    def test_form_enforces_area_and_both_limits(self, fetch):
        cache = TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        env = patch.dict(os.environ, WANDER_HOTEL_CACHE=cache.name)
        env.start()
        self.addCleanup(env.stop)
        trip = data()
        trip["destination"].update(city="Toronto", country="Canada", timezone="America/Toronto")
        trip["trip"].update(arrival_at="2027-03-01T10:00:00-05:00", departure_at="2027-03-03T18:00:00-05:00")
        trip["accommodation"].update(check_in_date="2027-03-01", check_out_date="2027-03-03",
                                     types=["hotel"], preferred_area="Union Station", rooms=2,
                                     max_price_per_night=2500)
        fetch.return_value = [{"type": "node", "id": 1, "tags": {"name": "Fixture", "tourism": "hotel", "stars": "4"}}]
        for nightly, stay, expected in [(2500, 4400, True), (2500, 4399, False), (2199, 4400, False)]:
            with self.subTest(nightly=nightly, stay=stay):
                trip["budget"]["accommodation_limit"] = stay
                trip["accommodation"]["max_price_per_night"] = nightly
                status, _, records = search_accommodations(trip)
                self.assertIn("Within 3 km of Union Station", status)
                self.assertIn("around:3000", fetch.call_args.args[0])
                self.assertEqual(bool(records["hotels"]), expected)
                if expected:
                    hotel = next(iter(records["hotels"].values()))
                    self.assertEqual(Decimal(hotel["estimated_party_cost"]), 4400)

