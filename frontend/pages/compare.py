import httpx
import pandas as pd
import streamlit as st

from frontend.client import API_URL
from frontend.ui import freshness, go_detail, illustration, money

st.title("A clearer choice.")
st.caption("Compare up to three places side by side. Select a room option to compare its actual costs.")
ids = list(st.session_state.compare)
if not ids:
    st.info("Tap + Compare on the places you like, then come back here.")
    if st.button("Explore places", type="primary"):
        st.switch_page("frontend/pages/explore.py")
    st.stop()

items = []
for property_id in ids:
    # A shortlisted property may have been unpublished since it was selected.
    try:
        response = httpx.get(f"{API_URL}/api/listings/{property_id}", timeout=15)
        if response.status_code == 404:
            st.warning(f"A selected place (#{property_id}) is no longer published. It has been removed from comparison.")
            st.session_state.compare.remove(property_id)
            continue
        response.raise_for_status()
        items.append(response.json())
    except httpx.HTTPError:
        st.error("Couldn't load the comparison. Please try again shortly.")
        st.stop()
if not items:
    st.stop()

selections = []
for column, listing in zip(st.columns(len(items)), items):
    with column, st.container(border=True):
        illustration(listing)
        st.subheader(listing["name"])
        room_id = st.selectbox(
            "Compare room option",
            [room["id"] for room in listing["rooms"]],
            format_func=lambda value, rooms=listing["rooms"]: next(room["label"] for room in rooms if room["id"] == value),
            key=f"compare_room_{listing['id']}",
        )
        room = next(room for room in listing["rooms"] if room["id"] == room_id)
        selections.append((listing, room))
        if st.button("View place →", key=f"compare_view_{listing['id']}", width="stretch"):
            go_detail(listing["id"])
        if st.button("Remove", key=f"compare_remove_{listing['id']}", width="stretch"):
            st.session_state.compare.remove(listing["id"])
            st.rerun()

table = {}
for listing, room in selections:
    table[f"{listing['name']} · #{listing['id']}"] = {
        "Campus": listing["campus"]["name"],
        "Room option": room["label"],
        "Accommodation for": listing["accommodation_for"],
        "Monthly rent / person": money(room["rent"]),
        "Mandatory monthly charges": money(room["monthly_charges"]),
        "Monthly total / person": money(room["monthly_total"]),
        "Refundable deposit": money(room["deposit"]),
        "One-time fee": money(room["one_time_fee"]),
        "Initial move-in estimate": money(room["move_in_total"]),
        "Approx. campus distance": f"{listing['distance_km']:.2f} km",
        "Beds listed": str(room["available_beds"]),
        "Available from": room["available_from"],
        "Availability confirmation": freshness(room) + (" · STALE" if room["is_stale"] else ""),
        "Curfew": listing["curfew"],
        "Notice period": f"{listing['notice_days']} days",
        "Facilities": ", ".join(listing["amenities"]) or "Not listed",
        "Other cost details": listing["extra_cost_note"] or "Ask owner about unspecified extras",
    }
st.table(pd.DataFrame(table))
st.caption(
    "The deposit is part of the initial move-in estimate, not the monthly total. Usage-based or unspecified charges are excluded. Distances are straight-line estimates to each property's associated campus."
)
