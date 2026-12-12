import streamlit as st

from frontend.client import api
from frontend.ui import flash


def finish_login(result):
    st.session_state.token = result["access_token"]
    st.session_state.user = result["user"]
    st.session_state.flash = f"Welcome, {result['user']['name'].split()[0]}. You're signed in."
    # Rebuild navigation with the authenticated role before switching pages.
    st.rerun()


flash()
if st.session_state.get("user"):
    user = st.session_state.user
    st.title(f"Hello, {user['name'].split()[0]}.")
    st.write(f"**{user['email']}** · {user['role'].title()} account")
    if user["role"] == "owner":
        if st.button("Open owner studio →", type="primary"):
            st.switch_page("frontend/pages/owner.py")
    elif user["role"] == "admin":
        if st.button("Open review desk →", type="primary"):
            st.switch_page("frontend/pages/admin.py")
    else:
        if st.button("Find my next place →", type="primary"):
            st.switch_page("frontend/pages/explore.py")
    if st.button("Sign out"):
        st.session_state.clear()
        st.rerun()
    st.caption("Sign-in sessions expire after one hour. Signing out clears your session on this browser tab.")
    st.stop()

left, right = st.columns([1.25, 1], gap="large")
with left:
    st.markdown('<div class="eyebrow">A PLACE TO START</div>', unsafe_allow_html=True)
    st.title("Your next chapter\nstarts here.")
    st.write("Save the places you love, compare the details that matter, or open your doors to students looking for a home.")
    if st.session_state.demo_mode:
        with st.container(border=True):
            st.subheader("Take a look around")
            st.caption("Try the complete demo with a sample account. All sample properties are fictional.")
            for label, email in [
                ("Explore as a student", "student@example.com"),
                ("Try the owner studio", "owner@example.com"),
                ("Try the admin review desk", "admin@example.com"),
            ]:
                if st.button(label, key=f"demo_{email}", width="stretch"):
                    finish_login(api("POST", "/api/auth/login", json={"email": email, "password": "CampusDemo!2026"}))
with right:
    sign_in, register = st.tabs(["Sign in", "Create account"])
    with sign_in:
        with st.form("login", clear_on_submit=True):
            email = st.text_input("Email", placeholder="you@example.com")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in →", type="primary", width="stretch"):
                finish_login(api("POST", "/api/auth/login", json={"email": email, "password": password}))
    with register:
        with st.form("register", clear_on_submit=True):
            name = st.text_input("Your name")
            new_email = st.text_input("Email address")
            new_password = st.text_input("Choose a password", type="password", help="Use at least 10 characters.")
            repeated = st.text_input("Confirm password", type="password")
            role = st.selectbox("I'm here to", ["Find accommodation", "List my property"])
            if st.form_submit_button("Create account →", type="primary", width="stretch"):
                if new_password != repeated:
                    st.error("The passwords don't match.")
                else:
                    finish_login(
                        api(
                            "POST",
                            "/api/auth/register",
                            json={"name": name, "email": new_email, "password": new_password, "role": "owner" if role == "List my property" else "student"},
                        )
                    )
