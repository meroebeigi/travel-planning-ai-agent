import unittest
from decimal import Decimal
from modules.accommodation import recommend
from tests.test_integration import preferences

class ModuleTests(unittest.TestCase):
    def test_no_provider_results(self):
        result = recommend(preferences(), candidates=[])
        self.assertEqual(result.agent, "accommodation")
        self.assertEqual(result.status, "partial")
        self.assertFalse(result.recommendations)

    def test_nightly_budget_excludes_expensive_hotel(self):
        trip = preferences()
        trip.accommodation.max_price_per_night = Decimal("1000")
        result = recommend(trip, candidates=[
            {"type": "node", "id": 1, "tags": {"name": "Five-star hotel", "tourism": "hotel", "stars": "5"}},
            {"type": "node", "id": 2, "tags": {"name": "Three-star hotel", "tourism": "hotel", "stars": "3"}},
        ])
        self.assertEqual([candidate.name for candidate in result.recommendations], ["Three-star hotel"])
        self.assertEqual(result.recommendations[0].estimated_party_cost, Decimal("2250"))

    def test_nightly_budget_covers_all_rooms(self):
        trip = preferences()
        trip.accommodation.rooms = 2
        trip.accommodation.max_price_per_night = Decimal("1000")
        hotel = {"type": "node", "id": 2, "tags": {"name": "Three-star hotel", "tourism": "hotel", "stars": "3"}}
        self.assertFalse(recommend(trip, candidates=[hotel]).recommendations)
        trip.accommodation.max_price_per_night = Decimal("1500")
        self.assertEqual(recommend(trip, candidates=[hotel]).recommendations[0].estimated_party_cost, Decimal("4500"))
