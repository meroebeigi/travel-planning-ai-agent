import unittest
from datetime import date,time
from types import SimpleNamespace as NS
from modules.activities.meal_venues import assign_meal_venues
from modules.activities.schemas import ItineraryItem, RestaurantOption


class MealVenueTests(unittest.TestCase):
    def run_day(self, latitude, weekly_hours=None):
        museum = ItineraryItem(item_type="activity", activity_id="museum", title="Museum",
                               description="Visit", start_time=time(11), end_time=time(13))
        day = NS(date=date(2026,12,11), items=[museum])
        itinerary = NS(days=[day], warnings=[])
        cafe = RestaurantOption(name="City cafe", address="Aarhus", source_url="https://example.org",
                                latitude=56.15, longitude=10.2, weekly_hours=weekly_hours)
        prefs = NS(arrival_date=day.date, departure_date=day.date, arrival_time=time(8), departure_time=time(18))
        assign_meal_venues(itinerary, NS(activities=[NS(id="museum", latitude=latitude, longitude=10.2)],
                          selected_meals={"breakfast":[cafe],"snack":[cafe]}, preferences=prefs))
        return [i.meal_details for i in day.items if i.meal_details], itinerary.warnings

    def test_nearby_breakfast_and_coffee_are_independent(self):
        meals, warnings = self.run_day(56.16)
        self.assertEqual([(m.meal_type, m.restaurant.name) for m in meals],
                         [("breakfast","City cafe"),("snack","City cafe")])
        self.assertFalse(warnings)

    def test_day_trip_and_unknown_location_leave_venue_open(self):
        for latitude in (56.87, None):
            with self.subTest(latitude=latitude):
                meals, warnings = self.run_day(latitude)
                self.assertTrue(all(m.restaurant is None for m in meals))
                self.assertEqual(len(warnings),2)

    def test_picked_cafe_must_be_open_for_the_scheduled_meal(self):
        hours = {str(day): [] for day in range(7)}
        hours["4"] = [["14:00", "16:00"]]
        meals, warnings = self.run_day(56.16, hours)
        self.assertIsNone(meals[0].restaurant)
        self.assertEqual(meals[1].restaurant.name, "City cafe")
        self.assertEqual(len(warnings), 1)
