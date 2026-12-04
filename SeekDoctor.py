import sys
import os
import re
import html
import hmac
import sqlite3
import hashlib
import secrets
import shutil
import datetime
import json
import traceback
import faulthandler
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLineEdit, QPushButton, QLabel, QStackedWidget, QScrollArea,
    QFileDialog, QMessageBox, QSizePolicy, QCheckBox, QListWidget, QListWidgetItem,
    QGraphicsDropShadowEffect, QDialog, QTimeEdit, QCalendarWidget, QInputDialog
)
from PyQt5.QtGui import (
    QPixmap, QFont, QPainter, QPainterPath, QIcon, QColor, QPen, QBrush, QTextCharFormat, QRegExpValidator
)
from PyQt5.QtCore import Qt, QRectF, QByteArray, QPoint, QSize, QTime, QDate, QRegExp, QTimer

try:
    from PyQt5.QtSvg import QSvgRenderer  # used to draw the SeekDoctor logo
except ImportError:  # the app still works, with a simpler logo
    QSvgRenderer = None

# =============================================================================
#  THEME  -  change the look of the whole app here
# =============================================================================
APP_NAME = "SeekDoctor"
APP_TAGLINE = "Find the right doctor, faster"
APP_VERSION = "1.8"
SCHOOL_NAME = "Cavite State University – Bacoor City Campus"
FONT_FAMILY = "Segoe UI"

# Default admin account. It is created the first time the program runs if there is no admin yet.
# Change these before giving the program to other people.
DEFAULT_ADMIN_NAME = "SeekDoctor Admin"
DEFAULT_ADMIN_EMAIL = "admin@seekdoctor.com"
DEFAULT_ADMIN_PASSWORD = "admin1234"

LICENSE_MAX_DIGITS = 7          # doctor license number: numbers only, up to 7 digits
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Doctor record status: a regular user's "add doctor" request stays pending until an admin reviews it
STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "seekdoctor.db")
IMAGES_DIR = os.path.join(APP_DIR, "doctor_images")
CRASH_LOG = os.path.join(APP_DIR, "seekdoctor_crash.log")

# Core brand palette (teal, navy, `magenta, gold)
NAVY = "#081c48"
NAVY_HOVER = "#16306b"
NAVY_PRESSED = "#050f2a"
TEAL = "#25a59f"
TEAL_DARK = "#1b7f7a"
TEAL_LIGHT = "#dff3f1"
MAGENTA = "#9a3558"
MAGENTA_HOVER = "#7d2a47"
MAGENTA_PRESSED = "#63203a"
GOLD = "#eebf2d"

THEMES = {
    "light": {
        "bg": "#eef6f5",
        "card": "#ffffff",
        "card_tint": "#f7fbfb",
        "input_bg": "#ffffff",
        "input_error_bg": "#fff8fa",
        "border": "#cfe3e1",
        "text": "#1f2a37",
        "heading": NAVY,
        "muted": "#5b6b7a",
        "pill_bg": TEAL_LIGHT,
        "pill_fg": TEAL_DARK,
        "chip_bg": TEAL_LIGHT,
        "chip_fg": TEAL_DARK,
        "outline_bg": "#ffffff",
        "outline_hover": TEAL_LIGHT,
        "outline_pressed": "#c9e8e5",
        "outline_fg": NAVY,
        "scroll_handle": "#b7d3d0",
        "error_bg": "#fde8ee",
        "ok_bg": "#e3f6ec",
        "ok_fg": "#1b6b43",
        "warn_bg": "#fff4cc",
        "warn_fg": "#7a5b00",
        "shadow_alpha": 22,
    },
    "dark": {
        "bg": "#061126",
        "card": "#0d1d3d",
        "card_tint": "#12264f",
        "input_bg": "#0a1733",
        "input_error_bg": "#2b1222",
        "border": "#1e3d6b",
        "text": "#e6f1f5",
        "heading": "#7de3de",
        "muted": "#9cb3c9",
        "pill_bg": "#123842",
        "pill_fg": "#7de3de",
        "chip_bg": "#123842",
        "chip_fg": "#8beae5",
        "outline_bg": "#0d1d3d",
        "outline_hover": "#16305c",
        "outline_pressed": "#1c3d75",
        "outline_fg": "#e6f1f5",
        "scroll_handle": "#254c7a",
        "error_bg": "#47192c",
        "ok_bg": "#113b2d",
        "ok_fg": "#6ee7b7",
        "warn_bg": "#3b3110",
        "warn_fg": "#f5d76e",
        "shadow_alpha": 70,
    },
}

CURRENT_THEME = "light"


def palette():
    return THEMES[CURRENT_THEME]


def set_theme_mode(mode):
    global CURRENT_THEME
    if mode in THEMES:
        CURRENT_THEME = mode


# =============================================================================
#  LOGO / APPLICATION ICON
# =============================================================================
ICON_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#2fc0b8"/>
      <stop offset="1" stop-color="#081c48"/>
    </linearGradient>
  </defs>
  <rect width="128" height="128" rx="28" ry="28" fill="url(#bg)"/>
  <line x1="82" y1="82" x2="108" y2="108" stroke="#eebf2d" stroke-width="13" stroke-linecap="round"/>
  <circle cx="55" cy="55" r="33" fill="#ffffff" stroke="#eebf2d" stroke-width="9"/>
  <rect x="49" y="36" width="12" height="38" rx="3" fill="#9a3558"/>
  <rect x="36" y="49" width="38" height="12" rx="3" fill="#9a3558"/>
</svg>
"""


def _fallback_logo_pixmap(size):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    tile = QPainterPath()
    tile.addRoundedRect(QRectF(0, 0, size, size), size * 0.22, size * 0.22)
    painter.fillPath(tile, QColor(TEAL_DARK))
    cross = QPainterPath()
    arm, thick = size * 0.56, size * 0.16
    cross.addRoundedRect(QRectF((size - thick) / 2, (size - arm) / 2, thick, arm), thick / 4, thick / 4)
    cross.addRoundedRect(QRectF((size - arm) / 2, (size - thick) / 2, arm, thick), thick / 4, thick / 4)
    painter.fillPath(cross, QColor("#ffffff"))
    painter.end()
    return pixmap


def make_logo_pixmap(size):
    if QSvgRenderer is None:
        return _fallback_logo_pixmap(size)
    renderer = QSvgRenderer(QByteArray(ICON_SVG.encode("utf-8")))
    if not renderer.isValid():
        return _fallback_logo_pixmap(size)
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def make_app_icon():
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(make_logo_pixmap(size))
    return icon


def circular_pixmap(image_path, size):
    source = QPixmap(image_path)
    if source.isNull():
        return None
    scaled = source.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    result = QPixmap(size, size)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addEllipse(QRectF(0, 0, size, size))
    painter.setClipPath(clip)
    painter.drawPixmap(-(scaled.width() - size) // 2, -(scaled.height() - size) // 2, scaled)
    painter.end()
    return result


def store_doctor_image(source_path):
    if not source_path:
        return ""
    try:
        source = os.path.abspath(source_path)
        if not os.path.isfile(source):
            return source_path
        images_dir = os.path.abspath(IMAGES_DIR)
        if os.path.dirname(source) == images_dir:
            return source
        os.makedirs(images_dir, exist_ok=True)
        extension = os.path.splitext(source)[1].lower() or ".png"
        destination = os.path.join(images_dir, f"doctor_{secrets.token_hex(6)}{extension}")
        shutil.copy2(source, destination)
        return destination
    except (OSError, shutil.Error) as error:
        print(f"Could not copy the image: {error}")
        return source_path


# --- Small helpers for dates, schedules and contact details ---
def now_stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def friendly_time(hhmm):
    """'13:30' -> '1:30 PM'"""
    try:
        moment = datetime.datetime.strptime(hhmm, "%H:%M")
    except (TypeError, ValueError):
        return hhmm or ""
    hour = moment.hour % 12 or 12
    return f"{hour}:{moment.minute:02d} {'AM' if moment.hour < 12 else 'PM'}"


def friendly_stamp(stamp):
    """'2026-12-04 15:04' -> 'Dec 4, 2026 3:04 PM'"""
    try:
        moment = datetime.datetime.strptime(stamp, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return stamp or ""
    return f"{moment.strftime('%b')} {moment.day}, {moment.year} {friendly_time(moment.strftime('%H:%M'))}"


def join_words(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def compress_days(days):
    """['Mon', 'Tue', 'Wed', 'Fri'] -> 'Mon–Wed, Fri'"""
    order = [day for day in WEEKDAYS if day in days]
    if len(order) == len(WEEKDAYS):
        return "Every day"
    groups = []
    for day in order:
        if groups and WEEKDAYS.index(day) == WEEKDAYS.index(groups[-1][-1]) + 1:
            groups[-1].append(day)
        else:
            groups.append([day])
    parts = []
    for group in groups:
        if len(group) >= 3:
            parts.append(f"{group[0]}–{group[-1]}")
        else:
            parts.extend(group)
    return ", ".join(parts)


def format_dates(iso_dates):
    """['2026-12-24', '2026-12-26'] -> 'Dec 24, Dec 26, 2026'"""
    by_year = {}
    for text in sorted(iso_dates):
        try:
            day = datetime.date.fromisoformat(text)
        except (TypeError, ValueError):
            continue
        by_year.setdefault(day.year, []).append(f"{day.strftime('%b')} {day.day}")
    return "; ".join(f"{', '.join(items)}, {year}" for year, items in by_year.items())


def schedule_text(data):
    """Readable schedule, e.g. 'Mon–Fri + Dec 24, 2026 · 9:00 AM – 5:00 PM'."""
    if not data:
        return ""
    parts = []
    if data.get("days"):
        parts.append(compress_days(data["days"]))
    if data.get("dates"):
        parts.append(format_dates(data["dates"]))
    if not parts:
        return ""
    text = " + ".join(parts)
    if data.get("start") and data.get("end"):
        text += f" · {friendly_time(data['start'])} – {friendly_time(data['end'])}"
    return text


def load_schedule_data(raw):
    try:
        data = json.loads(raw) if raw else None
    except (TypeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def normalize_phone(text):
    """Keep only the digits after +63: '0917 123 4567' -> '9171234567'."""
    digits = re.sub(r"\D", "", text or "")
    if digits.startswith("63") and len(digits) in (11, 12):
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = digits[1:]
    return digits


def format_phone(digits):
    if len(digits) == 10:
        return f"+63 {digits[:3]} {digits[3:6]} {digits[6:]}"
    if len(digits) == 9:
        return f"+63 {digits[0]} {digits[1:5]} {digits[5:]}"
    return f"+63 {digits}" if digits else ""


def contact_lines(doctor):
    """(caption, value) rows for a doctor's contact details (old records only have 'contact')."""
    rows = []
    phone = (doctor.get("phone") or "").strip()
    email = (doctor.get("email") or "").strip()
    if phone:
        rows.append(("Phone", format_phone(phone)))
    if email:
        rows.append(("Email", email))
    if not rows:
        rows.append(("Contact", (doctor.get("contact") or "").strip() or "N/A"))
    return rows


def contact_summary(doctor):
    return "  ·  ".join(value for _caption, value in contact_lines(doctor) if value != "N/A")


def split_legacy_contact(contact):
    """Try to turn an old free-text contact into (phone digits, email)."""
    text = (contact or "").strip()
    if EMAIL_PATTERN.match(text):
        return "", text
    digits = normalize_phone(text)
    return (digits if 9 <= len(digits) <= 10 else ""), ""


# --- Database Manager Class ---
DOCTOR_FIELDS = (
    "id", "name", "specialty", "hospital", "schedule", "contact", "image_path",
    "license_no", "phone", "email", "schedule_data", "status",
    "submitted_by", "submitted_at", "reviewed_by", "reviewed_at", "review_note",
)
DOCTOR_SELECT = (
    "SELECT " + ", ".join(f"d.{field}" for field in DOCTOR_FIELDS) +
    ", COALESCE(u.full_name, '') FROM doctors d LEFT JOIN users u ON u.id = d.submitted_by"
)
# Columns added in version 1.8. Older seekdoctor.db files get them automatically at start-up.
NEW_DOCTOR_COLUMNS = (
    ("license_no", "TEXT"),
    ("phone", "TEXT"),
    ("email", "TEXT"),
    ("schedule_data", "TEXT"),
    ("status", "TEXT NOT NULL DEFAULT 'approved'"),
    ("submitted_by", "INTEGER"),
    ("submitted_at", "TEXT"),
    ("reviewed_by", "INTEGER"),
    ("reviewed_at", "TEXT"),
    ("review_note", "TEXT"),
)


