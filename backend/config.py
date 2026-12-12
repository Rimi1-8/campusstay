import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def settings():
    data_dir = Path(os.getenv("DATA_DIR", str(ROOT / "data"))).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    secret = os.getenv("JWT_SECRET")
    if not secret:
        secret_path = data_dir / ".jwt-secret"
        try:
            with secret_path.open("x", encoding="utf-8") as handle:
                handle.write(secrets.token_urlsafe(48))
        except FileExistsError:
            pass
        secret = secret_path.read_text(encoding="utf-8").strip()
    if len(secret) < 32:
        raise ValueError("JWT_SECRET must have at least 32 characters")
    return {
        "database_url": os.getenv("DATABASE_URL", f"sqlite:///{(data_dir / 'campusstay.db').as_posix()}"),
        "upload_dir": data_dir / "uploads",
        "secret": secret,
        "demo_mode": os.getenv("DEMO_MODE", "0") == "1",
    }
