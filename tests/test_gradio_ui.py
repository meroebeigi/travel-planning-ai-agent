import unittest
from copy import deepcopy
from unittest.mock import patch
from agent.itinerary import build_itinerary
from modules.activities.schemas import Activity
from ui.restaurant_results import build_app, search_preferences, search_trip, set_choice, card_html, picks_html
from ui.preferences import build_preferences, save_preferences
from shared.models import TripPreferences

class GradioUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = build_app()
        cls.defaults = cls.demo.preference_defaults

    def values(self, **changes):
        values = deepcopy(self.defaults)
        values.update(changes)
        return values

    def test_real_form_defaults_match_shared_schema(self):
        saved = build_preferences(self.values())
        self.assertEqual(saved["destination"]["city"], "Aarhus")
        self.assertEqual(saved["food"]["meal_budgets"]["lunch"]["maximum"], "300")
        TripPreferences.model_validate(saved)

    def test_different_timezone_and_destination_travel_cost(self):
        saved = build_preferences(self.values(city="Tokyo", country="Japan", zone="Asia/Tokyo", destination_cost="1000"))
        self.assertTrue(saved["trip"]["arrival_at"].endswith("+09:00"))
        self.assertEqual(saved["trip"]["destination_travel_total_cost"], "1000")

    def test_booked_hotel_does_not_require_search_fields(self):
        saved = build_preferences(self.values(hotel_booked=True, hotel_name="Booked hotel", nightly="", hotel_types=[]))
        self.assertEqual(saved["accommodation"]["name"], "Booked hotel")
        self.assertIsNone(saved["accommodation"]["max_price_per_night"])

    def test_invalid_dates_budget_and_ages_block_save(self):
        for changes in ({"departure_date": "2026-12-09"}, {"lunch_max": ""}, {"children": 1, "ages": ""}, {"adults": 1.5}):
            with self.subTest(changes=changes):
                saved, payload, status = save_preferences(self.values(**changes))
                self.assertFalse(saved)
                self.assertIn("Please check", status)

    def test_search_requires_saved_valid_input(self):
        with patch("ui.restaurant_results.recommend_with_reasoning") as search:
            output, status = search_preferences({}, True, True)
        search.assert_not_called()
        self.assertFalse(output)
        self.assertIn("Save valid", status)

    def test_choice_isolated_and_replaceable(self):
        previous = {}
        first = set_choice(previous, "venue", "Want to visit", "breakfast")
        second = set_choice(first, "venue", "Not interested", "breakfast")
        self.assertFalse(previous)
        self.assertEqual(first["breakfast"]["venue"], "Want to visit")
        self.assertEqual(second["breakfast"]["venue"], "Not interested")

    def test_external_card_text_is_escaped(self):
        item = {"restaurant": {"id": "v", "name": "<script>alert(1)</script>", "source_url": "javascript:alert(1)"}, "meal_reason": "<img onerror=evil>"}
        html = card_html(item, "breakfast")
        self.assertNotIn("<script>", html)
        self.assertNotIn("javascript:", html)
        self.assertIn("&lt;script&gt;", html)

    def test_restaurant_card_shows_short_labels_and_keeps_specific_warnings(self):
        item = {
            "restaurant": {
                "id": "v", "name": "City Cafe",
                "price_range": {"minimum": "10", "maximum": "20", "currency": "GBP"},
                "confirmation_required": [
                    "Opening hours and meal-time fit require confirmation",
                    "Allergies and cross-contact require direct restaurant confirmation",
                ],
            },
            "meal_suitability": "community_reported",
            "budget_fit": "in_range",
            "budget_reason": "Verbose budget explanation",
            "meal_reason": "Verbose meal explanation",
        }
        html = card_html(item, "breakfast")
        self.assertIn("Breakfast listed", html)
        self.assertIn("Within your range", html)
        self.assertIn("GBP / person", html)
        self.assertIn("Allergies and cross-contact", html)
        self.assertNotIn("Opening hours and meal-time fit", html)
        self.assertNotIn("Verbose", html)

    def test_search_preserves_saved_trip_identity(self):
        saved = build_preferences(self.values())
        response = {"restaurants": {"recommendations": [], "status": "partial"}, "ai": {"status": "skipped"}}
        with patch("ui.restaurant_results.recommend_with_reasoning", return_value=response) as search:
            output, status = search_preferences(saved, False, False)
        search.assert_called_once_with(saved, include_snacks=False, include_photos=False)
        self.assertEqual(output["trip_id"], saved["trip_id"])
        self.assertIn("Aarhus", status)

    def test_trip_search_returns_all_three_result_sections(self):
        saved = build_preferences(self.values(nightly="1000"))
        restaurant = {"restaurants": {"recommendations": [], "status": "partial"}, "ai": {"status": "skipped"}}
        hotel = {"type": "node", "id": 1, "tags": {"name": "City Hotel", "tourism": "hotel"}}
        activity = Activity(
            id="museum-2", name="City Museum", description="Local history.",
            category="Museum", source_url="https://museum.example/visit",
        )
        with (
            patch("ui.restaurant_results.recommend_with_reasoning", return_value=restaurant),
            patch("modules.accommodation.search_named_places", return_value=[hotel]),
            patch("modules.activities.search_activities", return_value=[activity]) as activity_search,
        ):
            output, status = search_trip(saved, True, False)
        self.assertIn("restaurants", output)
        self.assertEqual(output["accommodation"]["recommendations"][0]["name"], "City Hotel")
        self.assertEqual(output["activities"]["recommendations"][0]["source_url"], "https://museum.example/visit")
        self.assertEqual(activity_search.call_args.args[0], "Aarhus, Denmark")
        self.assertIn("Hotels: 1.  Activities: 1.", status)

    def test_itinerary_uses_selected_activity_and_restaurant_meal(self):
        saved = build_preferences(self.values(hotel_booked=True, hotel_name="Reserved stay"))
        cafe = {"restaurant": {"id": "cafe", "name": "City Cafe"}}
        results = {
            "trip_id": saved["trip_id"],
            "meals": {"breakfast": {"options": [cafe]}, "dinner": {"options": [cafe]}},
            "activities": {"recommendations": [{"id": "museum", "name": "City Museum"}, {"id": "other", "name": "Other museum"}]},
        }
        choices = set_choice({}, "cafe", "Want to visit", "dinner")
        itinerary = build_itinerary(saved, results, choices, ["museum"])
        self.assertIn("Thursday, 10 December 2026", itinerary)
        self.assertIn("Sunday, 13 December 2026", itinerary)
        self.assertIn("Visit City Museum", itinerary)
        self.assertIn("Dinner at City Cafe", itinerary)
        self.assertIn("Reserved stay", itinerary)
        self.assertNotIn("Other museum", itinerary)
        self.assertNotIn("Breakfast at City Cafe", itinerary)

    def test_same_restaurant_is_independently_selectable_for_breakfast_and_lunch(self):
        saved = build_preferences(self.values())
        cafe = {"restaurant": {"id": "cafe", "name": "City Cafe"}}
        results = {"trip_id": saved["trip_id"], "meals": {
            "breakfast": {"options": [cafe]}, "lunch": {"options": [cafe]},
        }}
        breakfast = set_choice({}, "cafe", "Want to visit", "breakfast")
        self.assertNotIn("lunch", breakfast)
        self.assertNotIn("City Cafe · Lunch", picks_html(results, saved, breakfast, []))
        both = set_choice(breakfast, "cafe", "Want to visit", "lunch")
        itinerary = build_itinerary(saved, results, both, [])
        self.assertIn("Breakfast at City Cafe", itinerary)
        self.assertIn("Lunch at City Cafe", itinerary)
        lunch_only = set_choice(both, "cafe", "Not interested", "breakfast")
        self.assertIn("City Cafe · Lunch", picks_html(results, saved, lunch_only, []))
        self.assertNotIn("City Cafe · Breakfast", picks_html(results, saved, lunch_only, []))

    def test_itinerary_uses_separate_activity_counts_between_meals(self):
        saved = build_preferences(self.values(arrival_time="08:00"))
        activities = [{"id": str(i), "name": f"Museum {i}"} for i in range(3)]
        results = {"trip_id": saved["trip_id"], "activities": {"recommendations": activities}}
        ids = [item["id"] for item in activities]
        itinerary = build_itinerary(saved, results, {}, ids, "0", "2")
        first_day, second_day = itinerary.split("### Friday", 1)
        self.assertIn("**14:00** · Visit Museum 0", first_day)
        self.assertIn("**17:00** · Visit Museum 1", first_day)
        self.assertNotIn("Visit Museum 2", first_day)
        self.assertIn("**14:00** · Visit Museum 2", second_day)
        empty_day_plan = build_itinerary(saved, results, {}, ids, "0", "0")
        self.assertNotIn("Visit Museum", empty_day_plan)
        self.assertIn("### Unscheduled picks", empty_day_plan)
