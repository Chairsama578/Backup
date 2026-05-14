# backend/core/auth.py
from typing import Dict, Optional

from .db import Database

DEPARTMENTS = {
    "sale":    "Phong Kinh Doanh",
    "ketoan":  "Phong Ke Toan",
    "kythuat": "Phong Ky Thuat",
}

# Hardcoded superadmin accounts — login with username OR email
SUPERADMIN_CREDENTIALS = {
    "admin": {"password": "admin", "name": "System Admin"},
    "it":    {"password": "it",    "name": "IT Admin"},
    "boss":  {"password": "boss",  "name": "Director"},
}


class AuthManager:
    def __init__(self):
        self.db = Database()

    def authenticate_user(self, login_id: str, password: str) -> Optional[Dict]:
        """Authenticate by username (superadmin) or email (DB user)."""
        login_id = login_id.strip()

        # === SUPERADMIN (by username) ===
        cred = SUPERADMIN_CREDENTIALS.get(login_id)
        if cred and password == cred["password"]:
            return {
                "username": login_id,
                "email": "",
                "name": cred["name"],
                "level": "superadmin",
                "department": None,
            }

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
