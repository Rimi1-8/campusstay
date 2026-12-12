from datetime import date

import streamlit as st

from backend.models import AMENITIES
from frontend.client import api


def listing_editor(campuses, existing=None):
    existing = existing or {}
    campus_map = {campus["id"]: campus for campus in campuses}
    if not campus_map:
        st.info("Ask an administrator to add your campus before listing a property.")
        return
    revision = existing.get("updated_at", "new")
    prefix = f"editor_{st.session_state.user['id']}_{existing.get('id', 'new')}_{revision}"
    defaults = existing.get("rooms", [])
    campus_id = st.selectbox(
        "Campus near your property",
        list(campus_map),
        index=list(campus_map).index(existing.get("campus_id", campuses[0]["id"])),
        format_func=lambda value: campus_map[value]["name"],
        key=f"{prefix}_campus",
    )
    count = st.number_input(
        "Number of room options",
        min_value=1,
        max_value=12,
        value=max(1, len(defaults)),
        step=1,
        key=f"{prefix}_count",
        help="An option is a room type, such as twin sharing or single AC. Enter bed counts across all rooms of that type.",
    )
    campus = campus_map[campus_id]
    with st.form(f"{prefix}_form"):
        name = st.text_input("Property name", value=existing.get("name", ""), max_chars=100)
        description = st.text_area(
            "About your property",
            value=existing.get("description", ""),
            max_chars=3000,
            height=110,
            placeholder="Describe the rooms, common spaces and what students should know. At least 20 characters.",
        )
        a, b, c = st.columns(3)
        with a:
            kind = st.selectbox("Property type", ["PG", "Hostel"], index=["PG", "Hostel"].index(existing.get("property_type", "PG")))
        with b:
            audience = st.selectbox(
                "Accommodation for", ["Everyone", "Women", "Men"], index=["Everyone", "Women", "Men"].index(existing.get("accommodation_for", "Everyone"))
            )
        with c:
            locality = st.text_input("Neighbourhood", value=existing.get("locality", ""), max_chars=80)
        address = st.text_input("Full property address", value=existing.get("address", ""), max_chars=300)
        a, b = st.columns(2)
        with a:
            latitude = st.number_input(
                "Property latitude",
                min_value=-90.0,
                max_value=90.0,
                value=float(existing.get("latitude", campus["latitude"])),
                format="%.6f",
                step=0.0001,
                key=f"{prefix}_lat_{campus_id}",
            )
        with b:
            longitude = st.number_input(
                "Property longitude",
                min_value=-180.0,
                max_value=180.0,
                value=float(existing.get("longitude", campus["longitude"])),
                format="%.6f",
                step=0.0001,
                key=f"{prefix}_lon_{campus_id}",
            )
        st.caption("Enter the property's actual map coordinates. These determine campus distance.")
        amenities = st.multiselect("Facilities offered", AMENITIES, default=existing.get("amenities", []))
        st.subheader("Rooms & costs")
        st.caption(
            "All prices are in INR, per person. Monthly charges include mandatory recurring costs such as meals or maintenance. Keep refundable deposits separate."
        )
        room_payloads = []
        for index in range(int(count)):
            room = defaults[index] if index < len(defaults) else {}
            key = f"{prefix}_room_{index}"
            with st.expander(f"Room option {index + 1}", expanded=True):
                a, b = st.columns([2, 1])
                with a:
                    label = st.text_input("Room option name", value=room.get("label", "Twin sharing"), key=f"{key}_label", max_chars=80)
                with b:
                    sharing = st.number_input("People sharing", min_value=1, max_value=8, value=room.get("sharing", 2), key=f"{key}_sharing")
                a, b, c, d = st.columns(4)
                with a:
                    rent = st.number_input("Monthly rent (₹)", min_value=1, max_value=1_000_000, value=room.get("rent", 6000), step=100, key=f"{key}_rent")
                with b:
                    charges = st.number_input(
                        "Mandatory monthly extras (₹)", min_value=0, max_value=1_000_000, value=room.get("monthly_charges", 0), step=100, key=f"{key}_extras"
                    )
                with c:
                    deposit = st.number_input(
                        "Refundable deposit (₹)", min_value=0, max_value=5_000_000, value=room.get("deposit", 6000), step=100, key=f"{key}_deposit"
                    )
                with d:
                    fee = st.number_input("One-time fee (₹)", min_value=0, max_value=1_000_000, value=room.get("one_time_fee", 0), step=100, key=f"{key}_fee")
                a, b, c = st.columns(3)
                with a:
                    total = st.number_input("Total beds of this type", min_value=1, max_value=2000, value=room.get("total_beds", 4), key=f"{key}_total")
                with b:
                    available = st.number_input(
                        "Beds currently available", min_value=0, max_value=2000, value=room.get("available_beds", 1), key=f"{key}_vacant"
                    )
                with c:
                    available_from = st.date_input(
                        "Available from", value=date.fromisoformat(room["available_from"]) if room.get("available_from") else date.today(), key=f"{key}_date"
                    )
                room_payloads.append(
                    {
                        "id": room.get("id"),
                        "label": label,
                        "sharing": sharing,
                        "rent": rent,
                        "monthly_charges": charges,
                        "deposit": deposit,
                        "one_time_fee": fee,
                        "total_beds": total,
                        "available_beds": available,
                        "available_from": available_from.isoformat(),
                    }
                )
        extra = st.text_area(
            "Other cost details",
            value=existing.get("extra_cost_note", ""),
            max_chars=500,
            placeholder="For example: electricity billed separately at actual usage. State whether meals are included or optional.",
        )
        st.subheader("Rules & contact")
        a, b = st.columns(2)
        with a:
            curfew = st.text_input("Curfew / entry timing", value=existing.get("curfew", "No curfew"), max_chars=80)
            contact_name = st.text_input("Public contact name", value=existing.get("contact_name", st.session_state.user["name"]), max_chars=80)
        with b:
            notice = st.number_input("Notice period (days)", min_value=0, max_value=365, value=existing.get("notice_days", 30))
            phone = st.text_input(
                "Public contact phone", value=existing.get("contact_phone", ""), placeholder="+91 followed by your phone number", max_chars=18
            )
        rules = st.text_area(
            "House rules", value=existing.get("rules", ""), max_chars=2000, placeholder="Explain visitor policies, quiet hours and other restrictions."
        )
        consent = st.checkbox("I agree to publish this contact name and phone number on my listing.", value=bool(existing))
        st.caption("New listings and edits go to administrator review. Use Confirm vacancies to refresh the availability date of an existing room.")
        submitted = st.form_submit_button("Save & submit for review →", type="primary", width="stretch")
    if submitted:
        payload = {
            "campus_id": campus_id,
            "name": name,
            "description": description,
            "address": address,
            "locality": locality,
            "latitude": latitude,
            "longitude": longitude,
            "property_type": kind,
            "accommodation_for": audience,
            "amenities": amenities,
            "rules": rules,
            "curfew": curfew,
            "notice_days": notice,
            "contact_name": contact_name,
            "contact_phone": phone,
            "contact_consent": consent,
            "extra_cost_note": extra,
            "rooms": room_payloads,
        }
        path = f"/api/owner/listings/{existing['id']}" if existing else "/api/owner/listings"
        result = api("PUT" if existing else "POST", path, json=payload)
        st.session_state.editing_id = result["id"]
        st.session_state.flash = "Listing submitted for review. You can add property photos below."
        st.rerun()
