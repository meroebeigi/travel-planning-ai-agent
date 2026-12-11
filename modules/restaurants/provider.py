"""Google Places discovery for the coordinator and restaurant module."""
from shared.models import TripPreferences
from .main_restaurant import DiscoveryError, search_google


def search_live(preferences):
    return search_google(TripPreferences.model_validate(preferences))
