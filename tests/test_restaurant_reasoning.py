import unittest
from unittest.mock import MagicMock
from types import SimpleNamespace
from modules.restaurants.main_restaurant import explain_options, ReasoningOutput, Selection
from modules.restaurants import RestaurantResult, RestaurantCandidate
from tests.test_integration import data

class ReasoningTests(unittest.TestCase):
    def result(self):
        return RestaurantResult(agent="restaurants",status="partial",recommendations=[
            RestaurantCandidate(id="google-place-1",name="Provider record",currency="DKK",
                explanation="Price unknown",cuisine=["Italian"],dietary_options=["vegetarian"],
                dietary_status="community_reported",allergy_status="none_reported",
                data_status="live_google_places",reason="Price unknown",score=1,
                confirmation_required=["Confirm price"])])
    def client(self, ids):
        c=MagicMock()
        c.chat.completions.parse.return_value=SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(parsed=ReasoningOutput(
                selections=[Selection(restaurant_id=i,reason="Listed vegetarian option") for i in ids],
                summary="Confirm unknown details.")))],usage=None)
        return c
    def test_grounded_selection(self):
        c=self.client(["google-place-1"])
        out=explain_options(data(),self.result(),client=c,deployment="test")
        self.assertEqual(out["status"],"ok")
        self.assertEqual(self.result().recommendations[0].confirmation_required,["Confirm price"])
    def test_invented_or_duplicate_ids_rejected(self):
        for ids in [["invented"],["google-place-1","google-place-1"]]:
            out=explain_options(data(),self.result(),client=self.client(ids),deployment="test")
            self.assertEqual(out["status"],"error")
    def test_no_results_no_model_call(self):
        c=self.client([])
        out=explain_options(data(),RestaurantResult(agent="restaurants",status="partial"),client=c)
        self.assertEqual(out["status"],"skipped")
        c.chat.completions.parse.assert_not_called()
    def test_api_error_redacted(self):
        c=self.client([])
        c.chat.completions.parse.side_effect=RuntimeError("SECRET_SHOULD_NOT_APPEAR")
        out=explain_options(data(),self.result(),client=c,deployment="test")
        self.assertNotIn("SECRET_SHOULD_NOT_APPEAR",str(out))
