from datetime import date

import streamlit as st

from frontend.client import api, require_login
from frontend.editor import listing_editor
from frontend.ui import flash, freshness, go_detail, room_table

require_login("owner")
flash()
st.title("A good place starts with you.")
st.caption("Your properties, room options and vacancies, all in one place.")
items = api("GET", "/api/owner/listings")
a, b, c = st.columns(3)
a.metric("Published places", sum(item["status"] == "approved" for item in items))
b.metric("Awaiting review", sum(item["status"] == "pending" for item in items))
c.metric("Beds currently listed", sum(room["available_beds"] for item in items for room in item["rooms"]))

editing_id = st.session_state.get("editing_id")
if editing_id:
    existing = next((item for item in items if item["id"] == editing_id), None)
    if existing:
        st.subheader(f"Edit · {existing['name']}")
        if st.button("Close editor"):
            st.session_state.pop("editing_id", None)
            st.rerun()
        listing_editor(st.session_state.campuses, existing)
        st.subheader("Property photos")
        st.caption("Up to 6 JPEG, PNG or WebP images. Maximum 5 MB each. Photos are reviewed before publication.")
        upload = st.file_uploader("Add a real property photo", type=["jpg", "jpeg", "png", "webp"], key=f"upload_{editing_id}_{len(existing['photos'])}")
        if st.button("Upload photo", disabled=upload is None):
            api("POST", f"/api/owner/listings/{editing_id}/photos", files={"file": (upload.name, upload.getvalue(), upload.type)})
            st.session_state.flash = "Photo added. The listing is awaiting review."
            st.rerun()
        if existing["photos"]:
            for column, photo_id in zip(st.columns(len(existing["photos"])), existing["photos"]):
                with column:
                    st.image(api("GET", f"/api/photos/{photo_id}", raw=True), width="stretch")
                    if st.button("Remove photo", key=f"remove_photo_{photo_id}"):
                        api("DELETE", f"/api/owner/listings/{editing_id}/photos/{photo_id}")
                        st.rerun()
        st.divider()

my_places, add_place = st.tabs(["My properties", "Add a property"])
with add_place:
    listing_editor(st.session_state.campuses)
with my_places:
    if not items:
        st.info("Your first listing belongs here. Open Add a property to get started.")
    for item in items:
        with st.container(border=True):
            a, b = st.columns([3, 1])
            a.subheader(item["name"])
            b.write(f"**{item['status'].title()}**")
            st.caption(f"{item['locality']} · {item['campus']['name']}")
            if item.get("moderation_note"):
                st.info(f"Review note: {item['moderation_note']}")
            room_table(item["rooms"])
            a, b = st.columns(2)
            with a:
                if st.button("Edit listing & photos", key=f"edit_{item['id']}", width="stretch"):
                    st.session_state.editing_id = item["id"]
                    st.rerun()
            with b:
                if st.button("Preview listing →", key=f"preview_{item['id']}", width="stretch"):
                    go_detail(item["id"])
            with st.expander("Confirm vacancies"):
                st.caption("Confirm the bed counts you currently have available. This updates the confirmation timestamp without changing publication status.")
                with st.form(f"vacancies_{item['id']}"):
                    confirmations = []
                    for room in item["rooms"]:
                        st.write(f"**{room['label']}** · {freshness(room)}")
                        left, right = st.columns(2)
                        beds = left.number_input(
                            "Available beds", min_value=0, max_value=room["total_beds"], value=room["available_beds"], key=f"vacancy_{room['id']}"
                        )
                        start = right.date_input("Available from", value=date.fromisoformat(room["available_from"]), key=f"vacancy_date_{room['id']}")
                        confirmations.append({"room_id": room["id"], "available_beds": beds, "available_from": start.isoformat()})
                    if st.form_submit_button("Confirm current vacancies", type="primary"):
                        api("POST", f"/api/owner/listings/{item['id']}/availability", json={"rooms": confirmations})
                        st.session_state.flash = "Vacancies confirmed. Students can see when you last checked."
                        st.rerun()
            with st.expander("Activity & archive"):
                events = api("GET", f"/api/listings/{item['id']}/activity")
                st.dataframe(
                    [{"Action": event["action"], "Details": event["note"], "When (UTC)": event["created_at"][:19].replace("T", " ")} for event in events[:15]],
                    hide_index=True,
                    width="stretch",
                )
                confirmed = st.checkbox("I want to archive this listing and remove it from search.", key=f"archive_check_{item['id']}")
                if st.button("Archive listing", key=f"archive_{item['id']}", disabled=not confirmed):
                    api("DELETE", f"/api/owner/listings/{item['id']}")
                    st.session_state.pop("editing_id", None)
                    st.session_state.flash = "Listing archived."
                    st.rerun()