class DatabaseManager:
    WRITABLE = ("name", "specialty", "hospital", "schedule", "schedule_data", "license_no",
                "phone", "email", "contact", "image_path")
    ACTIVE = (STATUS_PENDING, STATUS_APPROVED)

    def __init__(self, db_name=None):
        self.db_name = db_name or DB_PATH
        self.conn = None
        self.cursor = None
        self._connect()
        self._create_table()
        self._migrate()

    def _connect(self):
        try:
            self.conn = sqlite3.connect(self.db_name)
            self.cursor = self.conn.cursor()
        except sqlite3.Error as e:
            raise RuntimeError(f"Could not open the database file:\n{self.db_name}\n\n{e}")

    def _create_table(self):
        try:
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user'
                )
            """)
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS doctors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    license_no TEXT,
                    specialty TEXT,
                    hospital TEXT,
                    schedule TEXT,
                    schedule_data TEXT,
                    phone TEXT,
                    email TEXT,
                    contact TEXT,
                    image_path TEXT,
                    status TEXT NOT NULL DEFAULT 'approved',
                    submitted_by INTEGER REFERENCES users(id),
                    submitted_at TEXT,
                    reviewed_by INTEGER REFERENCES users(id),
                    reviewed_at TEXT,
                    review_note TEXT
                )
            """)
            self.conn.commit()
        except sqlite3.Error as e:
            raise RuntimeError(f"The database could not be prepared:\n{self.db_name}\n\n{e}")

    def _columns(self, table):
        self.cursor.execute(f"PRAGMA table_info({table})")
        return {row[1] for row in self.cursor.fetchall()}

    def _migrate(self):
        """Add the version 1.8 columns to an older database file, then make sure there is an admin."""
        try:
            existing = self._columns("doctors")
            for column, declaration in NEW_DOCTOR_COLUMNS:
                if column not in existing:
                    self.cursor.execute(f"ALTER TABLE doctors ADD COLUMN {column} {declaration}")
            if "role" not in self._columns("users"):
                self.cursor.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'")
            self.conn.commit()
            self._ensure_admin()
        except sqlite3.Error as e:
            raise RuntimeError(f"The database could not be updated:\n{self.db_name}\n\n{e}")

    def _ensure_admin(self):
        if self.count_admins() > 0:
            return
        self.cursor.execute("SELECT id FROM users WHERE email = ?", (DEFAULT_ADMIN_EMAIL.lower(),))
        row = self.cursor.fetchone()
        if row:
            self.cursor.execute("UPDATE users SET role = 'admin' WHERE id = ?", (row[0],))
            self.conn.commit()
        else:
            self.create_user(DEFAULT_ADMIN_NAME, DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD, role="admin")

    # ----------------------------------------------------------------- users
    @staticmethod
    def _hash_password(password, salt_hex):
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 200_000
        ).hex()

    def create_user(self, full_name, email, password, role="user"):
        email = email.strip().lower()
        salt_hex = secrets.token_hex(16)
        password_hash = self._hash_password(password, salt_hex)
        try:
            self.cursor.execute(
                "INSERT INTO users (full_name, email, password_hash, salt, role) VALUES (?, ?, ?, ?, ?)",
                (full_name.strip(), email, password_hash, salt_hex, role)
            )
            self.conn.commit()
            return True, "Account created successfully."
        except sqlite3.IntegrityError:
            return False, "An account with this email already exists."
        except sqlite3.Error:
            return False, "Could not create the account. Please try again."

    def verify_user(self, email, password):
        email = email.strip().lower()
        try:
            self.cursor.execute(
                "SELECT id, full_name, email, password_hash, salt, role FROM users WHERE email = ?",
                (email,)
            )
            row = self.cursor.fetchone()
        except sqlite3.Error:
            return None
        if not row:
            return None
        expected_hash = self._hash_password(password, row[4])
        if hmac.compare_digest(expected_hash, row[3]):
            return {"id": row[0], "full_name": row[1], "email": row[2], "role": row[5] or "user"}
        return None

    def get_users(self):
        try:
            self.cursor.execute(
                "SELECT id, full_name, email, role FROM users "
                "ORDER BY role = 'admin' DESC, full_name COLLATE NOCASE"
            )
            return [{"id": r[0], "full_name": r[1], "email": r[2], "role": r[3] or "user"}
                    for r in self.cursor.fetchall()]
        except sqlite3.Error:
            return []

    def count_admins(self):
        try:
            self.cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'")
            return self.cursor.fetchone()[0]
        except sqlite3.Error:
            return 0

    def set_user_role(self, user_id, role):
        if role not in ("user", "admin"):
            return False, "Unknown role."
        try:
            self.cursor.execute("SELECT role FROM users WHERE id = ?", (user_id,))
            row = self.cursor.fetchone()
            if row is None:
                return False, "That account no longer exists."
            if role == "user" and row[0] == "admin" and self.count_admins() <= 1:
                return False, "There must always be at least one admin."
            self.cursor.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
            self.conn.commit()
            return True, "Role updated."
        except sqlite3.Error:
            return False, "Could not change the role. Please try again."

    # ----------------------------------------------------------------- doctors
    @staticmethod
    def _row_to_doctor(row):
        doctor = dict(zip(DOCTOR_FIELDS, row))
        doctor["submitted_by_name"] = row[len(DOCTOR_FIELDS)]
        doctor["status"] = doctor.get("status") or STATUS_APPROVED
        return doctor

    def _fetch_doctors(self, where="1=1", params=(), order="d.name COLLATE NOCASE", limit=None):
        sql = f"{DOCTOR_SELECT} WHERE {where} ORDER BY {order}"
        params = list(params)
        if limit:
            sql += " LIMIT ?"
            params.append(limit)
        try:
            self.cursor.execute(sql, params)
            return [self._row_to_doctor(row) for row in self.cursor.fetchall()]
        except sqlite3.Error:
            return []

    def add_doctor(self, doctor, status=STATUS_APPROVED, submitted_by=None, reviewed_by=None):
        """Save a doctor. Returns the new id, or None if saving failed."""
        values = [doctor.get(key, "") for key in self.WRITABLE]
        stamp = now_stamp()
        reviewed_at = stamp if status == STATUS_APPROVED else None
        columns = ", ".join(self.WRITABLE) + ", status, submitted_by, submitted_at, reviewed_by, reviewed_at"
        marks = ", ".join("?" * (len(self.WRITABLE) + 5))
        try:
            self.cursor.execute(
                f"INSERT INTO doctors ({columns}) VALUES ({marks})",
                values + [status, submitted_by, stamp, reviewed_by, reviewed_at]
            )
            self.conn.commit()
            return self.cursor.lastrowid
        except sqlite3.Error:
            return None

    def get_doctor_by_id(self, doctor_id):
        rows = self._fetch_doctors("d.id = ?", (doctor_id,))
        return rows[0] if rows else None

    def get_recent_doctors(self, limit=4):
        return self._fetch_doctors(
            "d.status = ?", (STATUS_APPROVED,),
            order="d.reviewed_at IS NULL, d.reviewed_at DESC, d.id DESC", limit=limit
        )

    def update_doctor(self, doctor_id, doctor):
        assignments = ", ".join(f"{key} = ?" for key in self.WRITABLE)
        values = [doctor.get(key, "") for key in self.WRITABLE]
        try:
            self.cursor.execute(f"UPDATE doctors SET {assignments} WHERE id = ?", values + [doctor_id])
            self.conn.commit()
            return self.cursor.rowcount > 0
        except sqlite3.Error:
            return False

    def delete_doctor(self, doctor_id):
        try:
            self.cursor.execute("DELETE FROM doctors WHERE id = ?", (doctor_id,))
            self.conn.commit()
            return self.cursor.rowcount > 0
        except sqlite3.Error:
            return False

    @staticmethod
    def _like_escape(text):
        return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    @classmethod
    def _word_match(cls, column, text, params):
        safe = cls._like_escape(text.strip())
        condition = f"{column} LIKE ? ESCAPE '\\' OR {column} LIKE ? ESCAPE '\\'"
        params.extend([f"{safe}%", f"% {safe}%"])
        if len(safe) >= 3:
            condition += f" OR {column} LIKE ? ESCAPE '\\'"
            params.append(f"%{safe}%")
        return f"({condition})"

    def search_doctors(self, specialty="", hospital=""):
        """Only approved doctors appear in search results."""
        conditions = ["d.status = ?"]
        params = [STATUS_APPROVED]
        if specialty:
            conditions.append(self._word_match("d.specialty", specialty, params))
        if hospital:
            conditions.append(self._word_match("d.hospital", hospital, params))
        return self._fetch_doctors(" AND ".join(conditions), params)

    def count_doctors(self):
        try:
            self.cursor.execute("SELECT COUNT(*) FROM doctors WHERE status = ?", (STATUS_APPROVED,))
            return self.cursor.fetchone()[0]
        except sqlite3.Error:
            return 0

    def get_distinct_counts(self, column):
        if column not in ("specialty", "hospital"):
            raise ValueError("column must be 'specialty' or 'hospital'")
        try:
            self.cursor.execute(
                f"SELECT TRIM({column}), COUNT(*) FROM doctors "
                f"WHERE status = ? AND {column} IS NOT NULL AND TRIM({column}) != '' "
                f"GROUP BY LOWER(TRIM({column})) ORDER BY LOWER(TRIM({column}))",
                (STATUS_APPROVED,)
            )
            return [(value, count) for value, count in self.cursor.fetchall()]
        except sqlite3.Error:
            return []

    def doctor_exists(self, name, hospital, exclude_id=None, statuses=ACTIVE):
        marks = ", ".join("?" * len(statuses))
        sql = ("SELECT 1 FROM doctors WHERE LOWER(TRIM(name)) = ? "
               "AND LOWER(TRIM(COALESCE(hospital, ''))) = ? "
               f"AND status IN ({marks})")
        params = [name.strip().lower(), hospital.strip().lower(), *statuses]
        if exclude_id is not None:
            sql += " AND id != ?"
            params.append(exclude_id)
        try:
            self.cursor.execute(sql + " LIMIT 1", params)
            return self.cursor.fetchone() is not None
        except sqlite3.Error:
            return False

    def license_owner(self, license_no, exclude_id=None, statuses=ACTIVE):
        """Name of the doctor who already uses this license number (leading zeros ignored), or None."""
        marks = ", ".join("?" * len(statuses))
        sql = ("SELECT name FROM doctors WHERE COALESCE(license_no, '') != '' "
               "AND LTRIM(license_no, '0') = ? "
               f"AND status IN ({marks})")
        params = [license_no.strip().lstrip("0"), *statuses]
        if exclude_id is not None:
            sql += " AND id != ?"
            params.append(exclude_id)
        try:
            self.cursor.execute(sql + " LIMIT 1", params)
            row = self.cursor.fetchone()
            return row[0] if row else None
        except sqlite3.Error:
            return None

    # ----------------------------------------------------------------- add-doctor requests
    def get_requests(self, status=STATUS_PENDING):
        return self._fetch_doctors("d.status = ?", (status,), order="d.submitted_at, d.id")

    def get_user_requests(self, user_id):
        return self._fetch_doctors("d.submitted_by = ?", (user_id,), order="d.submitted_at DESC, d.id DESC")

    def count_pending(self):
        try:
            self.cursor.execute("SELECT COUNT(*) FROM doctors WHERE status = ?", (STATUS_PENDING,))
            return self.cursor.fetchone()[0]
        except sqlite3.Error:
            return 0

    def review_request(self, doctor_id, admin_id, approve, note=""):
        status = STATUS_APPROVED if approve else STATUS_REJECTED
        try:
            self.cursor.execute(
                "UPDATE doctors SET status = ?, reviewed_by = ?, reviewed_at = ?, review_note = ? "
                "WHERE id = ? AND status = ?",
                (status, admin_id, now_stamp(), (note or "").strip(), doctor_id, STATUS_PENDING)
            )
            self.conn.commit()
            return self.cursor.rowcount > 0
        except sqlite3.Error:
            return False

    def remove_request(self, doctor_id, user_id):
        """A user cancels a pending request or clears a rejected one (approved doctors stay)."""
        try:
            self.cursor.execute(
                "DELETE FROM doctors WHERE id = ? AND submitted_by = ? AND status != ?",
                (doctor_id, user_id, STATUS_APPROVED)
            )
            self.conn.commit()
            return self.cursor.rowcount > 0
        except sqlite3.Error:
            return False

    def close(self):
        if self.conn:
            self.conn.close()


# =============================================================================
#  STYLE HELPERS (THEME-AWARE)
# =============================================================================
def app_stylesheet():
    p = palette()
    return f"""
        QMainWindow {{ background-color: {p["bg"]}; }}
        QDialog {{ background-color: {p["bg"]}; }}
        QToolTip {{
            background-color: {NAVY};
            color: #ffffff;
            border: 1px solid {GOLD};
            border-radius: 6px;
            padding: 5px 10px;
        }}
        QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px 2px; }}
        QScrollBar::handle:vertical {{ background: {p["scroll_handle"]}; border-radius: 5px; min-height: 32px; }}
        QScrollBar::handle:vertical:hover {{ background: {TEAL}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    """


def input_qss():
    p = palette()
    return f"""
        QLineEdit {{
            background-color: {p["input_bg"]};
            color: {p["text"]};
            border: 2px solid {p["border"]};
            border-radius: 10px;
            padding: 4px 12px;
            selection-background-color: {TEAL};
        }}
        QLineEdit:focus {{
            border: 2px solid {TEAL};
            background-color: {p["card_tint"]};
        }}
    """


def input_error_qss():
    p = palette()
    return input_qss() + f"""
        QLineEdit {{ border: 2px solid {MAGENTA}; background-color: {p["input_error_bg"]}; }}
        QLineEdit:focus {{ border: 2px solid {MAGENTA}; }}
    """


def card_qss():
    p = palette()
    return f"""
        QFrame#card {{
            background-color: {p["card"]};
            border: 2px solid {p["border"]};
            border-radius: 18px;
        }}
    """


def stat_card_qss():
    p = palette()
    return f"""
        QFrame#statCard {{
            background-color: {p["card"]};
            border: 2px solid {p["border"]};
            border-radius: 14px;
        }}
        QFrame#statCard:hover {{
            border: 2px solid {TEAL};
            background-color: {p["card_tint"]};
        }}
    """


def doctor_card_qss():
    p = palette()
    return f"""
        QFrame#doctorCard {{
            background-color: {p["card"]};
            border: 2px solid {p["border"]};
            border-radius: 14px;
        }}
        QFrame#doctorCard:hover {{
            border: 2px solid {TEAL};
            background-color: {p["card_tint"]};
        }}
    """


def recent_row_qss():
    p = palette()
    return f"""
        QFrame#recentRow {{
            background-color: {p["card_tint"]};
            border: 1px solid {p["border"]};
            border-radius: 12px;
        }}
        QFrame#recentRow:hover {{
            border: 1px solid {TEAL};
            background-color: {p["pill_bg"]};
        }}
    """


def pill_qss():
    p = palette()
    return f"""
        background-color: {p["pill_bg"]};
        color: {p["pill_fg"]};
        border-radius: 10px;
        padding: 2px 9px;
    """


def header_qss():
    return f"""
        QFrame#headerBar {{
            background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {NAVY}, stop:1 {TEAL_DARK});
            border-bottom: 3px solid {GOLD};
        }}
        QLabel#brandTitle {{ color: #ffffff; background: transparent; }}
        QLabel#brandTagline {{ color: #bfe8e4; background: transparent; }}
        QLabel#userChip {{
            color: #ffffff;
            background-color: rgba(255, 255, 255, 38);
            border: 1px solid rgba(255, 255, 255, 80);
            border-radius: 15px;
            padding: 2px 14px;
        }}
        QPushButton#navBtn {{
            color: #ffffff;
            background-color: transparent;
            border: 2px solid rgba(255, 255, 255, 120);
            border-radius: 15px;
            padding: 2px 14px;
            outline: none;
        }}
        QPushButton#navBtn:hover {{ background-color: rgba(255, 255, 255, 40); }}
        QPushButton#navBtn:pressed {{ background-color: rgba(255, 255, 255, 70); }}
        QPushButton#navBtn[active="true"] {{
            background-color: {GOLD};
            color: {NAVY};
            border: 2px solid {GOLD};
        }}
        QPushButton#navBtn:focus {{ border: 2px solid {GOLD}; }}
    """


def footer_qss():
    return f"""
        QFrame#footerBar {{
            background-color: {NAVY};
            border-top: 3px solid {TEAL};
        }}
        QFrame#footerBar QLabel {{ color: #b8c7e0; background: transparent; }}
    """


def options_popup_qss():
    p = palette()
    return f"""
        QFrame#optionsPopup {{
            background-color: {p["card"]};
            border: 2px solid {TEAL};
            border-radius: 10px;
        }}
        QLabel#optionsTitle {{ color: {p["muted"]}; background: transparent; padding: 2px 4px; }}
        QLabel#optionsEmpty {{ color: {p["muted"]}; background: transparent; padding: 6px 4px; }}
        QListWidget {{ background: transparent; border: none; outline: 0; }}
        QListWidget::item {{ padding-left: 12px; border-radius: 8px; color: {p["text"]}; }}
        QListWidget::item:hover {{ background-color: {p["pill_bg"]}; color: {p["heading"]}; }}
        QListWidget::item:selected {{ background-color: {p["pill_bg"]}; color: {p["heading"]}; }}
    """


def status_pill_qss(status):
    p = palette()
    colors = {
        STATUS_PENDING: (p["warn_bg"], p["warn_fg"]),
        STATUS_APPROVED: (p["ok_bg"], p["ok_fg"]),
        STATUS_REJECTED: (p["error_bg"], "#ff9eb8" if CURRENT_THEME == "dark" else MAGENTA),
        "admin": (p["pill_bg"], p["pill_fg"]),
        "user": (p["card_tint"], p["muted"]),
    }
    bg, fg = colors.get(status, (p["pill_bg"], p["pill_fg"]))
    return f"background-color: {bg}; color: {fg}; border-radius: 10px; padding: 2px 10px;"


def notice_qss():
    p = palette()
    return (f"background-color: {p['warn_bg']}; color: {p['warn_fg']}; "
            f"border: 1px solid {GOLD}; border-radius: 10px; padding: 8px 12px;")


def phone_prefix_qss():
    p = palette()
    return (f"QLabel {{ background-color: {p['pill_bg']}; color: {p['pill_fg']}; "
            f"border: 2px solid {p['border']}; border-radius: 10px; }}")


def schedule_box_qss(invalid=False):
    p = palette()
    border = MAGENTA if invalid else p["border"]
    background = p["input_error_bg"] if invalid else p["card_tint"]
    return f"QFrame#scheduleBox {{ background-color: {background}; border: 2px solid {border}; border-radius: 12px; }}"


def day_toggle_qss():
    p = palette()
    return f"""
        QPushButton {{
            background-color: {p["input_bg"]};
            color: {p["text"]};
            border: 2px solid {p["border"]};
            border-radius: 9px;
            outline: none;
        }}
        QPushButton:hover {{ border: 2px solid {TEAL}; }}
        QPushButton:checked {{ background-color: {TEAL_DARK}; color: #ffffff; border: 2px solid {TEAL_DARK}; }}
        QPushButton:focus {{ border: 2px solid {GOLD}; }}
    """


def time_edit_qss():
    p = palette()
    return f"""
        QTimeEdit {{
            background-color: {p["input_bg"]};
            color: {p["text"]};
            border: 2px solid {p["border"]};
            border-radius: 8px;
            padding: 2px 6px;
            selection-background-color: {TEAL};
        }}
        QTimeEdit:focus {{ border: 2px solid {TEAL}; }}
    """


def calendar_qss():
    p = palette()
    return f"""
        QCalendarWidget QWidget#qt_calendar_navigationbar {{ background-color: {NAVY}; }}
        QCalendarWidget QToolButton {{
            color: #ffffff; background: transparent; font-weight: bold; padding: 4px 10px;
        }}
        QCalendarWidget QToolButton:hover {{ background-color: {TEAL_DARK}; border-radius: 6px; }}
        QCalendarWidget QSpinBox {{ color: {NAVY}; background: #ffffff; }}
        QCalendarWidget QAbstractItemView {{
            background-color: {p["card"]};
            color: {p["text"]};
            selection-background-color: {TEAL};
            selection-color: #ffffff;
            outline: 0;
        }}
        QCalendarWidget QAbstractItemView:disabled {{ color: {p["muted"]}; }}
    """


def link_button_qss():
    link_color = "#7de3de" if CURRENT_THEME == "dark" else TEAL_DARK
    return f"""
        QPushButton {{ color: {link_color}; border: none; text-decoration: underline; background: transparent; outline: none; }}
        QPushButton:hover {{ color: {GOLD}; }}
    """


def apply_card_shadow(widget, blur=18, y_offset=4, alpha=None):
    p = palette()
    eff_alpha = p["shadow_alpha"] if alpha is None else alpha
    shadow = widget.graphicsEffect()
    if not isinstance(shadow, QGraphicsDropShadowEffect):
        # first time only: replacing a widget's shadow again and again (on every theme change) can crash Qt
        shadow = QGraphicsDropShadowEffect(widget)
        widget.setGraphicsEffect(shadow)
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, y_offset)
    shadow.setColor(QColor(4, 14, 36, eff_alpha))


def clear_layout(layout):
    """Empty a layout. Widgets are hidden now and deleted later by Qt, which is safe even when
    one of them is the button that was just clicked (deleting it right away can crash the program)."""
    while layout.count():
        item = layout.takeAt(0)
        if item is None:
            continue
        widget = item.widget()
        child_layout = item.layout()
        if widget is not None:
            widget.hide()
            widget.deleteLater()
        elif child_layout is not None:
            clear_layout(child_layout)


def _button_qss(bg, hover, pressed, fg="#ffffff", border="transparent", focus_border=GOLD):
    return f"""
        QPushButton {{
            background-color: {bg};
            color: {fg};
            border: 2px solid {border};
            border-radius: 10px;
            padding: 4px 16px;
            outline: none;
        }}
        QPushButton:hover {{ background-color: {hover}; }}
        QPushButton:pressed {{ background-color: {pressed}; }}
        QPushButton:focus {{ border: 2px solid {focus_border}; }}
        QPushButton:disabled {{ background-color: #9aa9b5; color: #eef2f5; border: 2px solid transparent; }}
    """


def button_styles():
    p = palette()
    return {
        "primary": _button_qss(NAVY, NAVY_HOVER, NAVY_PRESSED, fg="#ffffff", border=TEAL if CURRENT_THEME == "dark" else "transparent"),
        "accent": _button_qss(MAGENTA, MAGENTA_HOVER, MAGENTA_PRESSED),
        "teal": _button_qss(TEAL_DARK, "#16696a", "#115150"),
        "outline": _button_qss(
            p["outline_bg"], p["outline_hover"], p["outline_pressed"],
            fg=p["outline_fg"], border=TEAL, focus_border=GOLD
        ),
    }


def style_button(button, kind="primary"):
    button.setProperty("btnKind", kind)
    button.setStyleSheet(button_styles()[kind])


def make_label(text, size=10, bold=False, color=None, center=False):
    p = palette()
    resolved_color = p["text"] if color is None else color
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setFont(QFont(FONT_FAMILY, size, QFont.Bold if bold else QFont.Normal))
    label.setStyleSheet(f"color: {resolved_color}; background: transparent;")
    if center:
        label.setAlignment(Qt.AlignCenter)
        label.setWordWrap(True)
    return label


def _reset_invalid(field):
    if field.property("invalid"):
        field.setProperty("invalid", False)
        field.setStyleSheet(input_qss())


def flag_invalid(field):
    field.setProperty("invalid", True)
    field.setStyleSheet(input_error_qss())
    field.setFocus()


def make_input(placeholder, password=False):
    line_edit = QLineEdit()
    line_edit.setPlaceholderText(placeholder)
    line_edit.setFixedHeight(42)
    line_edit.setFont(QFont(FONT_FAMILY, 11))
    if password:
        line_edit.setEchoMode(QLineEdit.Password)
    line_edit.setStyleSheet(input_qss())
    line_edit.textChanged.connect(lambda _text, f=line_edit: _reset_invalid(f))
    return line_edit


def add_field(layout, caption, placeholder="", required=False, password=False):
    group = QVBoxLayout()
    group.setSpacing(4)
    lbl = make_label(caption + (" *" if required else ""), 9, True, palette()["heading"])
    lbl.setProperty("role", "fieldCaption")
    group.addWidget(lbl)
    field = make_input(placeholder, password)
    group.addWidget(field)
    layout.addLayout(group)
    return field


