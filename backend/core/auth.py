# backend/core/auth.py
from datetime import datetime
from typing import Dict, Optional
import sqlite3 as sql

from .db import Database

DEPARTMENTS = {
    "sale":    "Phòng Kinh Doanh",
    "ketoan":  "Phòng Kế Toán",
    "kythuat": "Phòng Kỹ Thuật",
}

# Superadmin hardcode - KHÔNG lưu vào DB
SUPERADMIN_CREDENTIALS = {
    "admin@companyname.com": {"password": "Admin@2024!", "name": "System Admin"},
    "it@companyname.com":    {"password": "IT@2024!",    "name": "IT Admin"},
    "boss@companyname.com":  {"password": "Boss@2024!",  "name": "Director"},
}

SUPERADMIN_EMAILS = list(SUPERADMIN_CREDENTIALS.keys())
COMPANY_DOMAIN = "@companyname.com"


class AuthManager:
    def __init__(self):
        self.db = Database()

    @staticmethod
    def is_company_email(email: str) -> bool:
        return bool(email) and email.lower().strip().endswith(COMPANY_DOMAIN.lower())

    def authenticate_user(self, email: str, password: str) -> Optional[Dict]:
        """
        Xác thực người dùng - hỗ trợ 2 luồng:
        1. Superadmin (hardcode)
        2. User thường trong DB
        """
        email = email.lower().strip()

        # === SUPERADMIN ===
        if email in SUPERADMIN_CREDENTIALS:
            cred = SUPERADMIN_CREDENTIALS[email]
            if password == cred["password"]:
                return {
                    "username": email.split("@")[0],
                    "email": email,
                    "name": cred["name"],
                    "level": "superadmin",
                    "department": None,
                }
            return None

        # === USER THƯỜNG (từ DB) ===
        user_data = self.db.get_user_by_email(email)
        if user_data and self.db.check_password(password, user_data["password_hash"]):
            return {
                "username": user_data["username"],
                "email": user_data["email"],
                "name": user_data["name"],
                "level": user_data.get("level", "user"),
                "department": user_data.get("department"),
            }
        return None

    def create_user(self, username: str, email: str, password: str, 
                   name: str, level: str, department: str, created_by: str) -> Dict:
        """Validate và tạo user mới"""
        # Validation
        if not all([username, email, password, name, level, department]):
            raise ValueError("Thiếu thông tin bắt buộc")

        if len(password) < 6:
            raise ValueError("Mật khẩu phải có ít nhất 6 ký tự")

        if not self.is_company_email(email):
            raise ValueError(f"Chỉ chấp nhận email thuộc công ty: {COMPANY_DOMAIN}")

        if email in SUPERADMIN_EMAILS:
            raise ValueError("Email này đã được dùng cho tài khoản Superadmin")

        try:
            self.db.create_user(
                username=username,
                email=email,
                password=password,
                name=name,
                level=level,
                department=department,
                created_by=created_by
            )
            return {
                "success": True,
                "message": f"Đã tạo tài khoản **{username}** ({email}) — {level.upper()}"
            }
        except sql.IntegrityError:
            raise ValueError("Username hoặc Email đã tồn tại")
        except Exception as e:
            raise ValueError(f"Lỗi tạo tài khoản: {str(e)}")

    def get_users_by_department(self, department: str):
        # Có thể implement sau nếu cần
        pass

    def get_all_users(self):
        # Có thể implement sau
        pass

    @staticmethod
    def is_superadmin(level: str) -> bool:
        return level == "superadmin"

    @staticmethod
    def is_dept_admin(level: str) -> bool:
        return level == "dept_admin"

    @staticmethod
    def is_any_admin(level: str) -> bool:
        return level in ("superadmin", "dept_admin")