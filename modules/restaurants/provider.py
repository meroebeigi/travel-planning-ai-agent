"""Discover restaurants using Google Places."""
from shared.models import TripPreferences

from .google_places import search_google


class DiscoveryError(RuntimeError):
    pass


def search_live(preferences):
    return search_google(TripPreferences.model_validate(preferences))
