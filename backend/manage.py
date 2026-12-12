import argparse
from getpass import getpass

from sqlmodel import Session, SQLModel, select

from backend.config import settings
from backend.database import make_engine
from backend.models import User
from backend.schemas import RegisterInput
from backend.security import password_hasher
from backend.seed import seed_demo


def main():
    parser = argparse.ArgumentParser(description="CampusStay database administration")
    parser.add_argument("command", choices=["create-admin", "seed-demo"])
    args = parser.parse_args()
    engine = make_engine(settings()["database_url"])
    SQLModel.metadata.create_all(engine)
    try:
        if args.command == "seed-demo":
            print("Demo data created." if seed_demo(engine) else "Demo data already exists; no changes made.")
            return
        name = input("Admin name: ").strip()
        email = input("Admin email: ").strip()
        password = getpass("Password (at least 10 characters): ")
        if password != getpass("Confirm password: "):
            raise SystemExit("Passwords do not match")
        payload = RegisterInput(name=name, email=email, password=password)
        with Session(engine) as session:
            if session.exec(select(User).where(User.email == payload.email)).first():
                raise SystemExit("This email is already registered; no account was changed")
            session.add(User(name=payload.name, email=payload.email, role="admin", password_hash=password_hasher.hash(password)))
            session.commit()
        print("Administrator created. Sign in through the application.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
