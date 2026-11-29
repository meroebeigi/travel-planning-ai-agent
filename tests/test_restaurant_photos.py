import json
import unittest
from unittest.mock import MagicMock, patch
from modules.restaurants.main_restaurant import fetch_place_photo, attach_meal_photos, google_image_url

class PhotoChoiceTests(unittest.TestCase):
    @patch("modules.restaurants.main_restaurant.settings", return_value={"GOOGLE_PLACES_API_KEY": "test-secret"})
    def test_photo_resolution_keeps_key_out_of_url(self, _):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({"photoUri": "https://lh3.googleusercontent.com/photo"}).encode()
        photo = {"name": "places/place123/photos/ref123", "authorAttributions": [{"displayName": "Photographer"}]}
        with patch("modules.restaurants.main_restaurant.urlopen", return_value=response) as call:
            result = fetch_place_photo(photo)
        self.assertNotIn("test-secret", call.call_args.args[0].full_url)
        self.assertNotIn("test-secret", str(result))
        self.assertEqual(result["authors"][0]["displayName"], "Photographer")
        self.assertFalse(google_image_url("https://googleusercontent.com.evil.test/photo"))
        self.assertFalse(google_image_url("https://lh3.googleusercontent.com/photo?key=secret"))

    def test_one_photo_request_for_venue_in_multiple_meals(self):
        groups = {meal: {"options": [{"restaurant": {"id": "same", "photos": [{"name": "places/id/photos/ref"}]}}]} for meal in ("breakfast", "lunch")}
        with patch("modules.restaurants.main_restaurant.fetch_place_photo", return_value={"url": "https://lh3.googleusercontent.com/p"}) as fetch:
            attach_meal_photos(groups)
        self.assertEqual(fetch.call_count, 1)
        self.assertNotIn("photos", groups["lunch"]["options"][0]["restaurant"])
        self.assertEqual(groups["breakfast"]["options"][0]["photo"], groups["lunch"]["options"][0]["photo"])

    def test_photo_failure_is_nonfatal(self):
        with patch("modules.restaurants.main_restaurant.settings", return_value={"GOOGLE_PLACES_API_KEY": "test"}), patch("modules.restaurants.main_restaurant.urlopen", side_effect=TimeoutError):
            self.assertIsNone(fetch_place_photo({"name": "places/id/photos/ref"}))
        self.assertIsNone(fetch_place_photo({"name": "https://evil.test/photo"}))
