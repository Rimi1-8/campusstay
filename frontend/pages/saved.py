import streamlit as st

from frontend.client import require_login
from frontend.ui import flash, grid, load_favourites

require_login()
flash()
st.title("Places worth coming back to.")
st.caption("Your saved places, ready for a closer look. Listings under review or no longer published are omitted.")
items = load_favourites()
if not items:
    st.info("Your shortlist starts with a place you like. Tap Save on a listing to keep it here.")
    if st.button("Explore places", type="primary"):
        st.switch_page("frontend/pages/explore.py")
else:
    grid(items, "saved")