def make_show_password_checkbox(*fields):
    box = QCheckBox("Show password")
    box.setCursor(Qt.PointingHandCursor)
    box.setFocusPolicy(Qt.TabFocus)
    box.setFont(QFont(FONT_FAMILY, 9))
    box.setStyleSheet(f"QCheckBox {{ color: {palette()['muted']}; background: transparent; spacing: 6px; }}")

    def toggle(checked):
        mode = QLineEdit.Normal if checked else QLineEdit.Password
        for field in fields:
            field.setEchoMode(mode)

    box.toggled.connect(toggle)
    return box


def make_arrow_icon():
    size = 20
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2.0)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor("#7de3de" if CURRENT_THEME == "dark" else TEAL_DARK))
    pen.setWidthF(2.4)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    painter.drawLine(5, 8, 10, 13)
    painter.drawLine(10, 13, 15, 8)
    painter.end()
    return QIcon(pixmap)


class OptionsPopup(QFrame):
    ROW_HEIGHT = 40
    MAX_ROWS = 6

    def __init__(self, line_edit):
        super().__init__(line_edit, Qt.Popup)
        self.line_edit = line_edit
        self.options = []
        self.noun = "options"
        self.setObjectName("optionsPopup")
        self.apply_theme()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        self.title_label = QLabel()
        self.title_label.setObjectName("optionsTitle")
        self.title_label.setFont(QFont(FONT_FAMILY, 9, QFont.Bold))
        layout.addWidget(self.title_label)

        self.empty_label = QLabel()
        self.empty_label.setObjectName("optionsEmpty")
        self.empty_label.setFont(QFont(FONT_FAMILY, 10))
        self.empty_label.setWordWrap(True)
        layout.addWidget(self.empty_label)

        self.list = QListWidget()
        self.list.setFont(QFont(FONT_FAMILY, 11))
        self.list.setFrameShape(QFrame.NoFrame)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setMouseTracking(True)
        self.list.setCursor(Qt.PointingHandCursor)
        self.list.itemClicked.connect(self._picked)
        layout.addWidget(self.list)

    def apply_theme(self):
        self.setStyleSheet(options_popup_qss())

    def set_options(self, options, noun):
        self.options = list(options)
        self.noun = noun

    def open_list(self):
        self.apply_theme()
        typed = self.line_edit.text().strip().lower()
        self.list.clear()
        for value, count in self.options:
            item = QListWidgetItem(f"{value}   \u2014   {count} doctor{'s' if count != 1 else ''}")
            item.setData(Qt.UserRole, value)
            item.setSizeHint(QSize(0, self.ROW_HEIGHT))
            self.list.addItem(item)
            if typed and value.lower() == typed:
                self.list.setCurrentItem(item)

        has_options = bool(self.options)
        if has_options:
            self.title_label.setText(f"Saved {self.noun} ({len(self.options)}) - click one to use it")
        else:
            self.title_label.setText(f"Saved {self.noun}")
            self.empty_label.setText(f"No {self.noun} saved yet. Add a doctor first, or just type your own.")
        self.empty_label.setVisible(not has_options)
        self.list.setVisible(has_options)
        self.list.setFixedHeight(min(len(self.options), self.MAX_ROWS) * self.ROW_HEIGHT + 4)

        self.setFixedWidth(max(self.line_edit.width(), 280))
        self.adjustSize()

        position = self.line_edit.mapToGlobal(QPoint(0, self.line_edit.height() + 4))
        screen = QApplication.primaryScreen()
        if screen is not None and position.y() + self.height() > screen.availableGeometry().bottom():
            position = self.line_edit.mapToGlobal(QPoint(0, -self.height() - 4))
        self.move(position)
        self.show()

    def _picked(self, item):
        self.line_edit.setText(item.data(Qt.UserRole))
        self.hide()
        self.line_edit.setFocus()


def set_options(line_edit, options, noun):
    popup = line_edit.__dict__.get("options_popup")
    if popup is None:
        popup = OptionsPopup(line_edit)
        line_edit.options_popup = popup
        arrow = line_edit.addAction(make_arrow_icon(), QLineEdit.TrailingPosition)
        arrow.setToolTip(f"Show the saved {noun}")
        arrow.triggered.connect(lambda checked=False, p=popup: p.open_list())
    else:
        popup.apply_theme()
    popup.set_options(options, noun)


def make_button(text, kind="primary", width=None, height=42, size=11):
    button = QPushButton(text)
    button.setCursor(Qt.PointingHandCursor)
    button.setFocusPolicy(Qt.TabFocus)
    button.setFont(QFont(FONT_FAMILY, size, QFont.Bold))
    button.setFixedHeight(height)
    if width:
        button.setFixedWidth(width)
    style_button(button, kind)
    return button


def make_link_button(text):
    button = QPushButton(text)
    button.setFlat(True)
    button.setCursor(Qt.PointingHandCursor)
    button.setFocusPolicy(Qt.TabFocus)
    button.setFont(QFont(FONT_FAMILY, 10, QFont.Bold))
    button.setProperty("btnKind", "link")
    button.setStyleSheet(link_button_qss())
    return button


def make_link_row(prompt, link_text, slot):
    row = QHBoxLayout()
    row.setSpacing(6)
    row.addStretch(1)
    lbl = make_label(prompt, 10, False, palette()["muted"])
    lbl.setProperty("role", "muted")
    row.addWidget(lbl)
    link = make_link_button(link_text)
    link.clicked.connect(slot)
    row.addWidget(link)
    row.addStretch(1)
    return row


def make_card(width, shadow=True):
    card = QFrame()
    card.setObjectName("card")
    card.setFixedWidth(width)
    card.setStyleSheet(card_qss())
    if shadow:
        apply_card_shadow(card)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(32, 26, 32, 26)
    layout.setSpacing(12)
    return card, layout


def place_card(page, card):
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    scroll.setStyleSheet(
        "QScrollArea { border: none; background: transparent; }"
        "QWidget#pageInner { background: transparent; }"
    )
    inner = QWidget()
    inner.setObjectName("pageInner")
    inner_layout = QVBoxLayout(inner)
    inner_layout.setContentsMargins(24, 18, 24, 18)
    inner_layout.addStretch(1)
    inner_layout.addWidget(card, alignment=Qt.AlignHCenter)
    inner_layout.addStretch(1)
    scroll.setWidget(inner)

    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.addWidget(scroll)


class StatusLabel(QLabel):
    def __init__(self):
        super().__init__("")
        self.setTextFormat(Qt.PlainText)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignCenter)
        self.setFont(QFont(FONT_FAMILY, 10, QFont.Bold))
        self.setVisible(False)
        self._kind = None
        self._message = ""

    def _apply_style(self):
        p = palette()
        if self._kind == "error":
            self.setStyleSheet(
                f"background-color: {p['error_bg']}; color: {'#ff9eb8' if CURRENT_THEME == 'dark' else MAGENTA}; "
                f"border-radius: 8px; padding: 8px 12px;"
            )
        elif self._kind == "success":
            self.setStyleSheet(
                f"background-color: {p['ok_bg']}; color: {p['ok_fg']}; "
                f"border-radius: 8px; padding: 8px 12px;"
            )

    def refresh_theme(self):
        if self.isVisible() and self._kind:
            self._apply_style()

    def show_error(self, message):
        self._message = message
        self._kind = "error"
        self.setText(message)
        self._apply_style()
        self.setVisible(True)

    def show_success(self, message):
        self._message = message
        self._kind = "success"
        self.setText(message)
        self._apply_style()
        self.setVisible(True)

    def clear_status(self):
        self._message = ""
        self._kind = None
        self.setText("")
        self.setVisible(False)


# =============================================================================
#  NEW INPUTS (license number, +63 phone, schedule with calendar and time) AND SHARED PIECES
# =============================================================================
def make_doctor_avatar(doctor, size=56):
    avatar = QLabel()
    avatar.setFixedSize(size, size)
    avatar.setAlignment(Qt.AlignCenter)
    photo = None
    image_path = doctor.get("image_path")
    if image_path and os.path.exists(image_path):
        photo = circular_pixmap(image_path, size)
    if photo is not None:
        avatar.setPixmap(photo)
    else:
        words = [w for w in (doctor.get("name") or "").replace("Dr.", "").split() if w]
        avatar.setText("".join(w[0] for w in words[:2]).upper() or "?")
        avatar.setFont(QFont(FONT_FAMILY, max(10, size // 4), QFont.Bold))
        avatar.setStyleSheet(f"background-color: {TEAL}; color: #ffffff; border-radius: {size // 2}px;")
    return avatar


def doctor_info_rows(doctor):
    rows = [
        ("License No.", doctor.get("license_no") or "Not provided"),
        ("Hospital", doctor.get("hospital") or "N/A"),
        ("Schedule", doctor.get("schedule") or "N/A"),
    ]
    return rows + contact_lines(doctor)


def make_info_label(caption, value, size=9):
    p = palette()
    label = QLabel(f"<b>{caption}:</b> {html.escape(str(value))}")
    label.setTextFormat(Qt.RichText)
    label.setFont(QFont(FONT_FAMILY, size))
    label.setStyleSheet(f"color: {p['text']}; background: transparent;")
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return label


STATUS_LABELS = {
    STATUS_PENDING: "Pending", STATUS_APPROVED: "Approved", STATUS_REJECTED: "Rejected",
    "admin": "Admin", "user": "User",
}


def make_status_pill(status):
    pill = QLabel(STATUS_LABELS.get(status, str(status).title()))
    pill.setTextFormat(Qt.PlainText)
    pill.setFont(QFont(FONT_FAMILY, 8, QFont.Bold))
    pill.setStyleSheet(status_pill_qss(status))
    pill.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return pill


def make_specialty_pill(text):
    pill = QLabel(text)
    pill.setTextFormat(Qt.PlainText)
    pill.setFont(QFont(FONT_FAMILY, 8, QFont.Bold))
    pill.setStyleSheet(pill_qss())
    pill.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return pill


def make_notice_label(text=""):
    label = QLabel(text)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setFont(QFont(FONT_FAMILY, 9, QFont.Bold))
    label.setStyleSheet(notice_qss())
    return label


def make_row_card():
    p = palette()
    card = QFrame()
    card.setObjectName("doctorCard")
    card.setStyleSheet(doctor_card_qss())
    apply_card_shadow(card, blur=14, y_offset=3, alpha=p["shadow_alpha"])
    layout = QVBoxLayout(card)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(8)
    return card, layout


def ask_yes_no(parent, title, text, yes_text="Yes", no_text="Cancel"):
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Question)
    box.setWindowTitle(title)
    box.setTextFormat(Qt.PlainText)
    box.setText(text)
    yes_button = box.addButton(yes_text, QMessageBox.AcceptRole)
    no_button = box.addButton(no_text, QMessageBox.RejectRole)
    box.setDefaultButton(no_button)
    box.exec_()
    answer = box.clickedButton() is yes_button
    box.deleteLater()
    return answer


def add_digits_field(layout, caption, placeholder, max_digits, required=False):
    """Text box that only accepts numbers, up to max_digits (used for the license number)."""
    field = add_field(layout, caption, placeholder, required=required)
    field.setMaxLength(max_digits)
    field.setValidator(QRegExpValidator(QRegExp(f"[0-9]{{0,{max_digits}}}"), field))
    return field


def add_phone_field(layout, caption):
    """Phone box with a fixed +63 in front. The user types the rest, e.g. 917 123 4567."""
    group = QVBoxLayout()
    group.setSpacing(4)
    caption_label = make_label(caption, 9, True, palette()["heading"])
    caption_label.setProperty("role", "fieldCaption")
    group.addWidget(caption_label)

    row = QHBoxLayout()
    row.setSpacing(6)
    prefix = QLabel("+63")
    prefix.setProperty("role", "phonePrefix")
    prefix.setFixedSize(58, 42)
    prefix.setAlignment(Qt.AlignCenter)
    prefix.setFont(QFont(FONT_FAMILY, 11, QFont.Bold))
    prefix.setStyleSheet(phone_prefix_qss())
    prefix.setToolTip("Philippine number (+63)")
    row.addWidget(prefix)

    field = make_input("9XX XXX XXXX")
    field.setMaxLength(13)
    field.setValidator(QRegExpValidator(QRegExp("[0-9 ]{0,13}"), field))
    field.setToolTip("Type the number without +63. A leading 0 (like 0917...) is removed for you.")
    row.addWidget(field, 1)
    group.addLayout(row)
    layout.addLayout(group)
    return field


class StepTimeEdit(QTimeEdit):
    """Time box where the arrows / mouse wheel move the minutes in 15-minute steps."""
    MINUTE_STEP = 15

    def stepBy(self, steps):
        if self.currentSection() == QTimeEdit.MinuteSection:
            self.setTime(self.time().addSecs(steps * self.MINUTE_STEP * 60))
        else:
            super().stepBy(steps)


class CalendarDialog(QDialog):
    """Pick one or more dates on a calendar. Chosen dates are marked and listed under the calendar."""

    def __init__(self, chosen, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} - Pick dates")
        self.setMinimumWidth(420)
        self.chosen = {d for d in chosen if QDate.fromString(d, "yyyy-MM-dd").isValid()}
        self._painted = set()
        p = palette()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)
        layout.addWidget(make_label("Pick the dates the doctor is available", 13, True, p["heading"]))
        layout.addWidget(make_label('Click a date, then press "Add this date". Double-clicking a date also works.',
                                    9, False, p["muted"]))

        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.calendar.setStyleSheet(calendar_qss())
        earliest = QDate.currentDate()
        for key in self.chosen:
            day = QDate.fromString(key, "yyyy-MM-dd")
            if day < earliest:
                earliest = day
        self.calendar.setMinimumDate(earliest)
        self.calendar.selectionChanged.connect(self._update_toggle_button)
        self.calendar.activated.connect(lambda _date: self.toggle_selected())
        layout.addWidget(self.calendar)

        self.toggle_button = make_button("Add this date", "teal", height=38, size=10)
        self.toggle_button.clicked.connect(self.toggle_selected)
        layout.addWidget(self.toggle_button)

        self.summary = make_label("", 10, False, p["text"])
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)

        buttons = QHBoxLayout()
        clear_link = make_link_button("Clear all dates")
        clear_link.clicked.connect(self.clear_all)
        buttons.addWidget(clear_link)
        buttons.addStretch(1)
        cancel = make_button("Cancel", "outline", width=100, height=38, size=10)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)
        done = make_button("Done", "primary", width=100, height=38, size=10)
        done.clicked.connect(self.accept)
        buttons.addWidget(done)
        layout.addLayout(buttons)
        self._refresh()

    def _selected_key(self):
        return self.calendar.selectedDate().toString("yyyy-MM-dd")

    def toggle_selected(self):
        key = self._selected_key()
        if key in self.chosen:
            self.chosen.discard(key)
        else:
            self.chosen.add(key)
        self._refresh()

    def clear_all(self):
        self.chosen.clear()
        self._refresh()

    def _update_toggle_button(self):
        if self._selected_key() in self.chosen:
            self.toggle_button.setText("Remove this date")
            style_button(self.toggle_button, "outline")
        else:
            self.toggle_button.setText("Add this date")
            style_button(self.toggle_button, "teal")

    def _refresh(self):
        p = palette()
        mark = QTextCharFormat()
        mark.setBackground(QBrush(QColor(p["pill_bg"])))
        mark.setForeground(QBrush(QColor(p["pill_fg"])))
        mark.setFontWeight(QFont.Bold)
        for key in self._painted - self.chosen:
            self.calendar.setDateTextFormat(QDate.fromString(key, "yyyy-MM-dd"), QTextCharFormat())
        for key in self.chosen:
            self.calendar.setDateTextFormat(QDate.fromString(key, "yyyy-MM-dd"), mark)
        self._painted = set(self.chosen)
        self.summary.setText(f"Chosen dates: {format_dates(self.chosen)}" if self.chosen
                             else "No dates chosen yet.")
        self._update_toggle_button()

    def dates(self):
        return sorted(self.chosen)


