import streamlit as st

from frontend.client import api, require_login
from frontend.ui import flash, go_detail, room_table

require_login("admin")
flash()
st.title("Keep the community informed.")
st.caption("Review listing content, follow up on reports and maintain the campus directory.")
all_items = api("GET", "/api/admin/listings", params={"status": "all"})
reports = api("GET", "/api/admin/reports")
a, b, c = st.columns(3)
a.metric("Awaiting review", sum(item["status"] == "pending" for item in all_items))
b.metric("Published listings", sum(item["status"] == "approved" for item in all_items))
c.metric("Open reports", len(reports))
review, report_tab, campus_tab = st.tabs(["Listing review", "Student reports", "Campuses"])
with review:
    status = st.selectbox("Show listings", ["pending", "approved", "hidden", "all"], format_func=str.title)
    items = [item for item in all_items if status == "all" or item["status"] == status]
    st.caption("Approval means the listing content has been reviewed. It does not certify property safety, ownership or current vacancy.")
    if not items:
        st.info("Nothing waiting here. You're all caught up.")
    for item in items:
        with st.expander(f"{item['name']} · {item['status'].title()} · {item['campus']['name']}"):
            st.write(item["description"])
            st.write(f"**Address:** {item['address']}")
            st.write(f"**Contact:** {item['contact_name']} · {item['contact_phone']}")
            st.write(f"**Facilities:** {', '.join(item['amenities'])}")
            st.write(f"**Rules:** {item['rules']}")
            st.write(f"**Extra cost details:** {item['extra_cost_note']}")
            room_table(item["rooms"])
            if st.button("Preview full listing & photos →", key=f"admin_preview_{item['id']}"):
                go_detail(item["id"])
            with st.form(f"moderate_{item['id']}"):
                note = st.text_input("Review note (required when hiding)", value=item.get("moderation_note", ""), max_chars=500)
                a, b = st.columns(2)
                approve = a.form_submit_button("Approve & publish", type="primary", width="stretch")
                hide = b.form_submit_button("Hide listing", width="stretch")
                if approve or hide:
                    api("PATCH", f"/api/admin/listings/{item['id']}", json={"status": "approved" if approve else "hidden", "note": note})
                    st.session_state.flash = "Listing published." if approve else "Listing hidden; the owner can see your review note."
                    st.rerun()
with report_tab:
    if not reports:
        st.info("No open reports.")
    for report in reports:
        with st.container(border=True):
            st.subheader(report["property_name"])
            st.caption(f"Report #{report['id']} · {report['created_at'][:10]}")
            st.write(report["reason"])
            if st.button("Mark report resolved", key=f"resolve_{report['id']}"):
                api("PATCH", f"/api/admin/reports/{report['id']}/resolve")
                st.rerun()
            with st.form(f"report_hide_{report['id']}"):
                reason = st.text_input("Reason to hide this property", max_chars=500)
                if st.form_submit_button("Hide property & resolve report"):
                    api("PATCH", f"/api/admin/listings/{report['property_id']}", json={"status": "hidden", "note": reason})
                    api("PATCH", f"/api/admin/reports/{report['id']}/resolve")
                    st.session_state.flash = "Property hidden and report resolved."
                    st.rerun()
with campus_tab:
    st.dataframe(st.session_state.campuses, hide_index=True, width="stretch")
    st.subheader("Add a campus")
    with st.form("new_campus", clear_on_submit=True):
        name = st.text_input("Campus name", max_chars=120)
        city = st.text_input("City", max_chars=80)
        a, b = st.columns(2)
        latitude = a.number_input("Campus latitude", min_value=-90.0, max_value=90.0, value=18.529, format="%.6f", step=0.0001)
        longitude = b.number_input("Campus longitude", min_value=-180.0, max_value=180.0, value=73.856, format="%.6f", step=0.0001)
        if st.form_submit_button("Add campus", type="primary"):
            api("POST", "/api/campuses", json={"name": name, "city": city, "latitude": latitude, "longitude": longitude})
            st.session_state.flash = "Campus added. Owners can now list nearby properties."
            st.rerun()
