from datetime import datetime, timezone
from html import escape
from pathlib import Path

import streamlit as st

from frontend.client import api

ROOT = Path(__file__).resolve().parents[1]


def money(value):
    return f"₹{int(value):,}"


def flash():
    message = st.session_state.pop("flash", None)
    if message:
        st.success(message)


def freshness(room):
    if not room or not room.get("confirmed_at"):
        return "Availability not confirmed"
    timestamp = datetime.fromisoformat(room["confirmed_at"]).replace(tzinfo=timezone.utc)
    days = max(0, (datetime.now(timezone.utc) - timestamp).days)
    return "Owner confirmed today" if days == 0 else f"Owner confirmed {days} day{'s' if days != 1 else ''} ago"


def go_detail(property_id):
    st.session_state.listing_id = property_id
    st.switch_page("frontend/pages/detail.py")


def toggle_compare(property_id):
    chosen = list(st.session_state.get("compare", []))
    if property_id in chosen:
        chosen.remove(property_id)
    elif len(chosen) < 3:
        chosen.append(property_id)
    else:
        st.toast("Compare up to 3 places. Remove one to add another.")
        return
    st.session_state.compare = chosen
    st.rerun()


def save_button(listing, key):
    if not st.session_state.get("user"):
        if st.button("♡ Save", key=f"save_{key}", width="stretch"):
            st.session_state.flash = "Sign in to save places to your account."
            st.switch_page("frontend/pages/account.py")
        return
    is_saved = listing["id"] in st.session_state.get("favourite_ids", [])
    if st.button("♥ Saved" if is_saved else "♡ Save", key=f"save_{key}", width="stretch"):
        api("DELETE" if is_saved else "PUT", f"/api/favourites/{listing['id']}")
        st.rerun()


def illustration(listing, *, detail=False):
    if listing.get("photos"):
        data = api("GET", f"/api/photos/{listing['photos'][0]}", raw=True)
        st.image(data, width="stretch")
    else:
        path = ROOT / "assets" / f"room_{listing['id'] % 4}.svg"
        st.image(str(path), width="stretch")
        if detail:
            st.caption("Room illustration · upload real property photos from the owner studio.")


def listing_card(listing, prefix="search"):
    room = listing["best_room"]
    with st.container(border=True, key=f"card_{prefix}_{listing['id']}"):
        illustration(listing)
        st.markdown(
            f'<div class="listing-meta">{escape(listing["property_type"].upper())} &nbsp;·&nbsp; {escape(listing["accommodation_for"])} &nbsp;·&nbsp; {listing["distance_km"]:.1f} km to campus</div>',
            unsafe_allow_html=True,
        )
        st.subheader(listing["name"])
        st.caption(f"{listing['locality']} · {room['label']}")
        st.markdown(f'<div class="price">{money(room["monthly_total"])} <span>/ person / month</span></div>', unsafe_allow_html=True)
        st.caption(f"Includes {money(room['monthly_charges'])} mandatory monthly charges")
        st.markdown("".join(f'<span class="pill">{escape(value)}</span>' for value in listing["amenities"][:4]), unsafe_allow_html=True)
        state = "stale" if room["is_stale"] else ""
        st.markdown(
            f'<div style="margin:10px 0"><span class="fresh {state}">{room["available_beds"]} beds listed · {freshness(room)}</span></div>',
            unsafe_allow_html=True,
        )
        a, b, c = st.columns([1.25, 1, 1.1])
        with a:
            if st.button("View place", key=f"view_{prefix}_{listing['id']}", type="primary", width="stretch"):
                go_detail(listing["id"])
        with b:
            save_button(listing, f"{prefix}_{listing['id']}")
        with c:
            included = listing["id"] in st.session_state.get("compare", [])
            if st.button("✓ Added" if included else "+ Compare", key=f"cmp_{prefix}_{listing['id']}", width="stretch"):
                toggle_compare(listing["id"])


def grid(items, prefix="search"):
    for start in range(0, len(items), 2):
        columns = st.columns(2, gap="medium")
        for column, item in zip(columns, items[start : start + 2]):
            with column:
                listing_card(item, prefix)


def load_favourites():
    saved = api("GET", "/api/favourites") if st.session_state.get("user") else []
    st.session_state.favourite_ids = [item["id"] for item in saved]
    return saved


def room_table(rooms):
    st.dataframe(
        [
            {
                "Room option": room["label"],
                "Sharing": room["sharing"],
                "Rent": money(room["rent"]),
                "Monthly extras": money(room["monthly_charges"]),
                "Monthly total": money(room["monthly_total"]),
                "Deposit": money(room["deposit"]),
                "One-time fee": money(room["one_time_fee"]),
                "Move-in total": money(room["move_in_total"]),
                "Beds listed": room["available_beds"],
                "Available from": room["available_from"],
                "Confirmation": freshness(room),
            }
            for room in rooms
        ],
        hide_index=True,
        width="stretch",
    )