class ScheduleInput(QFrame):
    """Schedule picker: weekly days, optional calendar dates, and a start/end time."""
    DEFAULT_START = (9, 0)
    DEFAULT_END = (17, 0)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("scheduleBox")
        self.dates = []
        self.legacy_text = ""
        self.invalid = False
        self._muted_labels = []
        self._links = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        layout.addWidget(self._caption("Days of the week"))
        days_row = QHBoxLayout()
        days_row.setSpacing(6)
        self.day_buttons = {}
        for day in WEEKDAYS:
            button = QPushButton(day)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.TabFocus)
            button.setFont(QFont(FONT_FAMILY, 9, QFont.Bold))
            button.setFixedSize(48, 34)
            button.setToolTip(f"Available every {day}")
            button.toggled.connect(self._changed)
            days_row.addWidget(button)
            self.day_buttons[day] = button
        days_row.addStretch(1)
        layout.addLayout(days_row)

        quick_row = QHBoxLayout()
        quick_row.setSpacing(14)
        for text, days in (("Mon–Fri", WEEKDAYS[:5]), ("Mon–Sat", WEEKDAYS[:6]),
                           ("Every day", WEEKDAYS), ("Clear days", ())):
            link = make_link_button(text)
            link.clicked.connect(lambda checked=False, chosen=days: self.set_days(chosen))
            quick_row.addWidget(link)
            self._links.append(link)
        quick_row.addStretch(1)
        layout.addLayout(quick_row)

        layout.addWidget(self._caption("Specific dates on the calendar (optional)"))
        dates_row = QHBoxLayout()
        dates_row.setSpacing(10)
        self.dates_label = make_label("No specific dates", 9, False, palette()["text"])
        self.dates_label.setWordWrap(True)
        dates_row.addWidget(self.dates_label, 1)
        self.calendar_button = make_button("Open calendar", "outline", width=150, height=34, size=9)
        self.calendar_button.setToolTip("Pick exact dates, for example a doctor who only visits on some days")
        self.calendar_button.clicked.connect(self.open_calendar)
        dates_row.addWidget(self.calendar_button)
        layout.addLayout(dates_row)

        layout.addWidget(self._caption("Time"))
        time_row = QHBoxLayout()
        time_row.setSpacing(8)
        time_row.addWidget(self._caption("From", bold=False))
        self.start_edit = self._make_time_edit(QTime(*self.DEFAULT_START))
        time_row.addWidget(self.start_edit)
        time_row.addWidget(self._caption("to", bold=False))
        self.end_edit = self._make_time_edit(QTime(*self.DEFAULT_END))
        time_row.addWidget(self.end_edit)
        time_row.addStretch(1)
        layout.addLayout(time_row)

        self.preview_label = make_label("", 10, True, palette()["heading"])
        self.preview_label.setWordWrap(True)
        layout.addWidget(self.preview_label)

        self.legacy_label = self._caption("", bold=False)
        self.legacy_label.setWordWrap(True)
        self.legacy_label.setVisible(False)
        layout.addWidget(self.legacy_label)

        self.apply_theme()
        self._changed()

    def _caption(self, text, bold=True):
        label = make_label(text, 9, bold, palette()["muted"])
        self._muted_labels.append(label)
        return label

    def _make_time_edit(self, default_time):
        edit = StepTimeEdit(default_time)
        edit.setDisplayFormat("h:mm AP")
        edit.setFixedSize(124, 38)
        edit.setFont(QFont(FONT_FAMILY, 10))
        edit.setToolTip("Click the hour or the minutes, then use the arrows or mouse wheel. Minutes move by 15.")
        edit.timeChanged.connect(self._changed)
        return edit

    # --- reading and writing the schedule
    def selected_days(self):
        return [day for day in WEEKDAYS if self.day_buttons[day].isChecked()]

    def set_days(self, days):
        for day, button in self.day_buttons.items():
            button.setChecked(day in days)
        self._changed()

    def set_dates(self, dates):
        self.dates = sorted(set(dates))
        self._changed()

    def open_calendar(self):
        dialog = CalendarDialog(self.dates, self.window())
        accepted = dialog.exec_() == QDialog.Accepted
        chosen = dialog.dates()
        dialog.deleteLater()
        if accepted:
            self.set_dates(chosen)

    def data(self):
        days = self.selected_days()
        if not days and not self.dates:
            return None
        return {
            "days": days,
            "dates": list(self.dates),
            "start": self.start_edit.time().toString("HH:mm"),
            "end": self.end_edit.time().toString("HH:mm"),
        }

    def display_text(self):
        return schedule_text(self.data())

    def problem(self):
        if self.data() is None:
            return "Pick at least one day of the week, or a date on the calendar."
        if self.end_edit.time() <= self.start_edit.time():
            return "The end time must be later than the start time."
        return None

    def set_data(self, data, legacy_text=""):
        self.clear()
        if data:
            for day in data.get("days", []):
                if day in self.day_buttons:
                    self.day_buttons[day].setChecked(True)
            self.dates = sorted(data.get("dates", []))
            for edit, key in ((self.start_edit, "start"), (self.end_edit, "end")):
                value = QTime.fromString(data.get(key) or "", "HH:mm")
                if value.isValid():
                    edit.setTime(value)
        elif legacy_text:
            self.legacy_text = legacy_text
        self._changed()

    def clear(self):
        for button in self.day_buttons.values():
            button.setChecked(False)
        self.dates = []
        self.legacy_text = ""
        self.start_edit.setTime(QTime(*self.DEFAULT_START))
        self.end_edit.setTime(QTime(*self.DEFAULT_END))
        self.set_invalid(False)
        self._changed()

    def _changed(self, *args):
        self.dates_label.setText(format_dates(self.dates) if self.dates else "No specific dates")
        text = self.display_text()
        self.preview_label.setText(f"Schedule: {text}" if text else "Schedule: pick the days or dates above")
        self.legacy_label.setText(f'Old schedule: "{self.legacy_text}". Pick the days and time to replace it.')
        self.legacy_label.setVisible(bool(self.legacy_text) and not text)
        if self.invalid and text:
            self.set_invalid(False)

    def set_invalid(self, flag):
        self.invalid = bool(flag)
        self.setStyleSheet(schedule_box_qss(self.invalid))

    def apply_theme(self):
        p = palette()
        self.setStyleSheet(schedule_box_qss(self.invalid))
        for label in self._muted_labels:
            label.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        self.dates_label.setStyleSheet(f"color: {p['text']}; background: transparent;")
        self.preview_label.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        for button in self.day_buttons.values():
            button.setStyleSheet(day_toggle_qss())
        for edit in (self.start_edit, self.end_edit):
            edit.setStyleSheet(time_edit_qss())
        for link in self._links:
            link.setStyleSheet(link_button_qss())
        style_button(self.calendar_button, "outline")


# =============================================================================
#  CLICK-TO-VIEW DOCTOR DETAILS DIALOG
# =============================================================================
class DoctorDetailsDialog(QDialog):
    AVATAR_SIZE = 92

    def __init__(self, doctor, main_window, parent=None):
        super().__init__(parent)
        self.doctor = doctor
        self.main_window = main_window
        self.setWindowTitle(f"{APP_NAME} - {doctor.get('name') or 'Doctor Details'}")
        self.setMinimumWidth(440)
        self.setMaximumWidth(540)
        self.init_ui()

    def _make_avatar(self):
        size = self.AVATAR_SIZE
        avatar = QLabel()
        avatar.setFixedSize(size, size)
        avatar.setAlignment(Qt.AlignCenter)

        photo = None
        image_path = self.doctor.get("image_path")
        if image_path and os.path.exists(image_path):
            photo = circular_pixmap(image_path, size)

        if photo is not None:
            avatar.setPixmap(photo)
        else:
            words = [w for w in (self.doctor.get("name") or "").replace("Dr.", "").split() if w]
            initials = "".join(w[0] for w in words[:2]).upper() or "?"
            avatar.setText(initials)
            avatar.setFont(QFont(FONT_FAMILY, 26, QFont.Bold))
            avatar.setStyleSheet(
                f"background-color: {TEAL}; color: #ffffff; border-radius: {size // 2}px;"
            )
        return avatar

    def init_ui(self):
        p = palette()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)

        card = QFrame()
        card.setObjectName("card")
        card.setStyleSheet(card_qss())
        apply_card_shadow(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(14)

        top_row = QHBoxLayout()
        top_row.setSpacing(16)
        top_row.addWidget(self._make_avatar(), alignment=Qt.AlignTop)

        title_col = QVBoxLayout()
        title_col.setSpacing(6)
        name_lbl = make_label(self.doctor.get("name") or "N/A", 18, True, p["heading"])
        name_lbl.setWordWrap(True)
        title_col.addWidget(name_lbl)

        specialty = self.doctor.get("specialty")
        if specialty:
            pill = QLabel(specialty)
            pill.setTextFormat(Qt.PlainText)
            pill.setFont(QFont(FONT_FAMILY, 9, QFont.Bold))
            pill.setStyleSheet(pill_qss())
            pill.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            title_col.addWidget(pill)

        title_col.addStretch(1)
        top_row.addLayout(title_col, 1)
        layout.addLayout(top_row)

        info_box = QFrame()
        info_box.setStyleSheet(
            f"QFrame {{ background-color: {p['card_tint']}; border: 1px solid {p['border']}; border-radius: 12px; }}"
        )
        info_layout = QVBoxLayout(info_box)
        info_layout.setContentsMargins(14, 12, 14, 12)
        info_layout.setSpacing(8)

        for caption, value in doctor_info_rows(self.doctor):
            row_lbl = QLabel(f"<b>{caption}:</b> {html.escape(str(value))}")
            row_lbl.setTextFormat(Qt.RichText)
            row_lbl.setFont(QFont(FONT_FAMILY, 10))
            row_lbl.setStyleSheet(f"color: {p['text']}; background: transparent;")
            row_lbl.setWordWrap(True)
            row_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            info_layout.addWidget(row_lbl)

        layout.addWidget(info_box)

        self.status = StatusLabel()
        layout.addWidget(self.status)

        util_row = QHBoxLayout()
        util_row.setSpacing(10)

        copy_btn = make_button("Copy Contact", "teal", height=38, size=10)
        copy_btn.setToolTip("Copy contact details to clipboard")
        copy_btn.clicked.connect(self._copy_contact)
        util_row.addWidget(copy_btn)

        close_btn = make_button("Close", "outline", width=110, height=38, size=10)
        close_btn.clicked.connect(self.accept)
        util_row.addWidget(close_btn)
        layout.addLayout(util_row)

        if self.main_window.is_admin():  # only admins can change or remove doctors
            manage_row = QHBoxLayout()
            manage_row.setSpacing(10)

            edit_btn = make_button("Edit Doctor", "primary", height=40, size=10)
            edit_btn.clicked.connect(self._handle_edit)
            manage_row.addWidget(edit_btn)

            delete_btn = make_button("Delete", "accent", width=110, height=40, size=10)
            delete_btn.clicked.connect(self._handle_delete)
            manage_row.addWidget(delete_btn)
            layout.addLayout(manage_row)

        outer.addWidget(card)

    def _copy_contact(self):
        contact = contact_summary(self.doctor)
        if not contact:
            self.status.show_error("No contact details available to copy.")
            return
        QApplication.clipboard().setText(contact)
        self.status.show_success("Contact details copied to clipboard.")

    def _handle_edit(self):
        doc_id = self.doctor.get("id")
        self.accept()
        if doc_id is not None:
            self.main_window.edit_doctor(doc_id)

    def _handle_delete(self):
        doc_id = self.doctor.get("id")
        self.accept()
        if doc_id is not None:
            self.main_window.delete_doctor(doc_id)


# =============================================================================
#  HEADER AND FOOTER
# =============================================================================
class HeaderBar(QFrame):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self.logged_in = False
        self.setObjectName("headerBar")
        self.setFixedHeight(76)
        self.setStyleSheet(header_qss())

        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 24, 0)
        layout.setSpacing(10)

        logo = QLabel()
        logo.setPixmap(make_logo_pixmap(48))
        logo.setFixedSize(48, 48)
        layout.addWidget(logo, 0, Qt.AlignVCenter)

        title = QLabel(APP_NAME)
        title.setObjectName("brandTitle")
        title.setFont(QFont(FONT_FAMILY, 18, QFont.Bold))
        title.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        tagline = QLabel(APP_TAGLINE)
        tagline.setObjectName("brandTagline")
        tagline.setFont(QFont(FONT_FAMILY, 9))
        tagline.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        text_column = QVBoxLayout()
        text_column.setSpacing(0)
        text_column.addStretch(1)
        text_column.addWidget(title)
        text_column.addWidget(tagline)
        text_column.addStretch(1)
        layout.addLayout(text_column)
        layout.addSpacing(14)

        self.back_button = self._nav_button("← Back", "Go back to the previous screen", self.main_window.go_back)
        layout.addWidget(self.back_button, 0, Qt.AlignVCenter)
        layout.addStretch(1)

        self.user_chip = QLabel("")
        self.user_chip.setObjectName("userChip")
        self.user_chip.setFont(QFont(FONT_FAMILY, 10, QFont.Bold))
        self.user_chip.setFixedHeight(30)
        self.user_chip.setMaximumWidth(240)
        layout.addWidget(self.user_chip, 0, Qt.AlignVCenter)

        self.theme_button = self._nav_button("", "Switch between Light and Dark theme",
                                             self.main_window.toggle_theme, size=9)
        self.home_button = self._nav_button("Home", "Go to the home page", self.main_window.show_home_page)
        self.admin_button = self._nav_button("Admin", "Approve doctor requests and manage users",
                                             self.main_window.show_admin_page)
        self.logout_button = self._nav_button("Log out", "Sign out of your account", self.main_window.logout)
        for button in (self.theme_button, self.home_button, self.admin_button, self.logout_button):
            layout.addWidget(button, 0, Qt.AlignVCenter)
        self.update_theme_button_label()
        self.set_user(None)

    @staticmethod
    def _nav_button(text, tooltip, slot, size=10):
        button = QPushButton(text)
        button.setObjectName("navBtn")
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.TabFocus)
        button.setFont(QFont(FONT_FAMILY, size, QFont.Bold))
        button.setFixedHeight(32)
        button.setToolTip(tooltip)
        button.clicked.connect(slot)
        return button

    def update_theme_button_label(self):
        self.theme_button.setText("Light Mode" if CURRENT_THEME == "dark" else "Dark Mode")

    def apply_theme(self):
        self.setStyleSheet(header_qss())
        self.update_theme_button_label()

    def set_user(self, user):
        self.logged_in = user is not None
        is_admin = self.logged_in and user.get("role") == "admin"
        if self.logged_in:
            self.user_chip.setText(user["full_name"] + ("  ·  Admin" if is_admin else ""))
            self.user_chip.setToolTip(user["email"])
        self.user_chip.setVisible(self.logged_in)
        self.home_button.setVisible(self.logged_in)
        self.logout_button.setVisible(self.logged_in)
        self.admin_button.setVisible(is_admin)
        if not self.logged_in:
            self.set_active(None)
            self.set_back_visible(False)

    def set_back_visible(self, visible):
        self.back_button.setVisible(bool(visible) and self.logged_in)

    def set_pending_count(self, count):
        self.admin_button.setText(f"Admin ({count})" if count else "Admin")
        self.admin_button.setToolTip(
            f"{count} doctor request{'s' if count != 1 else ''} waiting for approval" if count
            else "Approve doctor requests and manage users")

    def set_active(self, name):
        for button, key in ((self.home_button, "home"), (self.admin_button, "admin")):
            button.setProperty("active", key == name)
            button.style().unpolish(button)
            button.style().polish(button)

    def set_home_active(self, active):
        self.set_active("home" if active else None)


class FooterBar(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("footerBar")
        self.setFixedHeight(38)
        self.setStyleSheet(footer_qss())

        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 0, 24, 0)
        layout.setSpacing(8)

        mini_logo = QLabel()
        mini_logo.setPixmap(make_logo_pixmap(18))
        mini_logo.setFixedSize(18, 18)
        layout.addWidget(mini_logo)

        copyright_label = QLabel(f"© {datetime.date.today().year} {APP_NAME}")
        copyright_label.setFont(QFont(FONT_FAMILY, 9, QFont.Bold))
        layout.addWidget(copyright_label)

        layout.addStretch(1)
        school_label = QLabel(SCHOOL_NAME)
        school_label.setFont(QFont(FONT_FAMILY, 9))
        layout.addWidget(school_label)
        layout.addStretch(1)

        version_label = QLabel(f"v{APP_VERSION}  ·  Python · PyQt5 · SQLite")
        version_label.setFont(QFont(FONT_FAMILY, 9))
        layout.addWidget(version_label)

    def apply_theme(self):
        self.setStyleSheet(footer_qss())


