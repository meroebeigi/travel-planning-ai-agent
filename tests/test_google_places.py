import json
import unittest
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from shared.models import TripPreferences
from tests.test_integration import data
from modules.restaurants.main_restaurant import search_google, weekly_hours
from modules.restaurants.main_restaurant import DiscoveryError
from modules.restaurants import recommend

class GoogleTests(unittest.TestCase):
    def response(self, payload):
        r=MagicMock()
        r.__enter__.return_value.read.return_value=json.dumps(payload).encode()
        return r
    @patch('modules.restaurants.main_restaurant.settings',return_value={'GOOGLE_PLACES_API_KEY':'test-only'})
    def test_mapping_dedup_and_missing_fields(self, _):
        place={'id':'one','displayName':{'text':'Test record'},'servesBreakfast':False,
               'servesLunch':True,'servesVegetarianFood':True,'priceLevel':'PRICE_LEVEL_MODERATE',
               'types':['italian_restaurant'],'businessStatus':'OPERATIONAL',
               'googleMapsUri':'https://maps.google.com/?cid=1'}
        with patch('modules.restaurants.main_restaurant.urlopen', return_value=self.response({'places':[place]})) as call:
            rows=search_google(TripPreferences.model_validate(data()))
        self.assertEqual(call.call_count,3)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['meal_services'],{'breakfast':'no','lunch':'yes'})
        self.assertIsNone(rows[0]['price_per_person'])
        self.assertEqual(rows[0]['dietary_options'],['vegetarian'])
        result=recommend(data(),candidates=rows)
        self.assertEqual(result.recommendations[0].price_level,'PRICE_LEVEL_MODERATE')
        request=call.call_args.args[0]
        self.assertNotIn(b'allergies',request.data)
        self.assertNotIn(b'test-only',request.data)
    @patch('modules.restaurants.main_restaurant.settings',return_value={'GOOGLE_PLACES_API_KEY':'test-only'})
    def test_error_does_not_echo_credentials(self, _):
        with patch('modules.restaurants.main_restaurant.urlopen',side_effect=HTTPError('url',403,'secret text',{},None)):
            with self.assertRaises(DiscoveryError) as ctx:
                search_google(TripPreferences.model_validate(data()))
        self.assertIn('403',str(ctx.exception))
        self.assertNotIn('secret text',str(ctx.exception))
    @patch('modules.restaurants.main_restaurant.settings',return_value={'GOOGLE_PLACES_API_KEY':'test-only'})
    def test_closed_business_excluded(self, _):
        with patch('modules.restaurants.main_restaurant.urlopen',return_value=self.response({'places':[{'id':'closed','businessStatus':'CLOSED_PERMANENTLY'}]})):
            self.assertFalse(search_google(TripPreferences.model_validate(data()),categories=('restaurant',)))
    def test_google_weekday_and_overnight(self):
        hours=weekly_hours({'periods':[{'open':{'day':1,'hour':18},'close':{'day':2,'hour':1}}]})
        self.assertEqual(hours['0'],[['18:00','01:00']])
        self.assertIsNone(weekly_hours({}))
