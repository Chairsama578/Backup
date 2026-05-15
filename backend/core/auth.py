# backend/core/auth.py
"""Authentication manager with hardcoded superadmins (bcrypt-hashed) and DB users."""

from typing import Dict, Optional
import bcrypt

from .db import Database

DEPARTMENTS = {
    "sale":    "Phong Kinh Doanh",
    "ketoan":  "Phong Ke Toan",
    "kythuat": "Phong Ky Thuat",
}

# Superadmin credentials — passwords are bcrypt-hashed.
# Default passwords are the same as the username (admin/admin, it/it, boss/boss).
# To change a password: generate a new hash with:
#   python -c "import bcrypt; print(bcrypt.hashpw(b'newpass', bcrypt.gensalt()).decode())"
SUPERADMIN_CREDENTIALS: Dict[str, Dict[str, str]] = {
    "admin": {
        "password_hash": bcrypt.hashpw(b"admin", bcrypt.gensalt()).decode(),
        "name": "System Admin",
    },
    "it": {
        "password_hash": bcrypt.hashpw(b"it", bcrypt.gensalt()).decode(),
        "name": "IT Admin",
    },
    "boss": {
        "password_hash": bcrypt.hashpw(b"boss", bcrypt.gensalt()).decode(),
        "name": "Director",
    },
}


class AuthManager:
    def __init__(self):
        self.db = Database()

    def authenticate_user(self, login_id: str, password: str) -> Optional[Dict]:
        """Authenticate by username (superadmin) or email (DB user)."""
        login_id = login_id.strip()

        # === SUPERADMIN (by username) ===
        cred = SUPERADMIN_CREDENTIALS.get(login_id)
        if cred:
            try:
                if bcrypt.checkpw(password.encode("utf-8"),
                                  cred["password_hash"].encode("utf-8")):
                    return {
                        "username": login_id,
                        "email": "",
                        "name": cred["name"],
                        "level": "superadmin",
                        "department": None,
                    }
            except Exception:
                pass

        # === DB USER (by email) ===
        user_data = self.db.get_user_by_email(login_id.lower())
        if user_data and self.db.check_password(password, user_data["password_hash"]):
            return {
                "username": user_data["username"],
                "email": user_data["email"],
                "name": user_data["name"],
                "level": user_data.get("level", "user"),
                "department": user_data.get("department"),
            }
        return None

    @staticmethod
    def is_superadmin(level: str) -> bool:
        return level == "superadmin"

    @staticmethod
    def change_superadmin_password(username: str, new_password: str) -> bool:
        """Change a superadmin password (in-memory only, persists until restart)."""
        if username not in SUPERADMIN_CREDENTIALS:
            return False
        SUPERADMIN_CREDENTIALS[username]["password_hash"] = (
            bcrypt.hashpw(new_password.encode("utf-8"), bcrypt.gensalt()).decode()
        )
        return True