# =============================================================================
#  PAGES
# =============================================================================
class HomePage(QWidget):
    DEFAULT_GREETING = "Welcome to SeekDoctor"
    DEFAULT_SUBTITLE = "Find trusted doctors by specialty or hospital, or manage your directory."

    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_window = parent
        self.init_ui()

    def init_ui(self):
        p = palette()
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }"
            "QWidget#homeInner { background: transparent; }"
        )

        inner = QWidget()
        inner.setObjectName("homeInner")
        outer = QVBoxLayout(inner)
        outer.setContentsMargins(28, 22, 28, 24)
        outer.setSpacing(16)

        container = QWidget()
        container.setMaximumWidth(780)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        self.hero_card = QFrame()
        self.hero_card.setObjectName("card")
        self.hero_card.setStyleSheet(card_qss())
        apply_card_shadow(self.hero_card)
        hero_layout = QVBoxLayout(self.hero_card)
        hero_layout.setContentsMargins(32, 26, 32, 26)
        hero_layout.setSpacing(10)

        badge_row = QHBoxLayout()
        badge_row.addStretch(1)
        hero_logo = QLabel()
        hero_logo.setPixmap(make_logo_pixmap(64))
        hero_logo.setFixedSize(64, 64)
        badge_row.addWidget(hero_logo)
        badge_row.addStretch(1)
        hero_layout.addLayout(badge_row)

        self.greeting_label = make_label(self.DEFAULT_GREETING, 22, True, p["heading"], center=True)
        self.subtitle_label = make_label(self.DEFAULT_SUBTITLE, 10, False, p["muted"], center=True)
        hero_layout.addWidget(self.greeting_label)
        hero_layout.addWidget(self.subtitle_label)
        hero_layout.addSpacing(6)

        cta_row = QHBoxLayout()
        cta_row.setSpacing(12)

        find_btn = make_button("Find a Doctor", "primary", height=46, size=12)
        find_btn.setToolTip("Search doctors by specialty or hospital")
        find_btn.clicked.connect(self.main_window.show_landing_page)
        cta_row.addWidget(find_btn)

        self.add_btn = make_button("Add Doctor", "accent", height=46, size=12)
        self.add_btn.setToolTip("Add a new doctor record")
        self.add_btn.clicked.connect(self.main_window.show_add_doctor_page)
        cta_row.addWidget(self.add_btn)

        all_btn = make_button("All Doctors", "outline", height=46, size=12)
        all_btn.setToolTip("View every doctor in the directory")
        all_btn.clicked.connect(lambda: self.main_window.perform_search("", ""))
        cta_row.addWidget(all_btn)

        self.admin_btn = make_button("Admin Panel", "teal", height=46, size=12)
        self.admin_btn.setToolTip("Approve doctor requests and manage users")
        self.admin_btn.clicked.connect(self.main_window.show_admin_page)
        cta_row.addWidget(self.admin_btn)

        self.requests_btn = make_button("My Requests", "teal", height=46, size=12)
        self.requests_btn.setToolTip("See the doctors you asked to add and whether they were approved")
        self.requests_btn.clicked.connect(self.main_window.show_my_requests_page)
        cta_row.addWidget(self.requests_btn)

        hero_layout.addLayout(cta_row)
        layout.addWidget(self.hero_card)

        # yellow notice: pending requests waiting for the admin (or for this user)
        self.notice_frame = QFrame()
        self.notice_frame.setObjectName("noticeBar")
        notice_layout = QHBoxLayout(self.notice_frame)
        notice_layout.setContentsMargins(16, 10, 12, 10)
        notice_layout.setSpacing(10)
        self.notice_label = QLabel("")
        self.notice_label.setTextFormat(Qt.PlainText)
        self.notice_label.setWordWrap(True)
        self.notice_label.setFont(QFont(FONT_FAMILY, 10, QFont.Bold))
        notice_layout.addWidget(self.notice_label, 1)
        self.notice_button = make_button("Review now", "primary", width=150, height=34, size=10)
        self.notice_button.clicked.connect(self._open_notice)
        notice_layout.addWidget(self.notice_button)
        self.notice_frame.setVisible(False)
        self._style_notice()
        layout.addWidget(self.notice_frame)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(14)

        doc_color = "#5eead4" if CURRENT_THEME == "dark" else TEAL_DARK
        spec_color = "#93c5fd" if CURRENT_THEME == "dark" else NAVY
        hosp_color = "#f472b6" if CURRENT_THEME == "dark" else MAGENTA

        self.doctors_stat_value, self.doctors_card = self._make_stat_card("0", "Doctors in Directory", doc_color)
        self.specialties_stat_value, self.specialties_card = self._make_stat_card("0", "Specialties", spec_color)
        self.hospitals_stat_value, self.hospitals_card = self._make_stat_card("0", "Hospitals", hosp_color)

        stats_row.addWidget(self.doctors_card)
        stats_row.addWidget(self.specialties_card)
        stats_row.addWidget(self.hospitals_card)
        layout.addLayout(stats_row)

        self.shortcuts_card = QFrame()
        self.shortcuts_card.setObjectName("card")
        self.shortcuts_card.setStyleSheet(card_qss())
        apply_card_shadow(self.shortcuts_card)
        shortcuts_layout = QVBoxLayout(self.shortcuts_card)
        shortcuts_layout.setContentsMargins(24, 18, 24, 20)
        shortcuts_layout.setSpacing(8)

        self.shortcuts_title = make_label("Quick Specialty Search", 13, True, p["heading"])
        self.shortcuts_sub = make_label("Click a saved specialty below to view matching doctors immediately.", 9, False, p["muted"])
        shortcuts_layout.addWidget(self.shortcuts_title)
        shortcuts_layout.addWidget(self.shortcuts_sub)

        self.shortcuts_grid = QGridLayout()
        self.shortcuts_grid.setContentsMargins(0, 4, 0, 0)
        self.shortcuts_grid.setHorizontalSpacing(8)
        self.shortcuts_grid.setVerticalSpacing(8)
        shortcuts_layout.addLayout(self.shortcuts_grid)

        layout.addWidget(self.shortcuts_card)

        self.recent_card = QFrame()
        self.recent_card.setObjectName("card")
        self.recent_card.setStyleSheet(card_qss())
        apply_card_shadow(self.recent_card)
        recent_layout = QVBoxLayout(self.recent_card)
        recent_layout.setContentsMargins(24, 18, 24, 20)
        recent_layout.setSpacing(8)

        recent_header = QHBoxLayout()
        self.recent_title = make_label("Recently Added Doctors", 13, True, p["heading"])
        recent_header.addWidget(self.recent_title)
        recent_header.addStretch(1)
        self.view_all_link = make_link_button("View all")
        self.view_all_link.clicked.connect(lambda: self.main_window.perform_search("", ""))
        recent_header.addWidget(self.view_all_link)
        recent_layout.addLayout(recent_header)

        self.recent_container = QWidget()
        self.recent_layout = QVBoxLayout(self.recent_container)
        self.recent_layout.setContentsMargins(0, 2, 0, 0)
        self.recent_layout.setSpacing(8)
        recent_layout.addWidget(self.recent_container)

        layout.addWidget(self.recent_card)

        centered_holder = QHBoxLayout()
        centered_holder.addStretch(1)
        centered_holder.addWidget(container, 1)
        centered_holder.addStretch(1)
        outer.addLayout(centered_holder)
        outer.addStretch(1)

        scroll.setWidget(inner)
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.addWidget(scroll)

    @staticmethod
    def _make_stat_card(value_text, caption_text, value_color):
        p = palette()
        card = QFrame()
        card.setObjectName("statCard")
        card.setStyleSheet(stat_card_qss())
        apply_card_shadow(card, blur=14, y_offset=3, alpha=p["shadow_alpha"])
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(4)

        value_label = make_label(value_text, 22, True, value_color, center=True)
        caption_label = make_label(caption_text, 9, True, p["muted"], center=True)
        card_layout.addWidget(value_label)
        card_layout.addWidget(caption_label)
        return value_label, card

    def _clear_layout(self, layout):
        clear_layout(layout)

    def _make_recent_row(self, doctor):
        p = palette()
        row = QFrame()
        row.setObjectName("recentRow")
        row.setStyleSheet(recent_row_qss())
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(14, 10, 14, 10)
        row_layout.setSpacing(12)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        name_lbl = make_label(doctor.get("name") or "N/A", 11, True, p["heading"])
        hospital = doctor.get("hospital") or "Hospital not specified"
        specialty = doctor.get("specialty") or "General"
        sub_lbl = make_label(f"{specialty}  ·  {hospital}", 9, False, p["muted"])
        info_col.addWidget(name_lbl)
        info_col.addWidget(sub_lbl)
        row_layout.addLayout(info_col, 1)

        if self.main_window.is_admin():
            edit_btn = make_button("Edit", "outline", width=72, height=30, size=9)
            edit_btn.clicked.connect(lambda checked=False, d_id=doctor["id"]: self.main_window.edit_doctor(d_id))
            row_layout.addWidget(edit_btn)
        else:
            details_btn = make_button("Details", "outline", width=80, height=30, size=9)
            details_btn.clicked.connect(lambda checked=False, d=doctor: self.main_window.open_doctor_details(d))
            row_layout.addWidget(details_btn)
        return row

    def _style_notice(self):
        p = palette()
        self.notice_frame.setStyleSheet(
            f"QFrame#noticeBar {{ background-color: {p['warn_bg']}; border: 1px solid {GOLD}; border-radius: 12px; }}"
        )
        self.notice_label.setStyleSheet(f"color: {p['warn_fg']}; background: transparent;")

    def _open_notice(self):
        if self.main_window.is_admin():
            self.main_window.show_admin_page()
        else:
            self.main_window.show_my_requests_page()

    def _update_notice(self):
        user = self.main_window.current_user
        db = self.main_window.db_manager
        text = ""
        if user and user.get("role") == "admin":
            pending = db.count_pending()
            if pending:
                text = f"{pending} doctor request{'s are' if pending != 1 else ' is'} waiting for your approval."
                self.notice_button.setText("Review now")
        elif user:
            pending = sum(1 for d in db.get_user_requests(user["id"]) if d["status"] == STATUS_PENDING)
            if pending:
                text = f"You have {pending} doctor request{'s' if pending != 1 else ''} waiting for admin approval."
                self.notice_button.setText("View requests")
        self.notice_label.setText(text)
        self.notice_frame.setVisible(bool(text))

    def apply_theme(self):
        p = palette()
        for c in (self.hero_card, self.shortcuts_card, self.recent_card):
            c.setStyleSheet(card_qss())
            apply_card_shadow(c)
        for c in (self.doctors_card, self.specialties_card, self.hospitals_card):
            c.setStyleSheet(stat_card_qss())
            apply_card_shadow(c, blur=14, y_offset=3, alpha=p["shadow_alpha"])

        doc_color = "#5eead4" if CURRENT_THEME == "dark" else TEAL_DARK
        spec_color = "#93c5fd" if CURRENT_THEME == "dark" else NAVY
        hosp_color = "#f472b6" if CURRENT_THEME == "dark" else MAGENTA
        self.doctors_stat_value.setStyleSheet(f"color: {doc_color}; background: transparent;")
        self.specialties_stat_value.setStyleSheet(f"color: {spec_color}; background: transparent;")
        self.hospitals_stat_value.setStyleSheet(f"color: {hosp_color}; background: transparent;")

        for lbl in (self.greeting_label, self.shortcuts_title, self.recent_title):
            lbl.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        for lbl in (self.subtitle_label, self.shortcuts_sub):
            lbl.setStyleSheet(f"color: {p['muted']}; background: transparent;")

        for btn in self.findChildren(QPushButton):
            kind = btn.property("btnKind")
            if kind in button_styles():
                style_button(btn, kind)

        self._style_notice()
        self.refresh()

    def set_user(self, user):
        if user and user.get("full_name", "").strip():
            first_name = user["full_name"].split()[0]
            self.greeting_label.setText(f"Hi, {first_name}!")
            self.subtitle_label.setText(f"{APP_TAGLINE} — manage doctors or jump straight into search.")
        else:
            self.greeting_label.setText(self.DEFAULT_GREETING)
            self.subtitle_label.setText(self.DEFAULT_SUBTITLE)
        is_admin = bool(user) and user.get("role") == "admin"
        self.add_btn.setText("Add Doctor" if is_admin else "Request a Doctor")
        self.add_btn.setToolTip("Add a new doctor record" if is_admin
                                else "Ask an admin to add a doctor to the directory")
        self.admin_btn.setVisible(is_admin)
        self.requests_btn.setVisible(bool(user) and not is_admin)

    def refresh(self):
        p = palette()
        db = self.main_window.db_manager
        total_doctors = db.count_doctors()
        specialties = db.get_distinct_counts("specialty")
        hospitals = db.get_distinct_counts("hospital")

        self.doctors_stat_value.setText(str(total_doctors))
        self.specialties_stat_value.setText(str(len(specialties)))
        self.hospitals_stat_value.setText(str(len(hospitals)))
        self._update_notice()

        self._clear_layout(self.shortcuts_grid)
        if not specialties:
            self.shortcuts_grid.addWidget(
                make_label("No specialties saved yet. Add a doctor to create quick shortcuts.", 9, False, p["muted"]),
                0, 0
            )
        else:
            cols = 3
            for idx, (spec_name, count) in enumerate(specialties[:6]):
                btn = QPushButton(f"{spec_name} ({count})")
                btn.setCursor(Qt.PointingHandCursor)
                btn.setFocusPolicy(Qt.TabFocus)
                btn.setFont(QFont(FONT_FAMILY, 9, QFont.Bold))
                btn.setFixedHeight(32)
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {p["chip_bg"]};
                        color: {p["chip_fg"]};
                        border: 1px solid {p["border"]};
                        border-radius: 14px;
                        padding: 0 12px;
                        outline: none;
                    }}
                    QPushButton:hover {{
                        background-color: {TEAL};
                        color: #ffffff;
                    }}
                    QPushButton:focus {{
                        border: 2px solid {GOLD};
                    }}
                """)
                btn.clicked.connect(lambda checked=False, s=spec_name: self.main_window.perform_search(s, ""))
                self.shortcuts_grid.addWidget(btn, idx // cols, idx % cols)

        self._clear_layout(self.recent_layout)
        recent = db.get_recent_doctors(limit=4)
        if not recent:
            self.recent_layout.addWidget(
                make_label("No doctors added yet. Click \"Add Doctor\" above to save your first entry.", 9, False, p["muted"])
            )
        else:
            for doc in recent:
                self.recent_layout.addWidget(self._make_recent_row(doc))


# --- Landing/Search Page ---
class LandingPage(QWidget):
    DEFAULT_SUBTITLE = "Search by medical specialty, hospital, or both."

    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_window = parent
        self.init_ui()

    def init_ui(self):
        p = palette()
        self.card, layout = make_card(440)
        self.title_lbl = make_label("Find a Doctor", 22, True, p["heading"], center=True)
        layout.addWidget(self.title_lbl)
        self.subtitle_label = make_label(self.DEFAULT_SUBTITLE, 10, False, p["muted"], center=True)
        layout.addWidget(self.subtitle_label)
        layout.addSpacing(6)

        self.specialty_input = add_field(layout, "Specialty", "Type, or click the arrow to pick one")
        self.hospital_input = add_field(layout, "Hospital", "Type, or click the arrow to pick one")
        self.specialty_input.returnPressed.connect(self.search_doctors)
        self.hospital_input.returnPressed.connect(self.search_doctors)

        search_button = make_button("Search", "primary", height=46, size=13)
        search_button.setToolTip("Find doctors that match the boxes above")
        search_button.clicked.connect(self.search_doctors)
        layout.addWidget(search_button)

        show_all_button = make_button("Show all doctors", "outline", height=42, size=11)
        show_all_button.setToolTip("List every doctor in the directory")
        show_all_button.clicked.connect(self.show_all_doctors)
        layout.addWidget(show_all_button)

        self.add_doctor_button = make_button("Add doctor", "accent", height=46, size=13)
        self.add_doctor_button.setToolTip("Save a new doctor in the directory")
        self.add_doctor_button.clicked.connect(self.navigate_to_add_doctor)
        layout.addWidget(self.add_doctor_button)

        back_button = make_button("← Back", "outline", height=40, size=11)
        back_button.setToolTip("Go back to the previous screen")
        back_button.clicked.connect(self.main_window.go_back)
        layout.addWidget(back_button)

        self.stats_label = make_label("", 9, False, p["muted"], center=True)
        layout.addWidget(self.stats_label)

        place_card(self, self.card)

    def apply_theme(self):
        p = palette()
        self.card.setStyleSheet(card_qss())
        apply_card_shadow(self.card)
        self.title_lbl.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        self.subtitle_label.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        self.stats_label.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        for lbl in self.findChildren(QLabel):
            if lbl.property("role") == "fieldCaption":
                lbl.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        for field in (self.specialty_input, self.hospital_input):
            field.setStyleSheet(input_error_qss() if field.property("invalid") else input_qss())
        for btn in self.findChildren(QPushButton):
            kind = btn.property("btnKind")
            if kind in button_styles():
                style_button(btn, kind)
        self.refresh()

    def set_user(self, user):
        if user and user.get("full_name", "").strip():
            first_name = user["full_name"].split()[0]
            self.subtitle_label.setText(f"Hi, {first_name}! Search by specialty, hospital, or both.")
        else:
            self.subtitle_label.setText(self.DEFAULT_SUBTITLE)
        is_admin = bool(user) and user.get("role") == "admin"
        self.add_doctor_button.setText("Add doctor" if is_admin else "Request a doctor")
        self.add_doctor_button.setToolTip("Save a new doctor in the directory" if is_admin
                                          else "Ask an admin to add a doctor to the directory")

    def refresh(self):
        db = self.main_window.db_manager
        set_options(self.specialty_input, db.get_distinct_counts("specialty"), "specialties")
        set_options(self.hospital_input, db.get_distinct_counts("hospital"), "hospitals")
        total = db.count_doctors()
        if total == 0:
            self.stats_label.setText("No doctors in the directory yet.")
        else:
            self.stats_label.setText(f"{total} doctor{'s' if total != 1 else ''} in the directory.")

    def search_doctors(self):
        specialty = self.specialty_input.text().strip()
        hospital = self.hospital_input.text().strip()
        self.main_window.perform_search(specialty, hospital)

    def show_all_doctors(self):
        self.specialty_input.clear()
        self.hospital_input.clear()
        self.main_window.perform_search("", "")

    def navigate_to_add_doctor(self):
        self.main_window.show_add_doctor_page()


# --- Search Results Page (Responsive Grid + Quick-Filter Chips + Live Filter + Details Modal) ---
class SearchResultsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_window = parent
        self._all_doctors = []
        self._filtered_doctors = []
        self._active_chip = "ALL"
        self._keyword = ""
        self._last_cols = 0
        self.init_ui()

    def init_ui(self):
        p = palette()
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 18, 28, 14)
        main_layout.setSpacing(10)

        top_row = QHBoxLayout()
        self.page_title = make_label("Search Results", 20, True, p["heading"])
        top_row.addWidget(self.page_title)
        top_row.addSpacing(12)
        self.count_label = make_label("", 10, False, p["muted"])
        top_row.addWidget(self.count_label)
        top_row.addStretch(1)

        self.add_btn = make_button("+ Add Doctor", "accent", width=160, height=36, size=10)
        self.add_btn.clicked.connect(self.main_window.show_add_doctor_page)
        top_row.addWidget(self.add_btn)

        back_button = make_button("Back to search", "outline", width=150, height=36, size=10)
        back_button.clicked.connect(self.main_window.show_landing_page)
        top_row.addWidget(back_button)
        main_layout.addLayout(top_row)

        # Summary + Live Keyword Filter row
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(12)
        self.summary_label = make_label("", 10, False, p["muted"])
        filter_bar.addWidget(self.summary_label, 1)

        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("Filter displayed results by doctor name or hospital...")
        self.keyword_input.setClearButtonEnabled(True)
        self.keyword_input.setFixedWidth(320)
        self.keyword_input.setFixedHeight(34)
        self.keyword_input.setFont(QFont(FONT_FAMILY, 10))
        self.keyword_input.setStyleSheet(input_qss())
        self.keyword_input.textChanged.connect(self._on_keyword_changed)
        filter_bar.addWidget(self.keyword_input)
        main_layout.addLayout(filter_bar)

        self.chips_frame = QFrame()
        self.chips_frame.setStyleSheet(
            f"QFrame {{ background-color: {p['card']}; border: 1px solid {p['border']}; border-radius: 12px; }}"
        )
        chips_outer = QHBoxLayout(self.chips_frame)
        chips_outer.setContentsMargins(12, 8, 12, 8)
        chips_outer.setSpacing(8)
        self.filter_lbl = make_label("Quick Filter:", 9, True, p["heading"])
        chips_outer.addWidget(self.filter_lbl)

        self.chips_grid = QGridLayout()
        self.chips_grid.setContentsMargins(0, 0, 0, 0)
        self.chips_grid.setHorizontalSpacing(6)
        self.chips_grid.setVerticalSpacing(6)
        chips_outer.addLayout(self.chips_grid, 1)

        self.reset_filter_btn = make_link_button("Reset")
        self.reset_filter_btn.setVisible(False)
        self.reset_filter_btn.clicked.connect(self._reset_all_filters)
        chips_outer.addWidget(self.reset_filter_btn)

        self.chips_frame.setVisible(False)
        main_layout.addWidget(self.chips_frame)

        self.status = StatusLabel()
        main_layout.addWidget(self.status)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        self.results_container = QWidget()
        self.results_grid = QGridLayout(self.results_container)
        self.results_grid.setContentsMargins(0, 2, 6, 8)
        self.results_grid.setHorizontalSpacing(14)
        self.results_grid.setVerticalSpacing(14)
        self.scroll_area.setWidget(self.results_container)
        main_layout.addWidget(self.scroll_area, 1)

    def apply_theme(self):
        p = palette()
        self.page_title.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        self.count_label.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        self.summary_label.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        self.filter_lbl.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        self.keyword_input.setStyleSheet(input_qss())
        self.chips_frame.setStyleSheet(
            f"QFrame {{ background-color: {p['card']}; border: 1px solid {p['border']}; border-radius: 12px; }}"
        )
        self.status.refresh_theme()
        for btn in self.findChildren(QPushButton):
            kind = btn.property("btnKind")
            if kind in button_styles():
                style_button(btn, kind)
        self._rebuild_chips()
        self._render_grid(self._filtered_doctors, self._compute_columns())

    @staticmethod
    def describe_search(specialty, hospital):
        parts = []
        if specialty:
            parts.append(f'Specialty: "{specialty}"')
        if hospital:
            parts.append(f'Hospital: "{hospital}"')
        return "  ·  ".join(parts) if parts else "Showing all doctors"

    def open_doctor_details(self, doctor):
        latest = self.main_window.db_manager.get_doctor_by_id(doctor.get("id")) or doctor
        dialog = DoctorDetailsDialog(latest, self.main_window, self)
        dialog.exec_()
        dialog.deleteLater()

    def _compute_columns(self):
        viewport_w = self.scroll_area.viewport().width() if self.scroll_area else self.width()
        if viewport_w >= 1120:
            return 3
        if viewport_w >= 720:
            return 2
        return 1

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cols = self._compute_columns()
        if cols != self._last_cols and self._filtered_doctors:
            self._render_grid(self._filtered_doctors, cols)

    def _clear_layout(self, layout):
        clear_layout(layout)

    def _rebuild_chips(self):
        p = palette()
        self._clear_layout(self.chips_grid)
        if len(self._all_doctors) <= 1:
            self.chips_frame.setVisible(False)
            return

        seen = {}
        for doc in self._all_doctors:
            spec = (doc.get("specialty") or "").strip()
            if spec:
                key = spec.lower()
                if key not in seen:
                    seen[key] = [spec, 0]
                seen[key][1] += 1

        if len(seen) <= 1:
            self.chips_frame.setVisible(False)
            return

        self.chips_frame.setVisible(True)
        chip_specs = [("ALL", f"All ({len(self._all_doctors)})")] + [
            (key, f"{label} ({cnt})") for key, (label, cnt) in seen.items()
        ]

        max_per_row = 5
        for idx, (chip_key, text) in enumerate(chip_specs):
            is_selected = (self._active_chip == chip_key)
            btn = QPushButton(text)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.TabFocus)
            btn.setFont(QFont(FONT_FAMILY, 9, QFont.Bold))
            btn.setFixedHeight(28)
            if is_selected:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {GOLD};
                        color: {NAVY};
                        border: 1px solid {GOLD};
                        border-radius: 12px;
                        padding: 0 12px;
                        outline: none;
                    }}
                    QPushButton:focus {{ border: 2px solid {TEAL}; }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {p["chip_bg"]};
                        color: {p["chip_fg"]};
                        border: 1px solid {p["border"]};
                        border-radius: 12px;
                        padding: 0 12px;
                        outline: none;
                    }}
                    QPushButton:hover {{
                        background-color: {TEAL};
                        color: #ffffff;
                    }}
                    QPushButton:focus {{ border: 2px solid {GOLD}; }}
                """)
            btn.clicked.connect(lambda checked=False, k=chip_key: self._apply_chip_filter(k))
            self.chips_grid.addWidget(btn, idx // max_per_row, idx % max_per_row)

        has_any_subfilter = (self._active_chip != "ALL") or bool(self._keyword)
        self.reset_filter_btn.setVisible(has_any_subfilter)

    def _matches_keyword(self, doctor, kw_lower):
        if not kw_lower:
            return True
        name = (doctor.get("name") or "").lower()
        hospital = (doctor.get("hospital") or "").lower()
        return (kw_lower in name) or (kw_lower in hospital)

    def _apply_filters(self):
        kw = self._keyword.strip().lower()
        result = []
        for d in self._all_doctors:
            if self._active_chip != "ALL":
                if (d.get("specialty") or "").strip().lower() != self._active_chip:
                    continue
            if not self._matches_keyword(d, kw):
                continue
            result.append(d)
        self._filtered_doctors = result
        self._rebuild_chips()
        self._render_grid(self._filtered_doctors, self._compute_columns())

    def _apply_chip_filter(self, chip_key):
        self._active_chip = chip_key
        self._apply_filters()

    def _on_keyword_changed(self, text):
        self._keyword = text or ""
        self._apply_filters()

    def _reset_all_filters(self):
        self._active_chip = "ALL"
        self._keyword = ""
        self.keyword_input.blockSignals(True)
        self.keyword_input.clear()
        self.keyword_input.blockSignals(False)
        self._apply_filters()

    def display_results(self, doctors, specialty="", hospital=""):
        self.status.clear_status()
        self.add_btn.setText("+ Add Doctor" if self.main_window.is_admin() else "+ Request Doctor")
        self.summary_label.setText(self.describe_search(specialty, hospital))
        self._all_doctors = list(doctors)
        self._active_chip = "ALL"
        self._keyword = ""
        self.keyword_input.blockSignals(True)
        self.keyword_input.clear()
        self.keyword_input.blockSignals(False)
        self.keyword_input.setEnabled(bool(self._all_doctors))

        self._apply_filters()

    def _render_grid(self, doctors, cols):
        self._last_cols = cols
        self._clear_layout(self.results_grid)

        if not doctors:
            self.count_label.setText("No results")
            has_subfilter = (self._active_chip != "ALL") or bool(self._keyword.strip())
            has_filters = bool(self.summary_label.text() != "Showing all doctors" or has_subfilter)
            self.results_grid.addWidget(self._create_empty_state(has_filters), 0, 0)
            return

        total = len(doctors)
        has_subfilter = (self._active_chip != "ALL") or bool(self._keyword.strip())
        suffix = f" (filtered from {len(self._all_doctors)})" if has_subfilter else ""
        self.count_label.setText(f"{total} doctor{'s' if total != 1 else ''} found{suffix}")

        for c in range(3):
            self.results_grid.setColumnStretch(c, 1 if c < cols else 0)

        for idx, doctor in enumerate(doctors):
            r = idx // cols
            c = idx % cols
            self.results_grid.addWidget(self.create_doctor_card(doctor), r, c)

        last_row = (len(doctors) - 1) // cols + 1
        self.results_grid.setRowStretch(last_row, 1)

    def _create_empty_state(self, has_filters):
        p = palette()
        card, layout = make_card(480)
        layout.setContentsMargins(32, 32, 32, 32)
        if has_filters:
            title = "No doctors found"
            message = ("Nothing matches your current search or filter. Try resetting filters "
                       "or searching with a shorter keyword.")
        else:
            title = "No doctors yet"
            message = "The directory is empty. Add the first doctor to get started."
        layout.addWidget(make_label(title, 16, True, p["heading"], center=True))
        layout.addWidget(make_label(message, 10, False, p["muted"], center=True))
        layout.addSpacing(6)

        has_subfilter = (self._active_chip != "ALL") or bool(self._keyword.strip())
        if has_subfilter:
            reset_btn = make_button("Reset filters", "teal", height=40)
            reset_btn.clicked.connect(self._reset_all_filters)
            layout.addWidget(reset_btn)

        add_button = make_button("Add a doctor" if self.main_window.is_admin() else "Request a doctor",
                                 "accent", height=42)
        add_button.clicked.connect(self.main_window.show_add_doctor_page)
        layout.addWidget(add_button)

        back_button = make_button("Back to search", "outline", height=42)
        back_button.clicked.connect(self.main_window.show_landing_page)
        layout.addWidget(back_button)

        holder = QWidget()
        holder_layout = QHBoxLayout(holder)
        holder_layout.setContentsMargins(0, 24, 0, 0)
        holder_layout.addStretch(1)
        holder_layout.addWidget(card)
        holder_layout.addStretch(1)
        return holder

    def _make_avatar(self, doctor, size=64):
        avatar = QLabel()
        avatar.setFixedSize(size, size)
        avatar.setAlignment(Qt.AlignCenter)

        photo = None
        image_path = doctor.get("image_path")
        if image_path and os.path.exists(image_path):
            photo = circular_pixmap(image_path, size)

        if photo is not None:
            avatar.setPixmap(photo)
        else:
            words = [w for w in (doctor.get("name") or "").replace("Dr.", "").split() if w]
            initials = "".join(w[0] for w in words[:2]).upper() or "?"
            avatar.setText(initials)
            avatar.setFont(QFont(FONT_FAMILY, 18, QFont.Bold))
            avatar.setStyleSheet(f"background-color: {TEAL}; color: #ffffff; border-radius: {size // 2}px;")
        return avatar

    def create_doctor_card(self, doctor):
        p = palette()
        card_widget = QFrame()
        card_widget.setObjectName("doctorCard")
        card_widget.setStyleSheet(doctor_card_qss())
        card_widget.setCursor(Qt.PointingHandCursor)
        card_widget.setToolTip("Click card to view full doctor details")
        apply_card_shadow(card_widget, blur=14, y_offset=3, alpha=p["shadow_alpha"])
        card_widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)

        original_mouse_press = card_widget.mousePressEvent

        def on_card_press(event, doc=doctor, orig=original_mouse_press):
            if event.button() == Qt.LeftButton and not isinstance(card_widget.childAt(event.pos()), QPushButton):
                QTimer.singleShot(0, lambda d=doc: self.open_doctor_details(d))
                return
            orig(event)

        card_widget.mousePressEvent = on_card_press

        outer = QVBoxLayout(card_widget)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        top_section = QHBoxLayout()
        top_section.setSpacing(12)
        top_section.addWidget(self._make_avatar(doctor, size=64), alignment=Qt.AlignTop)

        header_col = QVBoxLayout()
        header_col.setSpacing(4)
        name_lbl = make_label(doctor.get("name") or "N/A", 13, True, p["heading"])
        name_lbl.setWordWrap(True)
        header_col.addWidget(name_lbl)

        specialty = doctor.get("specialty")
        if specialty:
            pill = QLabel(specialty)
            pill.setTextFormat(Qt.PlainText)
            pill.setFont(QFont(FONT_FAMILY, 8, QFont.Bold))
            pill.setStyleSheet(pill_qss())
            pill.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            header_col.addWidget(pill)
        header_col.addStretch(1)
        top_section.addLayout(header_col, 1)
        outer.addLayout(top_section)

        for caption, value in doctor_info_rows(doctor):
            outer.addWidget(make_info_label(caption, value))

        outer.addStretch(1)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)

        details_button = make_button("Details", "teal", width=76, height=32, size=9)
        details_button.setToolTip("Open full profile dialog")
        details_button.clicked.connect(lambda checked=False, d=doctor: self.open_doctor_details(d))
        actions_row.addWidget(details_button)

        actions_row.addStretch(1)

        if self.main_window.is_admin():  # only admins can change or remove doctors
            edit_button = make_button("Edit", "outline", width=68, height=32, size=9)
            edit_button.setToolTip("Change this doctor's details")
            edit_button.clicked.connect(lambda checked=False, d=doctor["id"]: self.main_window.edit_doctor(d))
            actions_row.addWidget(edit_button)

            delete_button = make_button("Delete", "accent", width=72, height=32, size=9)
            delete_button.setToolTip("Remove this doctor from the directory")
            delete_button.clicked.connect(lambda checked=False, d=doctor["id"]: self.main_window.delete_doctor(d))
            actions_row.addWidget(delete_button)

        outer.addLayout(actions_row)
        return card_widget


