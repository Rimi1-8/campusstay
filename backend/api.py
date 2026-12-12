from contextlib import asynccontextmanager
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, select

from backend.database import make_engine
from backend.models import Activity, Campus, Favourite, Photo, Property, Report, Room, User, utcnow
from backend.schemas import CampusInput, ConfirmInput, ListingInput, LoginInput, ModerationInput, RegisterInput, ReportInput
from backend.security import DUMMY_HASH, decode_token, issue_token, password_hasher
from backend.service import FRESH_DAYS, audit, listing_dict

MAX_PHOTO_BYTES = 5 * 1024 * 1024


def create_app(database_url: str, upload_dir: Path, secret: str, demo_mode: bool = False):
    engine = make_engine(database_url)
    upload_dir = Path(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(app):
        SQLModel.metadata.create_all(engine)
        yield
        engine.dispose()

    app = FastAPI(
        title="CampusStay API",
        version="1.0.0",
        lifespan=lifespan,
        description="Campus accommodation discovery. All monetary values are whole INR per person. Vacancy is owner-reported.",
    )
    app.state.engine = engine
    bearer = HTTPBearer(auto_error=False)

    def db():
        with Session(engine) as session:
            yield session

    def optional_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), session: Session = Depends(db)):
        if credentials is None:
            return None
        try:
            user_id = decode_token(credentials.credentials, secret)
        except (InvalidTokenError, ValueError, TypeError):
            raise HTTPException(401, "Your session has expired. Please sign in again.", headers={"WWW-Authenticate": "Bearer"}) from None
        user = session.get(User, user_id)
        if user is None:
            raise HTTPException(401, "Account no longer exists")
        return user

    def current_user(user: User | None = Depends(optional_user)):
        if user is None:
            raise HTTPException(401, "Please sign in to continue", headers={"WWW-Authenticate": "Bearer"})
        return user

    def owner(user: User = Depends(current_user)):
        if user.role != "owner":
            raise HTTPException(403, "A property owner account is required")
        return user

    def admin(user: User = Depends(current_user)):
        if user.role != "admin":
            raise HTTPException(403, "Administrator access is required")
        return user

    def owned(session, property_id, user):
        listing = session.get(Property, property_id)
        if listing is None or listing.status == "archived":
            raise HTTPException(404, "Listing not found")
        if listing.owner_id != user.id:
            raise HTTPException(403, "You can only change your own listings")
        return listing

    def visible(session, property_id, user=None):
        listing = session.get(Property, property_id)
        if listing is None or listing.status == "archived":
            raise HTTPException(404, "Listing not found")
        privileged = user is not None and (user.id == listing.owner_id or user.role == "admin")
        if listing.status != "approved" and not privileged:
            raise HTTPException(404, "Listing not found")
        return listing, privileged

    def check_campus(session, campus_id):
        if session.get(Campus, campus_id) is None:
            raise HTTPException(422, "Choose an existing campus")

    def public_user(user):
        return user.model_dump(include={"id", "name", "email", "role"})

    @app.get("/health", tags=["System"])
    def health():
        return {"status": "ok", "demo_mode": demo_mode, "fresh_days": FRESH_DAYS}

    @app.post("/api/auth/register", status_code=201, tags=["Accounts"])
    def register(payload: RegisterInput, session: Session = Depends(db)):
        user = User(name=payload.name, email=payload.email, password_hash=password_hasher.hash(payload.password), role=payload.role)
        session.add(user)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise HTTPException(409, "An account with this email already exists") from None
        session.refresh(user)
        return {"access_token": issue_token(user.id, secret), "token_type": "bearer", "user": public_user(user)}

    @app.post("/api/auth/login", tags=["Accounts"])
    def login(payload: LoginInput, session: Session = Depends(db)):
        user = session.exec(select(User).where(User.email == payload.email.casefold())).first()
        valid = password_hasher.verify(payload.password, user.password_hash if user else DUMMY_HASH)
        if not user or not valid:
            raise HTTPException(401, "Email or password is incorrect")
        return {"access_token": issue_token(user.id, secret), "token_type": "bearer", "user": public_user(user)}

    @app.get("/api/auth/me", tags=["Accounts"])
    def me(user: User = Depends(current_user)):
        return public_user(user)

    @app.get("/api/campuses", tags=["Campuses"])
    def campuses(session: Session = Depends(db)):
        return session.exec(select(Campus).order_by(Campus.city, Campus.name)).all()

    @app.post("/api/campuses", status_code=201, tags=["Campuses"])
    def add_campus(payload: CampusInput, user: User = Depends(admin), session: Session = Depends(db)):
        existing = session.exec(select(Campus).where(Campus.name == payload.name, Campus.city == payload.city)).first()
        if existing:
            raise HTTPException(409, "This campus already exists")
        campus = Campus(**payload.model_dump())
        session.add(campus)
        session.commit()
        session.refresh(campus)
        return campus

    @app.get("/api/listings", tags=["Discovery"])
    def search(
        campus_id: int | None = Query(None, gt=0),
        q: str = Query("", max_length=100),
        max_monthly: int | None = Query(None, ge=0),
        max_distance_km: float | None = Query(None, ge=0, le=200),
        sharing: int | None = Query(None, ge=1, le=8),
        accommodation_for: Literal["Everyone", "Women", "Men"] | None = None,
        amenities: list[str] = Query(default=[]),
        available_only: bool = True,
        fresh_only: bool = False,
        available_by: date | None = None,
        sort: Literal["recommended", "price", "distance", "freshness"] = "recommended",
        page: int = Query(1, ge=1),
        page_size: int = Query(6, ge=1, le=50),
        session: Session = Depends(db),
    ):
        statement = select(Property, Room).join(Room, Property.id == Room.property_id).where(Property.status == "approved")
        if campus_id is not None:
            check_campus(session, campus_id)
            statement = statement.where(Property.campus_id == campus_id)
        if q.strip():
            # Escape LIKE wildcards so user text is interpreted literally.
            term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            statement = statement.where((Property.name.ilike(f"%{term}%", escape="\\")) | (Property.locality.ilike(f"%{term}%", escape="\\")))
        if max_monthly is not None:
            statement = statement.where(Room.rent + Room.monthly_charges <= max_monthly)
        if sharing is not None:
            statement = statement.where(Room.sharing == sharing)
        if accommodation_for is not None:
            allowed = ["Everyone"] if accommodation_for == "Everyone" else [accommodation_for, "Everyone"]
            statement = statement.where(Property.accommodation_for.in_(allowed))
        if available_only:
            statement = statement.where(Room.available_beds > 0)
        if fresh_only:
            statement = statement.where(Room.confirmed_at >= utcnow() - timedelta(days=FRESH_DAYS))
        if available_by:
            statement = statement.where(Room.available_from <= available_by)
        grouped = {}
        for listing, room in session.exec(statement).all():
            if not set(amenities).issubset(listing.amenities):
                continue
            grouped.setdefault(listing.id, (listing, []))[1].append(room)
        results = [listing_dict(session, listing, rooms) for listing, rooms in grouped.values()]
        if max_distance_km is not None:
            results = [item for item in results if item["distance_km"] <= max_distance_km]
        oldest = "0001-01-01"

        def confirmation(item):
            stamp = item["best_room"]["confirmed_at"]
            return stamp.isoformat() if stamp else oldest

        if sort == "freshness":
            results.sort(key=lambda item: (confirmation(item), -item["id"]), reverse=True)
        elif sort == "price":
            results.sort(key=lambda item: (item["best_room"]["monthly_total"], item["id"]))
        elif sort == "distance":
            results.sort(key=lambda item: (item["distance_km"], item["id"]))
        else:
            results.sort(key=lambda item: (item["best_room"]["is_stale"], item["distance_km"], item["best_room"]["monthly_total"], item["id"]))
        start = (page - 1) * page_size
        return {"items": results[start : start + page_size], "total": len(results), "page": page, "page_size": page_size}

    @app.get("/api/listings/{property_id}", tags=["Discovery"])
    def detail(property_id: int, user: User | None = Depends(optional_user), session: Session = Depends(db)):
        listing, private = visible(session, property_id, user)
        return listing_dict(session, listing, private=private)

    @app.get("/api/owner/listings", tags=["Owner"])
    def owner_listings(user: User = Depends(owner), session: Session = Depends(db)):
        listings = session.exec(select(Property).where(Property.owner_id == user.id, Property.status != "archived").order_by(Property.updated_at.desc())).all()
        return [listing_dict(session, listing, private=True) for listing in listings]

    @app.post("/api/owner/listings", status_code=201, tags=["Owner"])
    def create_listing(payload: ListingInput, user: User = Depends(owner), session: Session = Depends(db)):
        check_campus(session, payload.campus_id)
        if any(room.id is not None for room in payload.rooms):
            raise HTTPException(422, "New rooms cannot have existing IDs")
        listing = Property(**payload.model_dump(exclude={"rooms", "contact_consent"}), owner_id=user.id)
        session.add(listing)
        session.flush()
        for room in payload.rooms:
            session.add(Room(**room.model_dump(exclude={"id"}), property_id=listing.id, confirmed_at=utcnow()))
        audit(session, listing.id, user.id, "Listing submitted", "Awaiting administrator review")
        session.commit()
        session.refresh(listing)
        return listing_dict(session, listing, private=True)

    @app.put("/api/owner/listings/{property_id}", tags=["Owner"])
    def update_listing(property_id: int, payload: ListingInput, user: User = Depends(owner), session: Session = Depends(db)):
        listing = owned(session, property_id, user)
        check_campus(session, payload.campus_id)
        current_rooms = {room.id: room for room in session.exec(select(Room).where(Room.property_id == property_id)).all()}
        if any(room.id is not None and room.id not in current_rooms for room in payload.rooms):
            raise HTTPException(422, "Room option does not belong to this property")
        for key, value in payload.model_dump(exclude={"rooms", "contact_consent"}).items():
            setattr(listing, key, value)
        kept = set()
        for item in payload.rooms:
            if item.id is None:
                session.add(Room(**item.model_dump(exclude={"id"}), property_id=property_id, confirmed_at=utcnow()))
            else:
                room = current_rooms[item.id]
                for key, value in item.model_dump(exclude={"id"}).items():
                    setattr(room, key, value)
                # Editing a title, price or description never refreshes vacancy timestamps.
                session.add(room)
                kept.add(item.id)
        for room_id, room in current_rooms.items():
            if room_id not in kept:
                session.delete(room)
        listing.status, listing.moderation_note, listing.updated_at = "pending", "", utcnow()
        session.add(listing)
        audit(session, property_id, user.id, "Listing edited", "Returned to review; vacancy timestamps preserved")
        session.commit()
        return listing_dict(session, listing, private=True)

    @app.post("/api/owner/listings/{property_id}/availability", tags=["Owner"])
    def confirm(property_id: int, payload: ConfirmInput, user: User = Depends(owner), session: Session = Depends(db)):
        listing = owned(session, property_id, user)
        rooms = {room.id: room for room in session.exec(select(Room).where(Room.property_id == property_id)).all()}
        for item in payload.rooms:
            if item.room_id not in rooms:
                raise HTTPException(422, "Room option does not belong to this property")
            if item.available_beds > rooms[item.room_id].total_beds:
                raise HTTPException(422, "Available beds cannot exceed total beds")
        for item in payload.rooms:
            room = rooms[item.room_id]
            room.available_beds, room.available_from, room.confirmed_at = item.available_beds, item.available_from, utcnow()
            session.add(room)
        audit(session, property_id, user.id, "Vacancies confirmed", f"{len(payload.rooms)} room option(s)")
        session.commit()
        return listing_dict(session, listing, private=True)

    @app.delete("/api/owner/listings/{property_id}", status_code=204, tags=["Owner"])
    def archive(property_id: int, user: User = Depends(owner), session: Session = Depends(db)):
        listing = owned(session, property_id, user)
        listing.status, listing.updated_at = "archived", utcnow()
        session.add(listing)
        audit(session, property_id, user.id, "Listing archived")
        session.commit()

    @app.get("/api/listings/{property_id}/activity", tags=["Owner"])
    def activity(property_id: int, user: User = Depends(current_user), session: Session = Depends(db)):
        listing, privileged = visible(session, property_id, user)
        if not privileged:
            raise HTTPException(403, "Only the owner or an administrator can view activity")
        return session.exec(select(Activity).where(Activity.property_id == listing.id).order_by(Activity.created_at.desc(), Activity.id.desc())).all()

    @app.post("/api/owner/listings/{property_id}/photos", status_code=201, tags=["Photos"])
    def upload_photo(property_id: int, file: UploadFile = File(...), user: User = Depends(owner), session: Session = Depends(db)):
        listing = owned(session, property_id, user)
        count = len(session.exec(select(Photo).where(Photo.property_id == property_id)).all())
        if count >= 6:
            raise HTTPException(422, "A listing can have up to 6 photos")
        data = file.file.read(MAX_PHOTO_BYTES + 1)
        if len(data) > MAX_PHOTO_BYTES:
            raise HTTPException(413, "Each photo must be 5 MB or smaller")
        try:
            with Image.open(BytesIO(data)) as image:
                if image.format not in {"JPEG", "PNG", "WEBP"}:
                    raise ValueError("Unsupported format")
                if image.width * image.height > 20_000_000:
                    raise ValueError("Image is too large")
                clean = ImageOps.exif_transpose(image).convert("RGB")
                clean.thumbnail((1600, 1200))
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
            raise HTTPException(422, "Upload a valid JPEG, PNG or WebP image under 20 megapixels") from None
        photo_id = uuid4().hex
        filename = f"{photo_id}.jpg"
        path = upload_dir / filename
        clean.save(path, format="JPEG", quality=85)  # Re-encode and strip source metadata.
        session.add(Photo(id=photo_id, property_id=property_id, filename=filename))
        listing.status, listing.updated_at, listing.moderation_note = "pending", utcnow(), ""
        session.add(listing)
        audit(session, property_id, user.id, "Photo uploaded", "Returned to review")
        try:
            session.commit()
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {"id": photo_id}

    @app.get("/api/photos/{photo_id}", tags=["Photos"])
    def read_photo(photo_id: str, user: User | None = Depends(optional_user), session: Session = Depends(db)):
        photo = session.get(Photo, photo_id)
        if photo is None:
            raise HTTPException(404, "Photo not found")
        visible(session, photo.property_id, user)
        path = upload_dir / photo.filename
        if not path.is_file():
            raise HTTPException(404, "Photo not found")
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})

    @app.delete("/api/owner/listings/{property_id}/photos/{photo_id}", status_code=204, tags=["Photos"])
    def delete_photo(property_id: int, photo_id: str, user: User = Depends(owner), session: Session = Depends(db)):
        listing = owned(session, property_id, user)
        photo = session.get(Photo, photo_id)
        if photo is None or photo.property_id != property_id:
            raise HTTPException(404, "Photo not found")
        session.delete(photo)
        listing.status, listing.updated_at, listing.moderation_note = "pending", utcnow(), ""
        session.add(listing)
        audit(session, property_id, user.id, "Photo removed", "Returned to review")
        session.commit()
        (upload_dir / photo.filename).unlink(missing_ok=True)

    @app.get("/api/favourites", tags=["Students"])
    def favourites(user: User = Depends(current_user), session: Session = Depends(db)):
        listings = session.exec(
            select(Property).join(Favourite).where(Favourite.user_id == user.id, Property.status == "approved").order_by(Property.name)
        ).all()
        return [listing_dict(session, listing) for listing in listings]

    @app.put("/api/favourites/{property_id}", status_code=204, tags=["Students"])
    def save(property_id: int, user: User = Depends(current_user), session: Session = Depends(db)):
        listing, _ = visible(session, property_id)
        if session.get(Favourite, (user.id, listing.id)) is None:
            session.add(Favourite(user_id=user.id, property_id=listing.id))
            try:
                session.commit()
            except IntegrityError:
                session.rollback()  # An identical concurrent request already saved it.

    @app.delete("/api/favourites/{property_id}", status_code=204, tags=["Students"])
    def unsave(property_id: int, user: User = Depends(current_user), session: Session = Depends(db)):
        favourite = session.get(Favourite, (user.id, property_id))
        if favourite:
            session.delete(favourite)
            session.commit()

    @app.post("/api/listings/{property_id}/reports", status_code=201, tags=["Students"])
    def report(property_id: int, payload: ReportInput, user: User = Depends(current_user), session: Session = Depends(db)):
        visible(session, property_id)
        existing = session.exec(select(Report).where(Report.user_id == user.id, Report.property_id == property_id)).first()
        if existing:
            raise HTTPException(409, "You have already reported this listing")
        item = Report(user_id=user.id, property_id=property_id, reason=payload.reason)
        session.add(item)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise HTTPException(409, "You have already reported this listing") from None
        return {"message": "Report sent for administrator review"}

    @app.get("/api/admin/listings", tags=["Administration"])
    def review_queue(status: Literal["pending", "approved", "hidden", "all"] = "pending", user: User = Depends(admin), session: Session = Depends(db)):
        statement = select(Property).where(Property.status != "archived")
        if status != "all":
            statement = statement.where(Property.status == status)
        return [listing_dict(session, listing, private=True) for listing in session.exec(statement.order_by(Property.updated_at.desc())).all()]

    @app.patch("/api/admin/listings/{property_id}", tags=["Administration"])
    def moderate(property_id: int, payload: ModerationInput, user: User = Depends(admin), session: Session = Depends(db)):
        listing, _ = visible(session, property_id, user)
        listing.status, listing.moderation_note, listing.updated_at = payload.status, payload.note, utcnow()
        session.add(listing)
        audit(session, property_id, user.id, f"Listing {payload.status}", payload.note)
        session.commit()
        return listing_dict(session, listing, private=True)

    @app.get("/api/admin/reports", tags=["Administration"])
    def reports(user: User = Depends(admin), session: Session = Depends(db)):
        return [
            {**report.model_dump(), "property_name": listing.name}
            for report, listing in session.exec(
                select(Report, Property).join(Property, Report.property_id == Property.id).where(Report.resolved.is_(False)).order_by(Report.created_at)
            ).all()
        ]

    @app.patch("/api/admin/reports/{report_id}/resolve", tags=["Administration"])
    def resolve_report(report_id: int, user: User = Depends(admin), session: Session = Depends(db)):
        item = session.get(Report, report_id)
        if item is None:
            raise HTTPException(404, "Report not found")
        item.resolved = True
        session.add(item)
        audit(session, item.property_id, user.id, "Report resolved", f"Report #{item.id}")
        session.commit()
        return {"message": "Report resolved"}

    return app
