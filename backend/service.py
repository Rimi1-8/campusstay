from datetime import datetime
from math import asin, cos, radians, sin, sqrt

from sqlmodel import Session, select

from backend.models import Activity, Campus, Photo, Property, Room, utcnow

FRESH_DAYS = 7


def distance_km(lat1, lon1, lat2, lon2):
    delta_lat, delta_lon = radians(lat2 - lat1), radians(lon2 - lon1)
    value = sin(delta_lat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(delta_lon / 2) ** 2
    return round(6371.0088 * 2 * asin(sqrt(min(1, max(0, value)))), 2)


def room_dict(room: Room, now: datetime | None = None):
    now = now or utcnow()
    stale = room.confirmed_at is None or (now - room.confirmed_at).total_seconds() > FRESH_DAYS * 86400
    return {
        **room.model_dump(),
        "monthly_total": room.rent + room.monthly_charges,
        "move_in_total": room.rent + room.monthly_charges + room.deposit + room.one_time_fee,
        "is_stale": stale,
    }


def listing_dict(session: Session, listing: Property, rooms=None, private=False):
    campus = session.get(Campus, listing.campus_id)
    if rooms is None:
        rooms = session.exec(select(Room).where(Room.property_id == listing.id).order_by(Room.id)).all()
    converted = [room_dict(room) for room in rooms]
    best = min(converted, key=lambda room: (room["monthly_total"], room["id"])) if converted else None
    result = listing.model_dump(exclude={"moderation_note", "owner_id"})
    result.update(
        {
            "campus": campus.model_dump(),
            "distance_km": distance_km(listing.latitude, listing.longitude, campus.latitude, campus.longitude),
            "rooms": converted,
            "best_room": best,
            "photos": [photo.id for photo in session.exec(select(Photo).where(Photo.property_id == listing.id)).all()],
        }
    )
    if private:
        result.update(owner_id=listing.owner_id, moderation_note=listing.moderation_note)
    return result


def audit(session, listing_id, actor_id, action, note=""):
    session.add(Activity(property_id=listing_id, actor_id=actor_id, action=action, note=note))