# --- Add Doctor Page (admins add directly; regular users send a request for an admin to approve) ---
class AddDoctorPage(QWidget):
    PREVIEW_SIZE = 56

    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_window = parent
        self.image_path = ""
        self.current_doctor_id = None
        self.init_ui()

    def init_ui(self):
        p = palette()
        self.card, layout = make_card(560)
        layout.setSpacing(10)

        self.title_label = make_label("Add Doctor", 22, True, p["heading"], center=True)
        self.subtitle_label = make_label("Fill in the details below. Fields marked * are required.",
                                         10, False, p["muted"], center=True)
        layout.addWidget(self.title_label)
        layout.addWidget(self.subtitle_label)
        self.review_notice = make_notice_label("")
        self.review_notice.setVisible(False)
        layout.addWidget(self.review_notice)
        layout.addSpacing(4)

        self.name_input = add_field(layout, "Doctor's name", "e.g. Dr. Maria Santos", required=True)
        self.license_input = add_digits_field(
            layout, f"License No. (numbers only, up to {LICENSE_MAX_DIGITS} digits)",
            "e.g. 0123456", LICENSE_MAX_DIGITS, required=True)
        self.specialty_input = add_field(layout, "Specialty", "e.g. Cardiologist", required=True)
        self.hospital_input = add_field(layout, "Hospital", "e.g. City General Hospital", required=True)

        self.schedule_caption = make_label("Schedule *", 9, True, p["heading"])
        self.schedule_caption.setProperty("role", "fieldCaption")
        layout.addWidget(self.schedule_caption)
        self.schedule_input = ScheduleInput()
        layout.addWidget(self.schedule_input)

        self.contact_hint = make_label("Contact * - enter a phone number, an email, or both.", 9, False, p["muted"])
        self.contact_hint.setProperty("role", "muted")
        layout.addWidget(self.contact_hint)
        self.phone_input = add_phone_field(layout, "Phone number")
        self.email_input = add_field(layout, "Email", "e.g. dr.santos@example.com")
        self.contact_note = make_notice_label("")
        self.contact_note.setVisible(False)
        layout.addWidget(self.contact_note)

        self.form_fields = (self.name_input, self.license_input, self.specialty_input,
                            self.hospital_input, self.phone_input, self.email_input)
        for current, following in zip(self.form_fields, self.form_fields[1:]):
            current.returnPressed.connect(following.setFocus)
        self.email_input.returnPressed.connect(self.handle_add_update_doctor)
        # typing a phone number OR an email is enough, so typing in one clears the red border on both
        self.phone_input.textChanged.connect(lambda _text: _reset_invalid(self.email_input))
        self.email_input.textChanged.connect(lambda _text: _reset_invalid(self.phone_input))

        self.photo_caption = make_label("Photo (optional)", 9, True, p["heading"])
        layout.addWidget(self.photo_caption)
        image_row = QHBoxLayout()
        image_row.setSpacing(12)

        self.preview_label = QLabel()
        self.preview_label.setFixedSize(self.PREVIEW_SIZE, self.PREVIEW_SIZE)
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setFont(QFont(FONT_FAMILY, 8, QFont.Bold))
        image_row.addWidget(self.preview_label)

        image_info = QVBoxLayout()
        image_info.setSpacing(0)
        self.image_path_label = QLabel("No image selected.")
        self.image_path_label.setTextFormat(Qt.PlainText)
        self.image_path_label.setFont(QFont(FONT_FAMILY, 9))
        self.image_path_label.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        self.remove_image_button = make_link_button("Remove photo")
        self.remove_image_button.clicked.connect(self.remove_image)
        image_info.addStretch(1)
        image_info.addWidget(self.image_path_label)
        image_info.addWidget(self.remove_image_button, 0, Qt.AlignLeft)
        image_info.addStretch(1)
        image_row.addLayout(image_info, 1)

        upload_image_button = make_button("Upload Image here", "teal", width=210, height=40, size=10)
        upload_image_button.clicked.connect(self.select_image)
        image_row.addWidget(upload_image_button)
        layout.addLayout(image_row)

        self.status = StatusLabel()
        layout.addWidget(self.status)

        self.action_button = make_button("Add doctor", "accent", height=46, size=13)
        self.action_button.clicked.connect(self.handle_add_update_doctor)
        layout.addWidget(self.action_button)

        self.cancel_button = make_button("← Back", "outline", height=40, size=11)
        self.cancel_button.clicked.connect(self.main_window.leave_form)
        layout.addWidget(self.cancel_button)

        self._update_image_label()
        place_card(self, self.card)

    def apply_theme(self):
        p = palette()
        self.card.setStyleSheet(card_qss())
        apply_card_shadow(self.card)
        self.title_label.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        self.subtitle_label.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        self.photo_caption.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        self.image_path_label.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        for lbl in self.findChildren(QLabel):
            role = lbl.property("role")
            if role == "fieldCaption":
                lbl.setStyleSheet(f"color: {p['heading']}; background: transparent;")
            elif role == "muted":
                lbl.setStyleSheet(f"color: {p['muted']}; background: transparent;")
            elif role == "phonePrefix":
                lbl.setStyleSheet(phone_prefix_qss())
        for field in self.form_fields:
            field.setStyleSheet(input_error_qss() if field.property("invalid") else input_qss())
        for notice in (self.review_notice, self.contact_note):
            notice.setStyleSheet(notice_qss())
        self.schedule_input.apply_theme()
        self.status.refresh_theme()
        for btn in self.findChildren(QPushButton):
            kind = btn.property("btnKind")
            if kind in button_styles():
                style_button(btn, kind)
        self._update_image_label()
        self.refresh_suggestions()

    def refresh_suggestions(self):
        db = self.main_window.db_manager
        set_options(self.specialty_input, db.get_distinct_counts("specialty"), "specialties")
        set_options(self.hospital_input, db.get_distinct_counts("hospital"), "hospitals")

    def _update_image_label(self):
        p = palette()
        photo = None
        if self.image_path and os.path.exists(self.image_path):
            photo = circular_pixmap(self.image_path, self.PREVIEW_SIZE)

        self.preview_label.clear()
        if photo is not None:
            self.preview_label.setStyleSheet("background: transparent;")
            self.preview_label.setPixmap(photo)
        else:
            self.preview_label.setStyleSheet(
                f"background-color: {p['pill_bg']}; color: {p['pill_fg']}; border-radius: {self.PREVIEW_SIZE // 2}px;"
            )
            self.preview_label.setText("Photo")

        if self.image_path:
            name = os.path.basename(self.image_path)
            self.image_path_label.setText(name if len(name) <= 20 else name[:17] + "...")
            self.image_path_label.setToolTip(self.image_path)
        else:
            self.image_path_label.setText("No image selected.")
            self.image_path_label.setToolTip("")
        self.remove_image_button.setVisible(bool(self.image_path))

    def select_image(self):
        path, _selected_filter = QFileDialog.getOpenFileName(
            self, "Select Doctor Image", "", "Images (*.png *.jpg *.jpeg *.gif *.bmp)"
        )
        if not path:
            return
        if QPixmap(path).isNull():
            self.status.show_error("That file could not be opened as a picture. Please choose a PNG, JPG or GIF image.")
            return
        self.image_path = path
        self.status.clear_status()
        self._update_image_label()

    def remove_image(self):
        self.image_path = ""
        self._update_image_label()

    def set_mode(self, mode, doctor_data=None):
        self.current_doctor_id = None
        self.clear_form()
        self.status.clear_status()
        self.refresh_suggestions()
        self.review_notice.setVisible(False)
        is_admin = self.main_window.is_admin()

        if mode == 'edit' and doctor_data:
            pending = doctor_data.get("status") == STATUS_PENDING
            self.title_label.setText("Edit Request" if pending else "Edit Doctor")
            self.subtitle_label.setText("Change the details below, then press Save changes.")
            self.action_button.setText("Save changes")
            self.cancel_button.setText("Cancel")
            if pending:
                self.review_notice.setText("This request is still waiting for approval. "
                                           "After saving, approve it in the Admin Panel.")
                self.review_notice.setVisible(True)
            self.current_doctor_id = doctor_data.get('id')
            self.load_doctor_data(doctor_data)
        else:
            self.title_label.setText("Add Doctor" if is_admin else "Request a New Doctor")
            self.subtitle_label.setText("Fill in the details below. Fields marked * are required.")
            self.action_button.setText("Add doctor" if is_admin else "Send request")
            self.cancel_button.setText("← Back")
            if not is_admin:
                self.review_notice.setText("An admin will check these details before the doctor "
                                           "appears in search results.")
                self.review_notice.setVisible(True)

    def load_doctor_data(self, doctor_data):
        self.name_input.setText(doctor_data.get('name') or '')
        self.license_input.setText(doctor_data.get('license_no') or '')
        self.specialty_input.setText(doctor_data.get('specialty') or '')
        self.hospital_input.setText(doctor_data.get('hospital') or '')
        self.schedule_input.set_data(load_schedule_data(doctor_data.get('schedule_data')),
                                     doctor_data.get('schedule') or '')

        phone = doctor_data.get('phone') or ''
        email = doctor_data.get('email') or ''
        old_contact = (doctor_data.get('contact') or '').strip()
        if not phone and not email and old_contact:  # record saved by version 1.7 or older
            phone, email = split_legacy_contact(old_contact)
            if not phone and not email:
                self.contact_note.setText(f'Old contact: "{old_contact}". Please enter it again as a '
                                          f'phone number or an email.')
                self.contact_note.setVisible(True)
        self.phone_input.setText(format_phone(phone)[4:] if phone else '')
        self.email_input.setText(email)

        self.image_path = doctor_data.get('image_path') or ''
        self._update_image_label()

    def handle_add_update_doctor(self):
        self.status.clear_status()
        name = self.name_input.text().strip()
        license_no = self.license_input.text().strip()
        specialty = self.specialty_input.text().strip()
        hospital = self.hospital_input.text().strip()
        phone_text = self.phone_input.text().strip()
        phone = normalize_phone(phone_text)
        email = self.email_input.text().strip()
        schedule_data = self.schedule_input.data()

        # 1) required information
        missing = [field for field, value in ((self.name_input, name),
                                              (self.license_input, license_no),
                                              (self.specialty_input, specialty),
                                              (self.hospital_input, hospital)) if not value]
        no_contact = not phone_text and not email
        if missing or schedule_data is None or no_contact:
            needs = []
            if no_contact:
                flag_invalid(self.email_input)
                flag_invalid(self.phone_input)
            if schedule_data is None:
                self.schedule_input.set_invalid(True)
            for field in reversed(missing):
                flag_invalid(field)
            if missing:
                needs.append("fill in the highlighted fields")
            if schedule_data is None:
                needs.append("pick the schedule days or dates")
            if no_contact:
                needs.append("enter a phone number or an email")
            self.status.show_error("Please " + join_words(needs) + ".")
            return

        # 2) correct format
        if not license_no.isdigit() or len(license_no) > LICENSE_MAX_DIGITS:
            flag_invalid(self.license_input)
            self.status.show_error(f"The license number must be numbers only, up to {LICENSE_MAX_DIGITS} digits.")
            return
        if int(license_no) == 0:
            flag_invalid(self.license_input)
            self.status.show_error("The license number cannot be all zeros.")
            return
        if phone_text and not 9 <= len(phone) <= 10:
            flag_invalid(self.phone_input)
            self.status.show_error("Please enter a valid phone number after +63, like 917 123 4567.")
            return
        if email and not EMAIL_PATTERN.match(email):
            flag_invalid(self.email_input)
            self.status.show_error("Please enter a valid email address, like dr.santos@example.com.")
            return
        schedule_problem = self.schedule_input.problem()
        if schedule_problem:
            self.schedule_input.set_invalid(True)
            self.status.show_error(schedule_problem)
            return

        # 3) no duplicates
        db = self.main_window.db_manager
        if db.doctor_exists(name, hospital, self.current_doctor_id):
            flag_invalid(self.name_input)
            self.status.show_error(f"{name} at {hospital} is already in the directory or waiting for approval.")
            return
        owner = db.license_owner(license_no, self.current_doctor_id)
        if owner:
            flag_invalid(self.license_input)
            self.status.show_error(f"License No. {license_no} is already used by {owner}.")
            return

        doctor = {
            "name": name,
            "license_no": license_no,
            "specialty": specialty,
            "hospital": hospital,
            "schedule": schedule_text(schedule_data),
            "schedule_data": json.dumps(schedule_data),
            "phone": phone,
            "email": email,
            "contact": contact_summary({"phone": phone, "email": email}),
            "image_path": store_doctor_image(self.image_path),
        }

        user = self.main_window.current_user or {}
        if self.current_doctor_id is None:
            if self.main_window.is_admin():
                new_id = db.add_doctor(doctor, STATUS_APPROVED, user.get("id"), user.get("id"))
                message = f"{name} was added to the directory. You can add another doctor, or go back."
            else:
                new_id = db.add_doctor(doctor, STATUS_PENDING, user.get("id"))
                message = (f"Request sent! An admin will check {name} before the doctor appears in search. "
                           "You can follow it in My Requests.")
            success = new_id is not None
            if success:
                self.clear_form()
                self.refresh_suggestions()
                self.status.show_success(message)
                self.name_input.setFocus()
                self.main_window.refresh_admin_badge()
        else:
            success = db.update_doctor(self.current_doctor_id, doctor)
            if success:
                self.main_window.after_edit_saved(name)

        if not success:
            self.status.show_error("Something went wrong and the doctor was not saved. Please try again.")

    def clear_form(self):
        for field in self.form_fields:
            field.clear()
            _reset_invalid(field)
        self.schedule_input.clear()
        self.contact_note.setVisible(False)
        self.image_path = ""
        self._update_image_label()
        self.current_doctor_id = None


