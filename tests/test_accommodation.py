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

    def test_proximity_filter_excludes_far_properties(self):
        trip = preferences()
        # Copenhagen center is approx (55.6761, 12.5683)
        # Close property: lat 55.678, lon 12.570 (~0.25 km)
        # Far property: lat 55.750, lon 12.600 (~8.5 km)
        candidates = [
            {"type": "node", "id": 10, "lat": 55.750, "lon": 12.600, "tags": {"name": "Far Hotel", "tourism": "hotel", "stars": "3"}},
            {"type": "node", "id": 11, "lat": 55.678, "lon": 12.570, "tags": {"name": "Central Hotel", "tourism": "hotel", "stars": "3"}},
        ]
        res = recommend(trip, candidates=candidates, max_distance_km=2.0)
        self.assertEqual([c.name for c in res.recommendations], ["Central Hotel"])
        self.assertIn("km from city center", res.recommendations[0].explanation)

    def test_room_type_rate_adjustment(self):
        trip = preferences()
        trip.accommodation.max_price_per_night = Decimal("2000")
        candidates = [
            {"type": "node", "id": 20, "tags": {"name": "Grand Hotel", "tourism": "hotel", "stars": "4"}}
        ]
        # Base 4-star is 1100 DKK. Single (0.8x) -> 880 DKK * 3 nights = 2640 DKK.
        res_single = recommend(trip, candidates=candidates, preferred_room_type="single")
        self.assertEqual(res_single.recommendations[0].estimated_party_cost, Decimal("2640"))
        self.assertIn("Single room setup", res_single.recommendations[0].explanation)

        # Family suite (1.4x) -> 1540 DKK * 3 nights = 4620 DKK.
        res_family = recommend(trip, candidates=candidates, preferred_room_type="family")
        self.assertEqual(res_family.recommendations[0].estimated_party_cost, Decimal("4620"))
        self.assertIn("Family room setup", res_family.recommendations[0].explanation)

    def test_sort_by_distance(self):
        trip = preferences()
        trip.accommodation.max_price_per_night = Decimal("2000")
        candidates = [
            {"type": "node", "id": 31, "lat": 55.690, "lon": 12.570, "tags": {"name": "Hotel Medium", "tourism": "hotel", "stars": "4"}},
            {"type": "node", "id": 32, "lat": 55.677, "lon": 12.569, "tags": {"name": "Hotel Nearest", "tourism": "hotel", "stars": "4"}},
        ]
        res = recommend(trip, candidates=candidates, sort_by="distance")
        self.assertEqual([c.name for c in res.recommendations], ["Hotel Nearest", "Hotel Medium"])
