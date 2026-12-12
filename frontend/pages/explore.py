import math
from datetime import date

import streamlit as st

from backend.models import AMENITIES
from frontend.client import api
from frontend.ui import flash, grid, load_favourites

flash()
campuses = sorted(st.session_state.campuses, key=lambda campus: campus["id"])
if not campuses:
    st.info("The first campus is on its way. An administrator can add it from the review desk.")
    st.stop()

campus_map = {item["id"]: item for item in campuses}
with st.sidebar:
    st.markdown('<div class="eyebrow">MAKE YOURSELF AT HOME</div>', unsafe_allow_html=True)
    st.subheader("Find your fit")
    with st.form("search_filters"):
        campus_id = st.selectbox("Your campus", list(campus_map), format_func=lambda value: campus_map[value]["name"])
        q = st.text_input("Name or neighbourhood", placeholder="Try Model Colony")
        budget = st.select_slider(
            "Monthly budget per person",
            options=[4000, 6000, 8000, 10000, 12000, 15000, 20000, 30000, 50000, 100000],
            value=15000,
            format_func=lambda value: f"₹{value:,}",
        )
        radius = st.slider("Within campus distance (km)", 0.5, 15.0, 5.0, 0.5)
        audience = st.selectbox("Accommodation for", ["Any", "Everyone", "Women", "Men"])
        sharing = st.selectbox(
            "Room sharing",
            [0, 1, 2, 3, 4],
            format_func=lambda value: "Any sharing" if value == 0 else ("Single room" if value == 1 else f"{value}-person sharing"),
        )
        amenities = st.multiselect("Must-have facilities", AMENITIES)
        move_in = st.date_input("Move in by", value=date.today(), min_value=date.today())
        vacancies = st.checkbox("Show places with vacancies", value=True)
        fresh = st.checkbox("Confirmed within 7 days", value=False)
        submitted = st.form_submit_button("Find my place →", type="primary", width="stretch")
    st.caption("Distance is approximate and measured in a straight line to campus. Vacancies are reported by owners.")

if submitted or "filters" not in st.session_state:
    st.session_state.filters = {
        "campus_id": campus_id,
        "q": q,
        "max_monthly": budget,
        "max_distance_km": radius,
        "available_only": vacancies,
        "fresh_only": fresh,
        "available_by": move_in.isoformat(),
        "amenities": amenities,
    }
    if audience != "Any":
        st.session_state.filters["accommodation_for"] = audience
    if sharing:
        st.session_state.filters["sharing"] = sharing
    st.session_state.search_page = 1

with st.container(key="hero"):
    left, right = st.columns([3, 1.5])
    with left:
        st.markdown(
            '<div class="eyebrow">YOUR CAMPUS. YOUR CORNER OF THE WORLD.</div><div class="hero-title">A little closer to<br>your next chapter.</div><div class="hero-sub">Discover PGs and hostels around your campus. Compare the costs, know the rules, and find a place that feels like you.</div>',
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            '<div class="hero-side">Room to study.<br>Space to belong.<span>CLEAR COSTS &nbsp;·&nbsp; DIRECT CONNECTIONS</span></div>', unsafe_allow_html=True
        )

load_favourites()
filters = dict(st.session_state.filters)
sorts = {"Best fit": "recommended", "Lowest monthly cost": "price", "Closest to campus": "distance", "Recently confirmed": "freshness"}
title, sort_col = st.columns([3, 1.4], vertical_alignment="bottom")
with title:
    st.subheader("Find your home base")
    st.caption(campus_map[filters["campus_id"]]["name"] + " · " + campus_map[filters["campus_id"]]["city"])
with sort_col:
    sort = st.selectbox("Sort places", list(sorts), label_visibility="collapsed")
if sort == "Best fit":
    st.caption("Best fit puts recently confirmed options first, then the places closest to campus.")
if st.session_state.get("last_sort") != sort:
    st.session_state.search_page = 1
    st.session_state.last_sort = sort
result = api("GET", "/api/listings", params={**filters, "sort": sorts[sort], "page": st.session_state.get("search_page", 1), "page_size": 6})
st.caption(
    f"{result['total']} place{'s match' if result['total'] != 1 else ' matches'} your search · Monthly estimates include mandatory listed charges; usage-based extras may apply."
)
if st.session_state.compare:
    if st.button(f"Compare your {len(st.session_state.compare)} selected place(s) →"):
        st.switch_page("frontend/pages/compare.py")
if not result["items"]:
    st.info("No places match just yet. Try a larger distance, a different sharing option, or fewer facilities, then apply your filters.")
else:
    grid(result["items"])
    pages = math.ceil(result["total"] / result["page_size"])
    if pages > 1:
        previous, label, following = st.columns([1, 2, 1])
        with previous:
            if st.button("← Previous", disabled=result["page"] <= 1):
                st.session_state.search_page -= 1
                st.rerun()
        with label:
            st.caption(f"Page {result['page']} of {pages}")
        with following:
            if st.button("Next →", disabled=result["page"] >= pages):
                st.session_state.search_page += 1
                st.rerun()