# --- Shared layout for the Admin Panel and My Requests pages ---
class ListPage(QWidget):
    TITLE = ""
    SUBTITLE = ""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_window = parent
        self.init_ui()

    def init_ui(self):
        p = palette()
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 18, 28, 14)
        main_layout.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        title_column = QVBoxLayout()
        title_column.setSpacing(2)
        self.page_title = make_label(self.TITLE, 20, True, p["heading"])
        self.page_subtitle = make_label(self.SUBTITLE, 10, False, p["muted"])
        self.page_subtitle.setWordWrap(True)
        title_column.addWidget(self.page_title)
        title_column.addWidget(self.page_subtitle)
        top_row.addLayout(title_column, 1)
        self.add_top_buttons(top_row)
        self.back_button = make_button("← Back", "outline", width=110, height=36, size=10)
        self.back_button.setToolTip("Go back to the previous screen")
        self.back_button.clicked.connect(self.main_window.go_back)
        top_row.addWidget(self.back_button, 0, Qt.AlignTop)
        main_layout.addLayout(top_row)

        self.add_extra_header(main_layout)

        self.status = StatusLabel()
        main_layout.addWidget(self.status)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet(
            "QScrollArea { border: none; background: transparent; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 2, 6, 8)
        self.list_layout.setSpacing(12)
        self.scroll_area.setWidget(self.list_container)
        main_layout.addWidget(self.scroll_area, 1)

    def add_top_buttons(self, row):
        pass

    def add_extra_header(self, layout):
        pass

    def refresh(self):
        pass

    def clear_list(self):
        clear_layout(self.list_layout)

    def add_empty_message(self, title, message):
        p = palette()
        card, layout = make_card(480)
        layout.addWidget(make_label(title, 15, True, p["heading"], center=True))
        layout.addWidget(make_label(message, 10, False, p["muted"], center=True))
        holder = QWidget()
        holder_layout = QHBoxLayout(holder)
        holder_layout.setContentsMargins(0, 24, 0, 0)
        holder_layout.addStretch(1)
        holder_layout.addWidget(card)
        holder_layout.addStretch(1)
        self.list_layout.addWidget(holder)

    def apply_theme(self):
        p = palette()
        self.page_title.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        self.page_subtitle.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        self.status.refresh_theme()
        for btn in self.findChildren(QPushButton):
            kind = btn.property("btnKind")
            if kind in button_styles():
                style_button(btn, kind)
        self.refresh()


# --- Admin Panel: approve / reject doctor requests and manage admins ---
class AdminPage(ListPage):
    TITLE = "Admin Panel"
    SUBTITLE = "Check each doctor request, then approve or reject it. You can also choose who else is an admin."
    current_tab = "requests"   # "requests" or "users"

    def add_extra_header(self, layout):
        tabs = QHBoxLayout()
        tabs.setSpacing(8)
        self.requests_tab = make_button("Doctor Requests", "primary", width=190, height=36, size=10)
        self.requests_tab.clicked.connect(lambda: self.show_tab("requests"))
        self.users_tab = make_button("Users", "outline", width=130, height=36, size=10)
        self.users_tab.clicked.connect(lambda: self.show_tab("users"))
        tabs.addWidget(self.requests_tab)
        tabs.addWidget(self.users_tab)
        tabs.addStretch(1)
        layout.addLayout(tabs)

    def show_tab(self, name):
        self.current_tab = name
        self.status.clear_status()
        self.refresh()

    def refresh(self):
        user = self.main_window.current_user
        if not user:
            return
        db = self.main_window.db_manager
        pending = db.get_requests(STATUS_PENDING)
        users = db.get_users()
        self.requests_tab.setText(f"Doctor Requests ({len(pending)})")
        self.users_tab.setText(f"Users ({len(users)})")
        style_button(self.requests_tab, "primary" if self.current_tab == "requests" else "outline")
        style_button(self.users_tab, "primary" if self.current_tab == "users" else "outline")

        self.clear_list()
        if self.current_tab == "requests":
            if not pending:
                self.add_empty_message("No requests to review",
                                       "When a user asks to add a doctor, the request will appear here.")
            for doctor in pending:
                self.list_layout.addWidget(self._request_card(doctor))
        else:
            for account in users:
                self.list_layout.addWidget(self._user_row(account))
        self.list_layout.addStretch(1)
        self.main_window.refresh_admin_badge()

    def _conflict(self, doctor):
        """Reason this request cannot be approved yet (it duplicates a doctor already in the directory)."""
        db = self.main_window.db_manager
        license_no = (doctor.get("license_no") or "").strip()
        if license_no:
            owner = db.license_owner(license_no, doctor["id"], statuses=(STATUS_APPROVED,))
            if owner:
                return f"License No. {license_no} already belongs to {owner} in the directory."
        if db.doctor_exists(doctor.get("name") or "", doctor.get("hospital") or "", doctor["id"],
                            statuses=(STATUS_APPROVED,)):
            return f"{doctor.get('name')} at {doctor.get('hospital')} is already in the directory."
        if not license_no:
            return "The license number is missing."
        return ""

    def _request_card(self, doctor):
        p = palette()
        card, outer = make_row_card()
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(make_doctor_avatar(doctor, 56), alignment=Qt.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(3)
        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_label = make_label(doctor.get("name") or "N/A", 13, True, p["heading"])
        name_label.setWordWrap(True)
        name_row.addWidget(name_label)
        if doctor.get("specialty"):
            name_row.addWidget(make_specialty_pill(doctor["specialty"]))
        name_row.addWidget(make_status_pill(doctor["status"]))
        name_row.addStretch(1)
        info.addLayout(name_row)
        for caption, value in doctor_info_rows(doctor):
            info.addWidget(make_info_label(caption, value))
        who = doctor.get("submitted_by_name") or "a user"
        when = friendly_stamp(doctor.get("submitted_at"))
        info.addWidget(make_label(f"Requested by {who}" + (f" on {when}" if when else ""), 9, False, p["muted"]))
        top.addLayout(info, 1)
        outer.addLayout(top)

        problem = self._conflict(doctor)
        if problem:
            outer.addWidget(make_notice_label(f"Cannot approve yet: {problem} Edit or reject this request."))

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch(1)
        edit_btn = make_button("Edit", "outline", width=80, height=34, size=9)
        edit_btn.setToolTip("Fix the details before approving")
        edit_btn.clicked.connect(lambda checked=False, d=doctor: self.main_window.edit_doctor(d["id"]))
        reject_btn = make_button("Reject", "accent", width=90, height=34, size=9)
        reject_btn.setToolTip("Do not add this doctor (the user will see your reason)")
        reject_btn.clicked.connect(lambda checked=False, d=doctor: self.reject(d))
        approve_btn = make_button("Approve", "teal", width=100, height=34, size=9)
        approve_btn.setToolTip("Add this doctor to the directory")
        approve_btn.setEnabled(not problem)
        approve_btn.clicked.connect(lambda checked=False, d=doctor: self.approve(d))
        for button in (edit_btn, reject_btn, approve_btn):
            actions.addWidget(button)
        outer.addLayout(actions)
        return card

    def approve(self, doctor):
        problem = self._conflict(doctor)
        if problem:
            self.refresh()
            self.status.show_error(problem)
            return
        admin = self.main_window.current_user
        approved = self.main_window.db_manager.review_request(doctor["id"], admin["id"], True)
        self.refresh()
        if approved:
            self.status.show_success(f"{doctor['name']} was approved and now appears in search.")
        else:
            self.status.show_error("This request was already reviewed or removed.")

    def reject(self, doctor):
        reason, ok = QInputDialog.getText(
            self, "Reject request",
            f"Why are you rejecting {doctor['name']}? (optional - the user will see this)")
        if not ok:
            return
        admin = self.main_window.current_user
        rejected = self.main_window.db_manager.review_request(doctor["id"], admin["id"], False, reason)
        self.refresh()
        if rejected:
            self.status.show_success(f"The request for {doctor['name']} was rejected.")
        else:
            self.status.show_error("This request was already reviewed or removed.")

    def _user_row(self, account):
        p = palette()
        card, outer = make_row_card()
        row = QHBoxLayout()
        row.setSpacing(12)
        me = self.main_window.current_user and account["id"] == self.main_window.current_user["id"]
        info = QVBoxLayout()
        info.setSpacing(2)
        info.addWidget(make_label(account["full_name"] + ("  (you)" if me else ""), 11, True, p["heading"]))
        info.addWidget(make_label(account["email"], 9, False, p["muted"]))
        row.addLayout(info, 1)
        row.addWidget(make_status_pill(account["role"]))
        if account["role"] == "admin":
            button = make_button("Remove admin", "outline", width=130, height=32, size=9)
            new_role = "user"
        else:
            button = make_button("Make admin", "teal", width=130, height=32, size=9)
            new_role = "admin"
        if me:
            button.setEnabled(False)
            button.setToolTip("You cannot change your own role.")
        button.clicked.connect(lambda checked=False, a=account, r=new_role: self.change_role(a, r))
        row.addWidget(button)
        outer.addLayout(row)
        return card

    def change_role(self, account, role):
        if role == "admin":
            question = f"Make {account['full_name']} an admin? Admins can approve, edit and delete doctors."
            yes_text = "Make admin"
        else:
            question = f"Remove admin rights from {account['full_name']}?"
            yes_text = "Remove admin"
        if not ask_yes_no(self, "Change role", question, yes_text):
            return
        ok, message = self.main_window.db_manager.set_user_role(account["id"], role)
        self.refresh()
        if ok:
            self.status.show_success(
                f"{account['full_name']} is now {'an admin' if role == 'admin' else 'a regular user'}.")
        else:
            self.status.show_error(message)


# --- My Requests: a regular user follows the doctors they asked to add ---
class MyRequestsPage(ListPage):
    TITLE = "My Doctor Requests"
    SUBTITLE = "Doctors you asked to add. An admin checks each one before it appears in search."

    def add_top_buttons(self, row):
        self.new_button = make_button("+ Request a Doctor", "accent", width=180, height=36, size=10)
        self.new_button.clicked.connect(self.main_window.show_add_doctor_page)
        row.addWidget(self.new_button, 0, Qt.AlignTop)

    def refresh(self):
        user = self.main_window.current_user
        if not user:
            return
        requests = self.main_window.db_manager.get_user_requests(user["id"])
        self.clear_list()
        if not requests:
            self.add_empty_message("No requests yet",
                                   'Press "+ Request a Doctor" to suggest a doctor for the directory.')
        for doctor in requests:
            self.list_layout.addWidget(self._request_row(doctor))
        self.list_layout.addStretch(1)

    def _request_row(self, doctor):
        p = palette()
        status = doctor["status"]
        card, outer = make_row_card()
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(make_doctor_avatar(doctor, 48), alignment=Qt.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(3)
        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name_row.addWidget(make_label(doctor.get("name") or "N/A", 12, True, p["heading"]))
        name_row.addWidget(make_status_pill(status))
        name_row.addStretch(1)
        info.addLayout(name_row)
        info.addWidget(make_label(f"{doctor.get('specialty') or 'General'}  ·  "
                                  f"{doctor.get('hospital') or 'Hospital not specified'}", 9, False, p["muted"]))
        dates = []
        if doctor.get("submitted_at"):
            dates.append(f"Sent {friendly_stamp(doctor['submitted_at'])}")
        if status != STATUS_PENDING and doctor.get("reviewed_at"):
            dates.append(f"{STATUS_LABELS[status]} {friendly_stamp(doctor['reviewed_at'])}")
        if dates:
            info.addWidget(make_label("  ·  ".join(dates), 9, False, p["muted"]))
        if status == STATUS_PENDING:
            info.addWidget(make_label("Waiting for an admin to check the details.", 9, False, p["muted"]))
        elif status == STATUS_REJECTED and doctor.get("review_note"):
            info.addWidget(make_notice_label(f"Admin's reason: {doctor['review_note']}"))
        top.addLayout(info, 1)

        if status == STATUS_APPROVED:
            button = make_button("Details", "teal", width=110, height=32, size=9)
            button.clicked.connect(lambda checked=False, d=doctor: self.main_window.open_doctor_details(d, self))
        else:
            button = make_button("Cancel request" if status == STATUS_PENDING else "Remove",
                                 "outline", width=130, height=32, size=9)
            button.clicked.connect(lambda checked=False, d=doctor: self.remove(d))
        top.addWidget(button, 0, Qt.AlignTop)
        outer.addLayout(top)
        return card

    def remove(self, doctor):
        pending = doctor["status"] == STATUS_PENDING
        if pending:
            asked = ask_yes_no(self, "Cancel request", f"Cancel your request to add {doctor['name']}?",
                               "Cancel request", "Keep request")
        else:
            asked = ask_yes_no(self, "Remove request",
                               f"Remove the rejected request for {doctor['name']} from this list?", "Remove")
        if not asked:
            return
        user = self.main_window.current_user
        removed = self.main_window.db_manager.remove_request(doctor["id"], user["id"])
        self.refresh()
        if removed:
            self.status.show_success(f"Your request for {doctor['name']} was {'cancelled' if pending else 'removed'}.")
        else:
            self.status.show_error("This request could not be removed. An admin may have just reviewed it.")


# --- Login Page ---
class LoginPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_window = parent
        self.init_ui()

    def init_ui(self):
        p = palette()
        self.card, layout = make_card(420)
        self.title_lbl = make_label("Welcome back", 22, True, p["heading"], center=True)
        self.sub_lbl = make_label("Log in to find and manage doctors.", 10, False, p["muted"], center=True)
        layout.addWidget(self.title_lbl)
        layout.addWidget(self.sub_lbl)
        layout.addSpacing(6)

        self.email_input = add_field(layout, "Email", "you@example.com")
        self.password_input = add_field(layout, "Password", "Enter your password", password=True)
        self.show_password = make_show_password_checkbox(self.password_input)
        layout.addWidget(self.show_password)

        self.email_input.returnPressed.connect(self.password_input.setFocus)
        self.password_input.returnPressed.connect(self.handle_login)

        self.status = StatusLabel()
        layout.addWidget(self.status)

        login_button = make_button("Log in", "primary", height=46, size=13)
        login_button.clicked.connect(self.handle_login)
        layout.addWidget(login_button)

        layout.addLayout(make_link_row("Don't have an account?", "Register", self.main_window.show_register_page))

        place_card(self, self.card)

    def apply_theme(self):
        p = palette()
        self.card.setStyleSheet(card_qss())
        apply_card_shadow(self.card)
        self.title_lbl.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        self.sub_lbl.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        self.show_password.setStyleSheet(f"QCheckBox {{ color: {p['muted']}; background: transparent; spacing: 6px; }}")
        for lbl in self.findChildren(QLabel):
            if lbl.property("role") in ("fieldCaption", "muted"):
                role_color = p["muted"] if lbl.property("role") == "muted" else p["heading"]
                lbl.setStyleSheet(f"color: {role_color}; background: transparent;")
        for field in (self.email_input, self.password_input):
            field.setStyleSheet(input_error_qss() if field.property("invalid") else input_qss())
        self.status.refresh_theme()
        for btn in self.findChildren(QPushButton):
            kind = btn.property("btnKind")
            if kind in button_styles():
                style_button(btn, kind)

    def clear_form(self):
        self.email_input.clear()
        self.password_input.clear()
        self.show_password.setChecked(False)
        self.status.clear_status()
        for field in (self.email_input, self.password_input):
            _reset_invalid(field)

    def prefill(self, email, message):
        self.clear_form()
        self.email_input.setText(email)
        self.status.show_success(message)

    def on_show(self):
        target = self.password_input if self.email_input.text() else self.email_input
        target.setFocus()

    def handle_login(self):
        self.status.clear_status()
        email = self.email_input.text().strip()
        password = self.password_input.text()

        if not email or not password:
            if not password:
                flag_invalid(self.password_input)
            if not email:
                flag_invalid(self.email_input)
            self.status.show_error("Please enter your email and password.")
            return

        user = self.main_window.db_manager.verify_user(email, password)
        if user is None:
            self.status.show_error("Incorrect email or password. Please try again.")
            self.password_input.clear()
            self.password_input.setFocus()
            return

        self.clear_form()
        self.main_window.login_success(user)


# --- Register Page ---
class RegisterPage(QWidget):
    MIN_PASSWORD_LENGTH = 8
    EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_window = parent
        self.init_ui()

    def init_ui(self):
        p = palette()
        self.card, layout = make_card(420)
        self.title_lbl = make_label("Create your account", 22, True, p["heading"], center=True)
        self.sub_lbl = make_label("It only takes a moment.", 10, False, p["muted"], center=True)
        layout.addWidget(self.title_lbl)
        layout.addWidget(self.sub_lbl)
        layout.addSpacing(6)

        self.name_input = add_field(layout, "Full name", "Your full name")
        self.email_input = add_field(layout, "Email", "you@example.com")
        self.password_input = add_field(
            layout, f"Password (at least {self.MIN_PASSWORD_LENGTH} characters)",
            "Choose a password", password=True)
        self.confirm_input = add_field(layout, "Confirm password", "Type the password again", password=True)
        self.show_password = make_show_password_checkbox(self.password_input, self.confirm_input)
        layout.addWidget(self.show_password)

        self.fields = (self.name_input, self.email_input, self.password_input, self.confirm_input)
        for current, following in zip(self.fields, self.fields[1:]):
            current.returnPressed.connect(following.setFocus)
        self.confirm_input.returnPressed.connect(self.handle_register)

        self.status = StatusLabel()
        layout.addWidget(self.status)

        register_button = make_button("Create account", "accent", height=46, size=13)
        register_button.clicked.connect(self.handle_register)
        layout.addWidget(register_button)

        back_button = make_button("← Back to log in", "outline", height=40, size=11)
        back_button.setToolTip("Return to the log in page")
        back_button.clicked.connect(self.main_window.show_login_page)
        layout.addWidget(back_button)

        place_card(self, self.card)

    def apply_theme(self):
        p = palette()
        self.card.setStyleSheet(card_qss())
        apply_card_shadow(self.card)
        self.title_lbl.setStyleSheet(f"color: {p['heading']}; background: transparent;")
        self.sub_lbl.setStyleSheet(f"color: {p['muted']}; background: transparent;")
        self.show_password.setStyleSheet(f"QCheckBox {{ color: {p['muted']}; background: transparent; spacing: 6px; }}")
        for lbl in self.findChildren(QLabel):
            if lbl.property("role") in ("fieldCaption", "muted"):
                role_color = p["muted"] if lbl.property("role") == "muted" else p["heading"]
                lbl.setStyleSheet(f"color: {role_color}; background: transparent;")
        for field in self.fields:
            field.setStyleSheet(input_error_qss() if field.property("invalid") else input_qss())
        self.status.refresh_theme()
        for btn in self.findChildren(QPushButton):
            kind = btn.property("btnKind")
            if kind in button_styles():
                style_button(btn, kind)

    def clear_form(self):
        for field in self.fields:
            field.clear()
            _reset_invalid(field)
        self.show_password.setChecked(False)
        self.status.clear_status()

    def on_show(self):
        self.name_input.setFocus()

    def handle_register(self):
        self.status.clear_status()
        full_name = self.name_input.text().strip()
        email = self.email_input.text().strip()
        password = self.password_input.text()
        confirm = self.confirm_input.text()

        empty = [field for field, value in ((self.name_input, full_name), (self.email_input, email),
                                            (self.password_input, password), (self.confirm_input, confirm))
                 if not value]
        if empty:
            for field in reversed(empty):
                flag_invalid(field)
            self.status.show_error("Please fill in all fields.")
            return
        if not self.EMAIL_PATTERN.match(email):
            flag_invalid(self.email_input)
            self.status.show_error("Please enter a valid email address, like name@example.com.")
            return
        if len(password) < self.MIN_PASSWORD_LENGTH:
            flag_invalid(self.password_input)
            self.status.show_error(f"Your password needs at least {self.MIN_PASSWORD_LENGTH} characters.")
            return
        if password != confirm:
            flag_invalid(self.confirm_input)
            self.confirm_input.clear()
            self.status.show_error("The two passwords do not match. Please type them again.")
            return

        success, message = self.main_window.db_manager.create_user(full_name, email, password)
        if success:
            self.clear_form()
            self.main_window.registration_done(email)
        else:
            flag_invalid(self.email_input)
            self.status.show_error(message)


# =============================================================================
#  MAIN APPLICATION WINDOW
# =============================================================================
class SeekDoctorApp(QMainWindow):
    FORM_ROUTES = ("add", "edit")   # forms are never re-opened by the Back button
    MAX_HISTORY = 30

    def __init__(self):
        super().__init__()
        self.db_manager = DatabaseManager()
        self.current_user = None
        self.last_search = None
        self.history = []          # screens to return to with the Back button
        self.current_route = None
        self._going_back = False
        self._theme_busy = False
        self.init_ui()
        self.setStyleSheet(app_stylesheet())

    def init_ui(self):
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(make_app_icon())

        width, height = 1080, 760
        screen = QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(width, available.width() - 40)
            height = min(height, available.height() - 60)
        self.resize(width, height)
        self.setMinimumSize(900, 580)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.header = HeaderBar(self)
        self.stacked_widget = QStackedWidget()
        self.footer = FooterBar()
        self.main_layout.addWidget(self.header)
        self.main_layout.addWidget(self.stacked_widget, 1)
        self.main_layout.addWidget(self.footer)

        self.landing_page = LandingPage(self)
        self.search_results_page = SearchResultsPage(self)
        self.add_doctor_page = AddDoctorPage(self)
        self.login_page = LoginPage(self)
        self.register_page = RegisterPage(self)
        self.home_page = HomePage(self)
        self.admin_page = AdminPage(self)
        self.requests_page = MyRequestsPage(self)

        self.stacked_widget.addWidget(self.landing_page)        # 0
        self.stacked_widget.addWidget(self.search_results_page) # 1
        self.stacked_widget.addWidget(self.add_doctor_page)     # 2
        self.stacked_widget.addWidget(self.login_page)          # 3
        self.stacked_widget.addWidget(self.register_page)       # 4
        self.stacked_widget.addWidget(self.home_page)           # 5
        self.stacked_widget.addWidget(self.admin_page)          # 6
        self.stacked_widget.addWidget(self.requests_page)       # 7

        self.show_login_page()

    def is_admin(self):
        return bool(self.current_user) and self.current_user.get("role") == "admin"

    def toggle_theme(self):
        if self._theme_busy:          # ignore double clicks while the colours are changing
            return
        self._theme_busy = True
        QTimer.singleShot(0, self._switch_theme)

    def _switch_theme(self):
        try:
            self._restyle_everything()
        finally:
            self._theme_busy = False

    def _restyle_everything(self):
        next_mode = "dark" if CURRENT_THEME == "light" else "light"
        set_theme_mode(next_mode)
        self.setStyleSheet(app_stylesheet())
        self.header.apply_theme()
        self.footer.apply_theme()
        for page in (
            self.home_page,
            self.landing_page,
            self.search_results_page,
            self.add_doctor_page,
            self.login_page,
            self.register_page,
            self.admin_page,
            self.requests_page,
        ):
            page.apply_theme()
        for button in self.findChildren(QPushButton):
            if button.property("btnKind") == "link":
                button.setStyleSheet(link_button_qss())

    # ----------------------------------------------------------------- navigation and the Back button
    def _set_page(self, index, title, active=None):
        self.stacked_widget.setCurrentIndex(index)
        self.setWindowTitle(f"{APP_NAME} - {title}")
        self.header.set_active(active)

    def _enter(self, route):
        """Remember where we came from, so the Back button can return there."""
        current = self.current_route
        if route[0] == "home":
            self.history.clear()   # Home is the starting point
        elif (not self._going_back and current is not None and current != route
              and current[0] not in self.FORM_ROUTES):
            self.history.append(current)
            del self.history[:-self.MAX_HISTORY]
        if self.history and self.history[-1] == route:
            self.history.pop()
        self.current_route = route
        self.header.set_back_visible(bool(self.history))

    def _open_route(self, route):
        name = route[0]
        if name == "landing":
            self.show_landing_page()
            return self.landing_page
        if name == "results":
            self.perform_search(route[1], route[2])
            return self.search_results_page
        if name == "admin" and self.is_admin():
            self.show_admin_page()
            return self.admin_page
        if name == "requests":
            self.show_my_requests_page()
            return self.requests_page
        self.show_home_page()
        return self.home_page

    def go_back(self):
        """Back button: return to the previous screen (or Home)."""
        if self.current_user is None:
            self.show_login_page()
            return self.login_page
        if not self.history:
            self.show_home_page()
            return self.home_page
        route = self.history.pop()
        self._going_back = True
        try:
            return self._open_route(route)
        finally:
            self._going_back = False

    def _reload_current(self, message=None, error=False):
        route = self.current_route or ("home",)
        self._going_back = True
        try:
            page = self._open_route(route)
        finally:
            self._going_back = False
        status = getattr(page, "status", None)
        if message and status is not None:
            (status.show_error if error else status.show_success)(message)
        return page

    # ----------------------------------------------------------------- accounts
    def show_login_page(self):
        self.history.clear()
        self.current_route = None
        self._set_page(3, "Log in")
        self.header.set_back_visible(False)
        self.login_page.on_show()

    def show_register_page(self):
        self.register_page.clear_form()
        self._set_page(4, "Register")
        self.register_page.on_show()

    def registration_done(self, email):
        self.login_page.prefill(email, "Account created! Enter your password to log in.")
        self.show_login_page()

    def login_success(self, user):
        self.current_user = user
        self.history.clear()
        self.current_route = None
        self.header.set_user(user)
        self.home_page.set_user(user)
        self.landing_page.set_user(user)
        self.admin_page.current_tab = "requests"
        self.refresh_admin_badge()
        self.show_home_page()

    def logout(self):
        self.current_user = None
        self.last_search = None
        self.header.set_user(None)
        self.home_page.set_user(None)
        self.landing_page.set_user(None)
        self.landing_page.specialty_input.clear()
        self.landing_page.hospital_input.clear()
        self.search_results_page.display_results([])
        self.login_page.clear_form()
        self.show_login_page()

    def refresh_admin_badge(self):
        self.header.set_pending_count(self.db_manager.count_pending() if self.is_admin() else 0)

    # ----------------------------------------------------------------- pages
    def show_home_page(self):
        if self.current_user is None:
            self.show_login_page()
            return
        self.home_page.refresh()
        self._set_page(5, "Home", "home")
        self._enter(("home",))

    def show_landing_page(self):
        if self.current_user is None:
            self.show_login_page()
            return
        self.landing_page.refresh()
        self._set_page(0, "Find a Doctor")
        self._enter(("landing",))
        self.landing_page.specialty_input.setFocus()

    def perform_search(self, specialty, hospital):
        if self.current_user is None:
            self.show_login_page()
            return
        self.last_search = (specialty, hospital)
        doctors = self.db_manager.search_doctors(specialty, hospital)
        self.search_results_page.display_results(doctors, specialty, hospital)
        self._set_page(1, "Search Results")
        self._enter(("results", specialty, hospital))

    def show_add_doctor_page(self):
        if self.current_user is None:
            self.show_login_page()
            return
        self.add_doctor_page.set_mode('add')
        self._set_page(2, "Add Doctor" if self.is_admin() else "Request a Doctor")
        self._enter(("add",))
        self.add_doctor_page.name_input.setFocus()

    def edit_doctor(self, doctor_id):
        if not self.is_admin():
            QMessageBox.information(self, "Admins only", "Only an admin can edit doctor records.")
            return
        doctor_data = self.db_manager.get_doctor_by_id(doctor_id)
        if doctor_data:
            self.add_doctor_page.set_mode('edit', doctor_data)
            self._set_page(2, f"Edit Doctor: {doctor_data.get('name', '')}")
            self._enter(("edit", doctor_id))
            self.add_doctor_page.name_input.setFocus()
        else:
            QMessageBox.warning(self, "Error", "Doctor not found for editing.")

    def show_admin_page(self):
        if self.current_user is None:
            self.show_login_page()
            return
        if not self.is_admin():
            QMessageBox.information(self, "Admins only", "Only an admin can open the Admin Panel.")
            return
        self.admin_page.status.clear_status()
        self.admin_page.refresh()
        self._set_page(6, "Admin Panel", "admin")
        self._enter(("admin",))

    def show_my_requests_page(self):
        if self.current_user is None:
            self.show_login_page()
            return
        self.requests_page.status.clear_status()
        self.requests_page.refresh()
        self._set_page(7, "My Requests")
        self._enter(("requests",))

    def open_doctor_details(self, doctor, parent=None):
        latest = self.db_manager.get_doctor_by_id(doctor.get("id")) or doctor
        dialog = DoctorDetailsDialog(latest, self, parent or self)
        dialog.exec_()
        dialog.deleteLater()

    def leave_form(self):
        self.go_back()

    def after_edit_saved(self, doctor_name):
        page = self.go_back()
        status = getattr(page, "status", None)
        if status is None:
            return
        if page is self.admin_page:
            status.show_success(f"Changes to {doctor_name} were saved. You can approve the request now.")
        else:
            status.show_success(f"{doctor_name} was updated.")

    def _confirm_delete(self, doctor_name):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Delete doctor")
        box.setTextFormat(Qt.PlainText)
        box.setText(f"Delete {doctor_name} from the directory?\n\nThis cannot be undone.")
        delete_button = box.addButton("Delete", QMessageBox.DestructiveRole)
        cancel_button = box.addButton("Cancel", QMessageBox.RejectRole)
        box.setDefaultButton(cancel_button)
        box.exec_()
        answer = box.clickedButton() is delete_button
        box.deleteLater()
        return answer

    def delete_doctor(self, doctor_id):
        if not self.is_admin():
            QMessageBox.information(self, "Admins only", "Only an admin can delete doctors.")
            return
        doctor = self.db_manager.get_doctor_by_id(doctor_id)
        if doctor is None:
            self._reload_current("That doctor was already removed.", error=True)
            return

        name = doctor.get("name") or "this doctor"
        if not self._confirm_delete(name):
            return

        if self.db_manager.delete_doctor(doctor_id):
            self.refresh_admin_badge()
            self._reload_current(f"{name} was deleted.")
        else:
            QMessageBox.critical(self, "Error", "Failed to delete the doctor. Please try again.")

    def closeEvent(self, event):
        self.db_manager.close()
        event.accept()


# =============================================================================
#  ERROR SAFETY NET
# =============================================================================
_crash_file = None


def handle_unexpected_error(exc_type, exc_value, exc_tb):
    """Show the error and save it to seekdoctor_crash.log instead of letting the program close."""
    details = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    try:
        with open(CRASH_LOG, "a", encoding="utf-8") as log:
            log.write(f"\n=== {now_stamp()}  {APP_NAME} v{APP_VERSION} ===\n{details}")
    except OSError:
        pass
    if sys.__stderr__ is not None:
        print(details, file=sys.__stderr__)
    if QApplication.instance() is not None:
        QMessageBox.critical(
            None, APP_NAME,
            f"Something went wrong, but {APP_NAME} is still running.\n\n{exc_value}\n\n"
            f"The details were saved in:\n{CRASH_LOG}"
        )


def install_error_handlers():
    global _crash_file
    try:
        _crash_file = open(CRASH_LOG, "a", encoding="utf-8")
        faulthandler.enable(file=_crash_file, all_threads=True)   # records hard crashes too
    except (OSError, ValueError):
        _crash_file = None
    sys.excepthook = handle_unexpected_error


if __name__ == "__main__":
    install_error_handlers()
    # "qt.gui.icc: Unsupported ICC profile class" is a harmless warning about the colour profile
    # inside some photos; hide it so the console stays clean
    rules = os.environ.get("QT_LOGGING_RULES", "")
    os.environ["QT_LOGGING_RULES"] = ";".join(r for r in (rules, "qt.gui.icc=false") if r)

    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("cvsu.seekdoctor.app")
        except Exception:
            pass

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont(FONT_FAMILY, 10))
    app.setWindowIcon(make_app_icon())
    try:
        window = SeekDoctorApp()
    except RuntimeError as error:
        QMessageBox.critical(None, APP_NAME, f"SeekDoctor could not start.\n\n{error}")
        sys.exit(1)
    window.show()
    sys.exit(app.exec_())