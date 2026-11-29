import unittest
from decimal import Decimal
from modules.flights_hotels import recommend, search_live_flights
from tests.test_integration import preferences, data


class FlightHotelTests(unittest.TestCase):
    def test_live_recommendations_returned(self):
        p = preferences()
        result = recommend(p)
        self.assertEqual(result.agent, "accommodation")
        self.assertIn(result.status, ("ok", "partial"))
        if result.status == "ok":
            self.assertTrue(len(result.recommendations) > 0)
            rec = result.recommendations[0]
            self.assertTrue(rec.name)
            self.assertEqual(rec.currency, p.budget.currency)
            self.assertIsNotNone(rec.estimated_party_cost)
            self.assertTrue(rec.explanation)

    def test_mock_candidates_ranking_and_budget(self):
        p = preferences()
        mock_candidates = [
            {
                "type": "node",
                "id": 1001,
                "tags": {
                    "name": "Budget Central Hostel",
                    "tourism": "hostel",
                    "addr:street": "Vesterbrogade",
                    "addr:housenumber": "10",
                    "addr:city": "Copenhagen",
                    "website": "https://example.com/hostel",
                },
            },
            {
                "type": "node",
                "id": 1002,
                "tags": {
                    "name": "Grand Palace Hotel",
                    "tourism": "hotel",
                    "stars": "5",
                    "addr:city": "Copenhagen",
                },
            },
        ]
        result = recommend(p, candidates=mock_candidates)
        self.assertEqual(result.agent, "accommodation")
        self.assertEqual(result.status, "ok")
        self.assertTrue(len(result.recommendations) >= 1)
        self.assertEqual(result.recommendations[0].name, "Budget Central Hostel")
        self.assertIn("https://example.com/hostel", result.recommendations[0].source_url)

    def test_filter_out_hotels_above_nightly_budget(self):
        """Ensure properties above the nightly budget are excluded and not artificially lowered."""
        p = preferences()
        p.accommodation.max_price_per_night = Decimal("1000")
        mock_candidates = [
            {
                "type": "node",
                "id": 2001,
                "tags": {
                    "name": "Luxury 5-Star Hotel",
                    "tourism": "hotel",
                    "stars": "5",
                    "addr:city": "Copenhagen",
                },
            },
            {
                "type": "node",
                "id": 2002,
                "tags": {
                    "name": "Charming 3-Star Hotel",
                    "tourism": "hotel",
                    "stars": "3",
                    "addr:city": "Copenhagen",
                },
            },
        ]
        result = recommend(p, candidates=mock_candidates)
        self.assertEqual(result.agent, "accommodation")
        self.assertEqual(result.status, "ok")
        names = [r.name for r in result.recommendations]
        # Luxury 5-Star Hotel (estimated at 1800 DKK) must be excluded, not lowered to 920 DKK
        self.assertNotIn("Luxury 5-Star Hotel", names)
        # Charming 3-Star Hotel (estimated at 750 DKK) is within 1000 DKK nightly budget and retained
        self.assertIn("Charming 3-Star Hotel", names)
        self.assertEqual(len(result.recommendations), 1)
        # Original rate preserved: 750 DKK * 3 nights * 1 room = 2250 DKK total party cost
        self.assertEqual(result.recommendations[0].estimated_party_cost, Decimal("2250"))

    def test_all_candidates_above_budget_returns_partial(self):
        """When all candidates exceed nightly budget, return status partial with no recommendations."""
        p = preferences()
        p.accommodation.max_price_per_night = Decimal("500")
        mock_candidates = [
            {
                "type": "node",
                "id": 2001,
                "tags": {
                    "name": "Luxury 5-Star Hotel",
                    "tourism": "hotel",
                    "stars": "5",
                    "addr:city": "Copenhagen",
                },
            },
        ]
        result = recommend(p, candidates=mock_candidates)
        self.assertEqual(result.status, "partial")
        self.assertEqual(len(result.recommendations), 0)
        self.assertTrue(any("budget" in w.lower() for w in result.warnings))

    def test_accommodation_not_needed(self):
        p = preferences()
        p.accommodation.needed = False
        result = recommend(p)
        self.assertEqual(result.agent, "accommodation")
        self.assertEqual(result.status, "ok")
        self.assertEqual(len(result.recommendations), 0)
        self.assertIn("not required", result.warnings[0].lower())

    def test_already_booked_accommodation(self):
        d = data()
        d["accommodation"].update(
            already_booked=True,
            name="The Standard Hotel",
            address="Havnegade 44, Copenhagen",
            booked_total_cost=2500,
            types=[],
            max_price_per_night=None,
        )
        from shared.validation import validate_preferences

        p = validate_preferences(d)
        result = recommend(p)
        self.assertEqual(result.agent, "accommodation")
        self.assertEqual(result.status, "ok")
        self.assertEqual(len(result.recommendations), 1)
        rec = result.recommendations[0]
        self.assertEqual(rec.id, "booked-stay")
        self.assertEqual(rec.name, "The Standard Hotel")
        self.assertEqual(rec.estimated_party_cost, Decimal("2500"))

    def test_flight_search_interface(self):
        flights = search_live_flights(
            origin="LON",
            destination="CPH",
            departure_date="2026-12-10",
            return_date="2026-12-13",
            adults=2,
            currency="DKK",
        )
        self.assertTrue(len(flights) > 0)
        self.assertEqual(flights[0]["origin"], "LON")
        self.assertEqual(flights[0]["destination"], "CPH")


if __name__ == "__main__":
    unittest.main()
