# backend/core/db.py
import sqlite3 as sql
import json
import bcrypt
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional

DB_PATH = Path(__file__).resolve().parent.parent.parent / "users.db"

class Database:
    def __init__(self):
        self.db_path = DB_PATH
        self.init_db()

    def _get_conn(self):
        conn = sql.connect(self.db_path)
        conn.row_factory = sql.Row  # Trả về dict dễ dùng
        return conn

    def init_db(self):
        """Khởi tạo tất cả bảng"""
        conn = self._get_conn()
        c = conn.cursor()

        # Users
        c.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY,
                username      TEXT UNIQUE NOT NULL,
                email         TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                name          TEXT,
                level         TEXT DEFAULT 'user',
                department    TEXT,
                created_by    TEXT,
                created_at    TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Conversations
        c.execute('''
            CREATE TABLE IF NOT EXISTS conversations (
                id          INTEGER PRIMARY KEY,
                user_email  TEXT NOT NULL,
                department  TEXT,
                title       TEXT,
                files_used  TEXT DEFAULT '[]',
                mode        TEXT,
                created_at  TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at  TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Messages
        c.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id              INTEGER PRIMARY KEY,
                conversation_id INTEGER NOT NULL,
                role            TEXT NOT NULL,
                content         TEXT NOT NULL,
                created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id)
            )
        ''')

        # Uploaded Files
        c.execute('''
            CREATE TABLE IF NOT EXISTS uploaded_files (
                id              INTEGER PRIMARY KEY,
                user_email      TEXT NOT NULL,
                department      TEXT,
                filename        TEXT NOT NULL,
                parsed_text     TEXT NOT NULL,
                file_size_kb    REAL DEFAULT 0,
                conversation_id INTEGER,
                uploaded_at     TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        conn.commit()
        conn.close()

    # ====================== PASSWORD ======================
    @staticmethod
    def hash_password(password: str) -> str:
        return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    @staticmethod
    def check_password(password: str, hashed: str) -> bool:
        try:
            return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
        except:
            return False

    # ====================== USER ======================
    def get_user_by_email(self, email: str):
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("""
            SELECT username, email, password_hash, name, level, department
            FROM users WHERE email = ?
        """, (email.lower().strip(),))
        row = c.fetchone()
        conn.close()
        return dict(row) if row else None

    def create_user(self, username, email, password, name, level, department, created_by):
        conn = self._get_conn()
        c = conn.cursor()
        c.execute('''
            INSERT INTO users (username, email, password_hash, name, level, department, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (username.strip(), email.strip(), self.hash_password(password),
              name.strip(), level, department, created_by, datetime.now().isoformat()))
        conn.commit()
        conn.close()

    def delete_user(self, email: str):
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("DELETE FROM users WHERE email = ?", (email,))
        conn.commit()
        conn.close()

    # ====================== CONVERSATION ======================
    def conv_create(self, user_email: str, department: str, title: str, files_used: list, mode: str) -> int:
        conn = self._get_conn()
        c = conn.cursor()
        now = datetime.now().isoformat()
        c.execute('''
            INSERT INTO conversations (user_email, department, title, files_used, mode, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_email, department, title, json.dumps(files_used, ensure_ascii=False),
              mode, now, now))
        conv_id = c.lastrowid
        conn.commit()
        conn.close()
        return conv_id

    def conv_add_message(self, conv_id: int, role: str, content: str):
        conn = self._get_conn()
        c = conn.cursor()
        now = datetime.now().isoformat()
        c.execute('''
            INSERT INTO messages (conversation_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
        ''', (conv_id, role, content, now))
        c.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conv_id))
        conn.commit()
        conn.close()

    def conv_get_list(self, user_email: str) -> list:
        conn = self._get_conn()
        c = conn.cursor()
        c.execute('''
            SELECT id, title, files_used, mode, updated_at
            FROM conversations WHERE user_email = ?
            ORDER BY updated_at DESC LIMIT 50
        ''', (user_email,))
        rows = [dict(row) for row in c.fetchall()]
        conn.close()
        return rows

    def conv_get_messages(self, conv_id: int) -> list:
        conn = self._get_conn()
        c = conn.cursor()
        c.execute('''
            SELECT role, content FROM messages
            WHERE conversation_id = ? ORDER BY created_at ASC
        ''', (conv_id,))
        rows = [{"role": r["role"], "content": r["content"]} for r in c.fetchall()]
        conn.close()
        return rows

    def conv_delete(self, conv_id: int):
        """Xoá conversation, messages và tất cả files liên quan."""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("DELETE FROM messages WHERE conversation_id = ?", (conv_id,))
        c.execute("DELETE FROM uploaded_files WHERE conversation_id = ?", (conv_id,))
        c.execute("DELETE FROM conversations WHERE id = ?", (conv_id,))
        conn.commit()
        conn.close()

    def conv_rename(self, conv_id: int, title: str):
        """Đổi tên conversation."""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("UPDATE conversations SET title = ? WHERE id = ?", (title, conv_id))
        conn.commit()
        conn.close()

    # ====================== FILE ======================
    def file_save(self, user_email: str, department: str, filename: str,
                  parsed_text: str, file_size_kb: float, conversation_id=None) -> int:
        print(f"[DB] file_save: '{filename}', conv_id: {conversation_id}, text_len: {len(parsed_text)}")
        conn = self._get_conn()
        c = conn.cursor()

        # Check duplicate WITHIN the same conversation
        if conversation_id:
            c.execute('''
                SELECT id FROM uploaded_files
                WHERE user_email = ? AND filename = ? AND conversation_id = ?
                ORDER BY uploaded_at DESC LIMIT 1
            ''', (user_email, filename, conversation_id))
            existing = c.fetchone()
            if existing:
                print(f"[DB] File already exists in this conversation (ID: {existing[0]})")
                conn.close()
                return existing[0]

        c.execute('''
            INSERT INTO uploaded_files 
            (user_email, department, filename, parsed_text, file_size_kb, conversation_id, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_email, department, filename, parsed_text, round(file_size_kb, 1),
              conversation_id, datetime.now().isoformat()))
        file_id = c.lastrowid

        # [NEW] Sync files_used in conversations table
        if conversation_id:
            c.execute("SELECT files_used FROM conversations WHERE id = ?", (conversation_id,))
            conv_row = c.fetchone()
            if conv_row:
                try:
                    files_used = json.loads(conv_row["files_used"] or "[]")
                    if filename not in files_used:
                        files_used.append(filename)
                        c.execute("UPDATE conversations SET files_used = ? WHERE id = ?",
                                  (json.dumps(files_used, ensure_ascii=False), conversation_id))
                except Exception as e:
                    print(f"[DB] Error syncing files_used: {e}")

        conn.commit()
        conn.close()
        print(f"[DB] file_save SUCCESS: id={file_id}")
        return file_id

    def file_get_list(self, user_email: str):
        conn = self._get_conn()
        c = conn.cursor()
        c.execute('''
            SELECT id, filename, file_size_kb, conversation_id, uploaded_at
            FROM uploaded_files WHERE user_email = ? ORDER BY uploaded_at DESC LIMIT 100
        ''', (user_email,))
        rows = [dict(row) for row in c.fetchall()]
        conn.close()
        return rows

    def file_get_by_conv(self, conv_id: int):
        """Lấy danh sách file thuộc về một phiên chat cụ thể."""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute('''
            SELECT id, filename, file_size_kb, uploaded_at
            FROM uploaded_files WHERE conversation_id = ? ORDER BY uploaded_at DESC
        ''', (conv_id,))
        rows = [dict(row) for row in c.fetchall()]
        conn.close()
        return rows

    def file_get_text_by_conv(self, conv_id: int) -> str:
        """Lấy toàn bộ nội dung text của tất cả file trong một phiên chat."""
        print(f"[DB] file_get_text_by_conv: conv_id={conv_id}")
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT parsed_text, filename FROM uploaded_files WHERE conversation_id = ?", (conv_id,))
        rows = c.fetchall()
        conn.close()
        
        if not rows:
            print(f"[DB] file_get_text_by_conv: NO FILES FOUND for conv_id={conv_id}")
            return ""
        
        texts = []
        for r in rows:
            t = r['parsed_text']
            print(f"[DB] file_get_text_by_conv: FOUND '{r['filename']}', length: {len(t)}")
            texts.append(f"--- Nội dung từ file: {r['filename']} ---\n{t}")
        
        full_text = "\n\n".join(texts)
        print(f"[DB] file_get_text_by_conv: TOTAL LENGTH: {len(full_text)}")
        return full_text

    def file_get_text(self, file_id: int, user_email: str) -> Optional[str]:
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT parsed_text FROM uploaded_files WHERE id = ? AND user_email = ?",
                  (file_id, user_email))
        row = c.fetchone()
        conn.close()
        return row["parsed_text"] if row else None

    def file_get_text_by_name(self, filename: str, user_email: str) -> Optional[str]:
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT parsed_text FROM uploaded_files WHERE filename = ? AND user_email = ? ORDER BY uploaded_at DESC LIMIT 1",
                  (filename, user_email))
        row = c.fetchone()
        conn.close()
        return row["parsed_text"] if row else None

    def file_delete(self, file_id: int, user_email: str):
        """Xoá file đã upload."""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("DELETE FROM uploaded_files WHERE id = ? AND user_email = ?",
                  (file_id, user_email))
        conn.commit()
        conn.close()

    def file_delete_all(self, user_email: str):
        """Xoá tất cả file của một user."""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("DELETE FROM uploaded_files WHERE user_email = ?", (user_email,))
        conn.commit()
        conn.close()

    # ====================== USER MANAGEMENT ======================

    def user_list_all(self) -> list:
        """Lấy danh sách tất cả user (không gồm mật khẩu)."""
        conn = self._get_conn()
        c = conn.cursor()
        c.execute(
            "SELECT id, username, email, name, level, department, created_by, created_at "
            "FROM users ORDER BY created_at DESC")
        rows = [dict(row) for row in c.fetchall()]
        conn.close()
        return rows

    def user_update(self, email: str, **kwargs):
        """Cập nhật thông tin user. kwargs: name, level, department, password (plaintext)."""
        conn = self._get_conn()
        c = conn.cursor()
        allowed = {"name", "level", "department"}
        for key in kwargs:
            if key in allowed:
                c.execute(f"UPDATE users SET {key} = ? WHERE email = ?",
                          (kwargs[key], email))
        if "password" in kwargs:
            c.execute("UPDATE users SET password_hash = ? WHERE email = ?",
                      (self.hash_password(kwargs["password"]), email))
        conn.commit()
        conn.close()