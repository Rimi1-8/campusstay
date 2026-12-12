import os

import httpx
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")


def api(method, path, *, raw=False, **kwargs):
    headers = {}
    if st.session_state.get("token"):
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        response = httpx.request(method, f"{API_URL}{path}", headers=headers, timeout=20, **kwargs)
    except httpx.RequestError:
        st.error("We couldn't reach CampusStay. Please check that the backend is running and try again.")
        st.stop()
    if response.status_code >= 400:
        if response.status_code == 401:
            st.session_state.pop("token", None)
            st.session_state.pop("user", None)
        try:
            detail = response.json().get("detail", "Something went wrong. Please try again.")
            if isinstance(detail, list):
                detail = " · ".join(f"{' / '.join(str(part) for part in error['loc'] if part != 'body')}: {error['msg']}" for error in detail[:3])
        except ValueError:
            detail = "The service couldn't complete this request. Please try again."
        st.error(detail)
        st.stop()
    if raw:
        return response.content
    return response.json() if response.content else None


def require_login(role=None):
    user = st.session_state.get("user")
    if not user:
        st.info("Sign in to continue. Your shortlist stays with you while you browse.")
        if st.button("Go to sign in", type="primary"):
            st.switch_page("frontend/pages/account.py")
        st.stop()
    if role and user["role"] != role:
        st.warning("This page is available to a different account type.")
        st.stop()
    return user
