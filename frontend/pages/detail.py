from html import escape
from urllib.parse import quote

import streamlit as st

from frontend.client import api
from frontend.ui import flash, freshness, illustration, load_favourites, money, room_table, save_button, toggle_compare

flash()
raw_id = st.query_params.get("listing", st.session_state.get("listing_id"))
try:
    property_id = int(raw_id)
except (TypeError, ValueError):
    st.info("Choose a place from Explore to see its details.")
    if st.button("Explore places"):
        st.switch_page("frontend/pages/explore.py")
    st.stop()
st.session_state.listing_id = property_id
st.query_params["listing"] = str(property_id)
listing = api("GET", f"/api/listings/{property_id}")
load_favourites()
if st.button("← Back to explore"):
    st.switch_page("frontend/pages/explore.py")
st.markdown(
    f'<div class="eyebrow">{escape(listing["property_type"])} &nbsp; / &nbsp; {escape(listing["locality"])} &nbsp; / &nbsp; {escape(listing["campus"]["city"])}</div>',
    unsafe_allow_html=True,
)
st.title(listing["name"])
st.caption(f"{listing['accommodation_for']} · {listing['distance_km']:.2f} km straight-line distance to {listing['campus']['name']}")
if listing["status"] != "approved":
    st.warning(f"Private preview · Status: {listing['status']}. This listing is not visible in public search.")
photo, summary = st.columns([1.8, 1], gap="large")
with photo:
    illustration(listing, detail=True)
    if len(listing["photos"]) > 1:
        with st.expander("More property photos"):
            for photo_id in listing["photos"][1:]:
                st.image(api("GET", f"/api/photos/{photo_id}", raw=True), width="stretch")
with summary:
    room = listing["best_room"]
    st.caption("MONTHLY ESTIMATE · PER PERSON")
    st.metric("From", money(room["monthly_total"]))
    st.caption(f"{money(room['rent'])} rent + {money(room['monthly_charges'])} mandatory monthly charges")
    st.write(f"**Refundable deposit:** {money(room['deposit'])}")
    st.write(f"**One-time fee:** {money(room['one_time_fee'])}")
    st.write(f"**Initial move-in estimate:** {money(room['move_in_total'])}")
    st.caption("Move-in estimate = first month's listed costs + refundable deposit + one-time fee.")
    save_button(listing, "detail")
    if st.button("Remove from comparison" if property_id in st.session_state.compare else "Add to comparison", width="stretch"):
        toggle_compare(property_id)

st.subheader("A little about the place")
st.write(listing["description"])
st.markdown("".join(f'<span class="pill">{escape(value)}</span>' for value in listing["amenities"]), unsafe_allow_html=True)
st.subheader("Rooms, costs & availability")
room_table(listing["rooms"])
st.info(listing["extra_cost_note"] or "Ask the owner whether any usage-based or other charges apply. Unspecified charges are not included in these estimates.")
for option in listing["rooms"]:
    if option["is_stale"]:
        st.warning(f"{option['label']}: {freshness(option)}. Reconfirm the vacancy with the owner.")

rules, contact = st.columns(2, gap="large")
with rules:
    st.subheader("The house rules")
    st.write(f"**Curfew:** {listing['curfew']}")
    st.write(f"**Notice period:** {listing['notice_days']} days")
    st.write(listing["rules"] or "Ask the owner for the house rules.")
    st.subheader("Around your campus")
    st.write(listing["address"])
    st.caption("Distances use coordinates and do not represent walking routes or journey times.")
    if not listing["is_demo"]:
        coordinates = f"{listing['latitude']},{listing['longitude']}"
        st.link_button("Open location in Google Maps ↗", f"https://www.google.com/maps/search/?api=1&query={quote(coordinates)}")
with contact:
    with st.container(border=True):
        st.subheader("Meet your next place")
        st.write(f"**Contact:** {listing['contact_name']}")
        if listing["is_demo"]:
            st.info("This is a fictional demo listing. Contact actions are disabled.")
        else:
            phone = listing["contact_phone"]
            st.write(f"**Phone:** {phone}")
            digits = phone.lstrip("+")
            if len(digits) == 10:
                digits = "91" + digits
            text = quote(f"Hi! I found {listing['name']} on CampusStay. Could I confirm the current vacancy and arrange a visit?")
            st.link_button("Contact owner on WhatsApp ↗", f"https://wa.me/{digits}?text={text}", type="primary", width="stretch")
        st.caption(
            "Visit the property and confirm costs, availability and terms directly with the owner before paying. Listing approval records a content review, not a safety guarantee."
        )

with st.expander("Something doesn't look right? Report this listing"):
    if not st.session_state.get("user"):
        st.caption("Sign in to send a report to the review team.")
    elif listing["status"] == "approved":
        with st.form("report_listing", clear_on_submit=True):
            reason = st.text_area("What should we check?", max_chars=1000, placeholder="For example: the listed rent differs from what the owner quoted.")
            if st.form_submit_button("Send report"):
                api("POST", f"/api/listings/{property_id}/reports", json={"reason": reason})
                st.success("Thank you. Your report has been sent for review.")
