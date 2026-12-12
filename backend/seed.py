"""Explicit, idempotent demo seeding; never runs on ordinary API startup."""

from datetime import date, timedelta

from sqlmodel import Session, SQLModel, select

from backend.models import Activity, Campus, Property, Room, User, utcnow
from backend.security import password_hasher

DEMO_PASSWORD = "CampusDemo!2026"


def seed_demo(engine):
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        if session.exec(select(User).where(User.email == "owner@example.com")).first():
            return False
        users = [
            User(name="Aarav Sharma", email="student@example.com", role="student", password_hash=password_hasher.hash(DEMO_PASSWORD)),
            User(name="Meera Joshi", email="owner@example.com", role="owner", password_hash=password_hasher.hash(DEMO_PASSWORD)),
            User(name="CampusStay Admin", email="admin@example.com", role="admin", password_hash=password_hasher.hash(DEMO_PASSWORD)),
        ]
        session.add_all(users)
        session.flush()
        campuses = [
            Campus(name="Riverton College (demo)", city="Pune", latitude=18.5290, longitude=73.8560),
            Campus(name="Westbridge Institute (demo)", city="Pune", latitude=18.5190, longitude=73.8410),
            Campus(name="Lakeside University (demo)", city="Bengaluru", latitude=12.9350, longitude=77.6100),
        ]
        session.add_all(campuses)
        session.flush()
        # Entirely fictional places. Contact actions are disabled for demo properties.
        places = [
            ("The Courtyard", "Shivajinagar", "Everyone", "PG", 0.0030, 0.0020, 7200, 800, 2, 4, 1, ["Wi-Fi", "Laundry", "Study area", "Water purifier"]),
            ("Juniper House", "Model Colony", "Women", "PG", 0.0090, -0.0060, 8500, 1500, 2, 3, 2, ["Wi-Fi", "Meals", "CCTV", "Housekeeping"]),
            ("The Study Loft", "Shivajinagar", "Everyone", "Hostel", -0.0040, 0.0060, 5200, 500, 3, 6, 0, ["Wi-Fi", "Study area", "Power backup", "Laundry"]),
            ("Maple Residency", "University Road", "Men", "PG", 0.0190, -0.0110, 6000, 1000, 2, 2, 12, ["Wi-Fi", "Meals", "Parking", "Water purifier"]),
            ("Olive & Oak", "Model Colony", "Everyone", "PG", 0.0110, -0.0080, 11000, 1200, 1, 2, 1, ["Wi-Fi", "AC", "Study area", "Housekeeping", "Laundry"]),
            ("Sunlit Commons", "Shivajinagar", "Women", "Hostel", -0.0060, -0.0030, 6500, 1200, 3, 4, 4, ["Wi-Fi", "Meals", "CCTV", "Power backup"]),
            ("Fern House", "University Road", "Everyone", "PG", 0.0150, 0.0050, 7500, 500, 2, 0, 1, ["Wi-Fi", "Parking", "Laundry"]),
            ("Quiet Corner", "Riverside", "Men", "PG", -0.0020, 0.0100, 6800, 700, 2, 3, 3, ["Wi-Fi", "Study area", "Housekeeping"]),
            ("Westbridge Studios", "Deccan", "Everyone", "PG", 0.0010, -0.0030, 9000, 900, 1, 2, 2, ["Wi-Fi", "AC", "Laundry"]),
            ("Lakeside Living", "Koramangala", "Everyone", "Hostel", 0.0020, 0.0040, 7500, 1000, 2, 5, 1, ["Wi-Fi", "Meals", "Study area"]),
        ]
        for index, (name, locality, audience, kind, lat, lon, rent, charges, sharing, vacant, age, amenities) in enumerate(places):
            campus = campuses[0 if index < 8 else index - 7]
            listing = Property(
                owner_id=users[1].id,
                campus_id=campus.id,
                name=name,
                locality=locality,
                description=f"A thoughtfully arranged {kind.lower()} with space to study, unwind and feel at home. Shared common areas and a convenient location make the daily campus routine a little easier. This is a fictional demonstration listing, not a real accommodation offer.",
                address=f"{12 + index}, Example Lane, {locality}, {campus.city} (fictional address)",
                latitude=campus.latitude + lat,
                longitude=campus.longitude + lon,
                property_type=kind,
                accommodation_for=audience,
                amenities=amenities,
                rules="Quiet hours after 10 PM. Guests by prior arrangement. No smoking in shared spaces.",
                curfew="10:30 PM" if audience == "Women" else "No curfew",
                notice_days=30,
                contact_name="Meera · Demo owner",
                contact_phone="0000000000",
                is_demo=True,
                extra_cost_note="Metered electricity is extra; monthly usage is not included in the estimate."
                if index in {1, 4}
                else "Listed monthly charges cover the mandatory recurring fees. Confirm final terms during your visit.",
                status="pending" if index == 7 else "approved",
            )
            session.add(listing)
            session.flush()
            session.add(
                Room(
                    property_id=listing.id,
                    label=f"{['', 'Single', 'Twin', 'Triple'][sharing]} sharing",
                    sharing=sharing,
                    rent=rent,
                    monthly_charges=charges,
                    deposit=rent,
                    one_time_fee=500,
                    total_beds=12,
                    available_beds=vacant,
                    available_from=date.today(),
                    confirmed_at=utcnow() - timedelta(days=age),
                )
            )
            if index in {0, 1, 2}:
                session.add(
                    Room(
                        property_id=listing.id,
                        label="Single room · AC",
                        sharing=1,
                        rent=rent + 4000,
                        monthly_charges=charges + 500,
                        deposit=rent + 4000,
                        one_time_fee=500,
                        total_beds=3,
                        available_beds=1,
                        available_from=date.today() + timedelta(days=5),
                        confirmed_at=utcnow() - timedelta(days=age),
                    )
                )
            session.add(Activity(property_id=listing.id, actor_id=users[2].id, action="Demo listing created", note="Fictional data for local evaluation"))
        session.commit()
    return True
