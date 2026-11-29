"""Public restaurant interface; implementation lives in main_restaurant.py."""
from .main_restaurant import (
    recommend, search_restaurants, RestaurantCandidate, RestaurantResult,
    recommend_with_reasoning,
)

__all__ = [
    "recommend", "search_restaurants", "RestaurantCandidate", "RestaurantResult",
    "recommend_with_reasoning",
]
