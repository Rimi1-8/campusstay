import streamlit as st

from frontend.client import api
from frontend.style import apply_style

st.set_page_config(page_title="CampusStay · Find your place", page_icon="🏡", layout="wide", initial_sidebar_state="auto")
apply_style()
st.session_state.setdefault("compare", [])
if st.session_state.get("token"):
    st.session_state.user = api("GET", "/api/auth/me")
health = api("GET", "/health")
st.session_state.demo_mode = health["demo_mode"]
st.session_state.campuses = api("GET", "/api/campuses")

st.markdown(
    '<div class="brand"><span class="brand-icon">⌂</span><span class="brand-name">campusstay<span style="color:#90a07c">.</span></span><span class="brand-note">FIND YOUR PEOPLE. FIND YOUR PLACE.</span></div>',
    unsafe_allow_html=True,
)
pages = [
    st.Page("frontend/pages/explore.py", title="Explore", icon=":material/explore:", default=True),
    st.Page("frontend/pages/saved.py", title="Saved places", icon=":material/favorite:"),
    st.Page("frontend/pages/compare.py", title=f"Compare ({len(st.session_state.compare)})", icon=":material/compare_arrows:"),
]
user = st.session_state.get("user")
if user and user["role"] == "owner":
    pages.append(st.Page("frontend/pages/owner.py", title="Owner studio", icon=":material/home_work:"))
if user and user["role"] == "admin":
    pages.append(st.Page("frontend/pages/admin.py", title="Review desk", icon=":material/fact_check:"))
pages += [
    st.Page("frontend/pages/account.py", title="Account" if user else "Sign in", icon=":material/person:"),
    st.Page("frontend/pages/detail.py", title="Place details", url_path="place", visibility="hidden"),
]
navigation = st.navigation(pages, position="top")
if health["demo_mode"]:
    st.caption("DEMO WORKSPACE · Campuses and properties are fictional. Demo contact actions are disabled.")
navigation.run()
st.markdown(
    '<div class="footer"><span>campusstay. &nbsp; A little closer to campus.</span><span>Made for your next chapter ↗</span></div>', unsafe_allow_html=True
)
