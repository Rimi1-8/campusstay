from datetime import date, datetime, timezone

from sqlalchemy import JSON, CheckConstraint, Column, UniqueConstraint
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    # SQLModel normalizes timezone-aware values to UTC, including on SQLite.
    return datetime.now(timezone.utc)


AMENITIES = ["Wi-Fi", "Meals", "Laundry", "AC", "Study area", "Power backup", "Parking", "Housekeeping", "CCTV", "Water purifier"]


class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    email: str = Field(unique=True, index=True)
    password_hash: str
    role: str = "student"
    created_at: datetime = Field(default_factory=utcnow)


class Campus(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    city: str
    latitude: float
    longitude: float


class Property(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    owner_id: int = Field(foreign_key="user.id", index=True)
    campus_id: int = Field(foreign_key="campus.id", index=True)
    name: str
    description: str
    address: str
    locality: str
    latitude: float
    longitude: float
    property_type: str = "PG"
    accommodation_for: str = "Everyone"
    amenities: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    rules: str = ""
    curfew: str = "No curfew"
    notice_days: int = 30
    contact_name: str
    contact_phone: str
    extra_cost_note: str = ""
    status: str = Field(default="pending", index=True)
    moderation_note: str = ""
    is_demo: bool = False
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class Room(SQLModel, table=True):
    __table_args__ = (
        CheckConstraint("available_beds >= 0 AND available_beds <= total_beds"),
        CheckConstraint("rent >= 0 AND monthly_charges >= 0 AND deposit >= 0 AND one_time_fee >= 0"),
    )
    id: int | None = Field(default=None, primary_key=True)
    property_id: int = Field(foreign_key="property.id", index=True)
    label: str
    sharing: int = 2
    rent: int
    monthly_charges: int = 0
    deposit: int = 0
    one_time_fee: int = 0
    total_beds: int
    available_beds: int
    available_from: date
    confirmed_at: datetime | None = None


class Photo(SQLModel, table=True):
    id: str = Field(primary_key=True)
    property_id: int = Field(foreign_key="property.id", index=True)
    filename: str


class Favourite(SQLModel, table=True):
    user_id: int = Field(foreign_key="user.id", primary_key=True)
    property_id: int = Field(foreign_key="property.id", primary_key=True)


class Report(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("user_id", "property_id"),)
    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    property_id: int = Field(foreign_key="property.id", index=True)
    reason: str
    resolved: bool = False
    created_at: datetime = Field(default_factory=utcnow)


class Activity(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    property_id: int = Field(foreign_key="property.id", index=True)
    actor_id: int = Field(foreign_key="user.id")
    action: str
    note: str = ""
    created_at: datetime = Field(default_factory=utcnow)
