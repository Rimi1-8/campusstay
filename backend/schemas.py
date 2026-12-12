import re
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from backend.models import AMENITIES


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


Password = Annotated[str, StringConstraints(strip_whitespace=False)]


class RegisterInput(StrictInput):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(max_length=254)
    password: Password = Field(min_length=10, max_length=128)
    role: Literal["student", "owner"] = "student"

    @field_validator("email")
    @classmethod
    def email_valid(cls, value: str) -> str:
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value.casefold()


class LoginInput(StrictInput):
    email: str = Field(min_length=3, max_length=254)
    password: Password = Field(min_length=1, max_length=128)


class CampusInput(StrictInput):
    name: str = Field(min_length=3, max_length=120)
    city: str = Field(min_length=2, max_length=80)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class RoomInput(StrictInput):
    id: int | None = Field(default=None, gt=0)
    label: str = Field(min_length=2, max_length=80)
    sharing: int = Field(ge=1, le=8)
    rent: int = Field(ge=1, le=1_000_000)
    monthly_charges: int = Field(default=0, ge=0, le=1_000_000)
    deposit: int = Field(default=0, ge=0, le=5_000_000)
    one_time_fee: int = Field(default=0, ge=0, le=1_000_000)
    total_beds: int = Field(ge=1, le=2000)
    available_beds: int = Field(ge=0, le=2000)
    available_from: date

    @model_validator(mode="after")
    def check_capacity(self):
        if self.available_beds > self.total_beds:
            raise ValueError("Available beds cannot exceed total beds")
        return self


class ListingInput(StrictInput):
    campus_id: int = Field(gt=0)
    name: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=20, max_length=3000)
    address: str = Field(min_length=8, max_length=300)
    locality: str = Field(min_length=2, max_length=80)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    property_type: Literal["PG", "Hostel"] = "PG"
    accommodation_for: Literal["Everyone", "Women", "Men"] = "Everyone"
    amenities: list[str] = Field(default_factory=list, max_length=len(AMENITIES))
    rules: str = Field(default="", max_length=2000)
    curfew: str = Field(default="No curfew", min_length=2, max_length=80)
    notice_days: int = Field(default=30, ge=0, le=365)
    contact_name: str = Field(min_length=2, max_length=80)
    contact_phone: str = Field(min_length=10, max_length=18)
    contact_consent: Literal[True]
    extra_cost_note: str = Field(default="", max_length=500)
    rooms: list[RoomInput] = Field(min_length=1, max_length=12)

    @field_validator("amenities")
    @classmethod
    def known_amenities(cls, values: list[str]) -> list[str]:
        if any(value not in AMENITIES for value in values):
            raise ValueError("Unknown amenity")
        return list(dict.fromkeys(values))

    @field_validator("contact_phone")
    @classmethod
    def phone_valid(cls, value: str) -> str:
        number = re.sub(r"[\s()-]", "", value)
        if not re.fullmatch(r"\+?\d{10,15}", number):
            raise ValueError("Use 10 to 15 digits, optionally starting with +")
        return number

    @model_validator(mode="after")
    def unique_rooms(self):
        ids = [room.id for room in self.rooms if room.id is not None]
        if len(ids) != len(set(ids)):
            raise ValueError("A room option can only appear once")
        return self


class VacancyInput(StrictInput):
    room_id: int = Field(gt=0)
    available_beds: int = Field(ge=0, le=2000)
    available_from: date


class ConfirmInput(StrictInput):
    rooms: list[VacancyInput] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def unique_rooms(self):
        ids = [room.room_id for room in self.rooms]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate room option")
        return self


class ModerationInput(StrictInput):
    status: Literal["approved", "hidden"]
    note: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def hidden_reason(self):
        if self.status == "hidden" and len(self.note) < 5:
            raise ValueError("Give the owner a reason for hiding the listing")
        return self


class ReportInput(StrictInput):
    reason: str = Field(min_length=10, max_length=1000)
