"""Restaurant result presentation; no provider/model calls while rendering."""
from urllib.parse import urlparse
import streamlit as st

def safe_source(url):
    parsed = urlparse(url or "")
    return parsed.scheme == "https" and parsed.hostname in ("www.openstreetmap.org", "maps.google.com", "www.google.com")

def render_meals(output):
    groups = output.get("meals", {})
    if not groups:
        return
    labels = {"breakfast":"☀️ Breakfast", "lunch":"🥗 Lunch", "dinner":"🌙 Dinner", "snacks":"🍦 Snacks"}
    tabs = st.tabs([labels.get(meal, meal.title()) for meal in groups])
    ai_reasons = {s["restaurant_id"]: s["reason"] for s in output.get("ai", {}).get("selections", [])}
    for tab, (meal, group) in zip(tabs, groups.items()):
        with tab:
            st.caption(group["message"])
            if not group["options"]:
                st.info("No matching places found yet. You can adjust your preferences or try the search again later.")
            for item in group["options"]:
                venue = item["restaurant"]
                with st.container(border=True):
                    details, price = st.columns([3, 1])
                    with details:
                        # Plain text rendering keeps external venue names out of HTML.
                        st.subheader(venue["name"])
                        st.caption(" · ".join(venue.get("cuisine", [])) or "Cuisine not listed")
                        if venue.get("address"):
                            st.write(venue["address"])
                    with price:
                        value = venue.get("estimated_meal_price")
                        price_range = venue.get("price_range")
                        if price_range:
                            from decimal import Decimal
                            low, high = price_range["minimum"], price_range["maximum"]
                            suffix = price_range["currency"]
                            st.write("**Venue range / person**")
                            st.write(f"{low}–<{high} {suffix}" if high is not None else f"{low}+ {suffix}")
                            if item.get("party_size"):
                                party = item["party_size"]
                                party_low = Decimal(low) * party
                                party_high = Decimal(high) * party if high is not None else None
                                st.caption(f"Party estimate: {party_low}–<{party_high} {suffix}" if party_high is not None else f"Party estimate: {party_low}+ {suffix}")
                            st.caption("General venue estimate; not a price for this specific meal.")
                        else:
                            st.write("**Party meal estimate**")
                            st.write(f"{value} {venue['currency']}" if value is not None else "Numeric range not available")
                    st.caption(item["meal_reason"])
                    if item.get("budget_reason"):
                        st.write(item["budget_reason"])
                    if venue.get("data_status") == "live_google_places":
                        st.caption("Google Maps")
                        if venue.get("price_level"):
                            st.caption("Price category: " + venue["price_level"].removeprefix("PRICE_LEVEL_").replace("_", " ").lower())
                        for attribution in venue.get("attributions", []):
                            st.caption(attribution.get("provider", ""))
                    if venue["id"] in ai_reasons:
                        st.write("AI suggestion: " + ai_reasons[venue["id"]])
                    if venue.get("confirmation_required"):
                        with st.expander("What to confirm before visiting"):
                            for note in venue["confirmation_required"]:
                                st.write("• " + note)
                    if safe_source(venue.get("source_url")):
                        st.link_button("View on Google Maps ↗" if venue.get("data_status") == "live_google_places" else "Explore on OpenStreetMap ↗", venue["source_url"])
