"""LabPulse backend validation & integration test suite.

Unit tests execute anywhere with Python/pytest. Integration tests execute directly
against PostgreSQL 16 (configured via TEST_DATABASE_URL or DATABASE_URL).
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import io
import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from pydantic import ValidationError  # noqa: E402
from app.schemas.schemas import RegisterRequest  # noqa: E402
from app.utils.security import (  # noqa: E402
    hash_password,
    validate_password_strength,
    validate_phone_number,
    verify_password,
)
from app.services.intelligence import categorize_health_score  # noqa: E402


# ---------------------------------------------------------------------------
# Fast Pure Unit Tests (run without PostgreSQL daemon)
# ---------------------------------------------------------------------------
class TestValidationRules:
    def test_invalid_email_rejected(self):
        with pytest.raises(ValidationError):
            RegisterRequest(
                full_name="Bad Email",
                email="not-an-email",
                phone="+15551234567",
                password="Strong@123",
                confirm_password="Strong@123",
            )

    def test_invalid_phone_rejected(self):
        with pytest.raises(ValueError):
            validate_phone_number("abc-123")
        assert validate_phone_number("+1 (555) 123-4567") == "+15551234567"

    def test_weak_password_rejected(self):
        assert validate_password_strength("short1!") is not None
        assert validate_password_strength("alllowercase1!") is not None
        assert validate_password_strength("ALLUPPERCASE1!") is not None
        assert validate_password_strength("NoNumberHere!!") is not None
        assert validate_password_strength("NoSpecial1234") is not None
        assert validate_password_strength("Strong@123") is None

    def test_mismatched_passwords_rejected(self):
        with pytest.raises(ValidationError):
            RegisterRequest(
                full_name="Mismatch User",
                email="mismatch@labpulse.edu",
                phone="+15551234567",
                password="Strong@123",
                confirm_password="Different@123",
            )

    def test_public_admin_registration_blocked(self):
        with pytest.raises(ValidationError):
            RegisterRequest(
                full_name="Sneaky Admin",
                email="sneaky@labpulse.edu",
                phone="+15551234567",
                password="Strong@123",
                confirm_password="Strong@123",
                role="ADMIN",
            )

    def test_bcrypt_password_hashing(self):
        hashed = hash_password("LabPulse@2026")
        assert hashed != "LabPulse@2026"
        assert verify_password("LabPulse@2026", hashed) is True
        assert verify_password("WrongPass@1", hashed) is False

    def test_health_score_categories(self):
        assert categorize_health_score(95) == "EXCELLENT"
        assert categorize_health_score(80) == "GOOD"
        assert categorize_health_score(62) == "NEEDS_ATTENTION"
        assert categorize_health_score(40) == "CRITICAL"


# ---------------------------------------------------------------------------
# Full PostgreSQL 16 API Integration Tests (cases 1-24)
# Enable inside Docker or with PostgreSQL running:
#   pytest tests/test_labpulse_api.py -v
# ---------------------------------------------------------------------------
def _postgres_available() -> bool:
    url = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url or not url.startswith("postgresql"):
        return False
    try:
        from sqlalchemy import create_engine, text
        eng = create_engine(url, pool_pre_ping=True)
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        eng.dispose()
        return True
    except Exception:
        return False


requires_pg = pytest.mark.skipif(
    not _postgres_available(),
    reason="PostgreSQL 16 is not running on DATABASE_URL / TEST_DATABASE_URL. Start Docker Compose to run full integration suite.",
)


@requires_pg
class TestLabPulsePostgresIntegration:
    @pytest.fixture(autouse=True)
    def setup_client(self):
        from fastapi.testclient import TestClient
        from app.main import app
        from app.database.init_db import init_database

        init_database()
        self.client = TestClient(app)

    def _login(self, email: str, password: str) -> dict:
        r = self.client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        token = r.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_06_login_incorrect_credentials(self):
        r = self.client.post("/api/v1/auth/login", json={"email": "admin@labpulse.edu", "password": "wrong"})
        assert r.status_code == 401

    def test_07_23_rbac_and_unauthorized(self):
        # Unauthenticated
        assert self.client.get("/api/v1/users").status_code == 401
        # Student attempting admin route
        student_h = self._login("student@labpulse.edu", "LabUser@123")
        assert self.client.get("/api/v1/users", headers=student_h).status_code == 403
        assert self.client.get("/api/v1/analytics/audit-logs", headers=student_h).status_code == 403

    def test_02_duplicate_email_registration(self):
        r = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Duplicate",
                "email": "student@labpulse.edu",
                "phone": "+15551234567",
                "password": "Strong@123",
                "confirm_password": "Strong@123",
                "role": "STUDENT",
            },
        )
        assert r.status_code == 409

    def test_08_09_computer_validation(self):
        admin_h = self._login("admin@labpulse.edu", "ChangeMe@Admin123")
        labs = self.client.get("/api/v1/laboratories", headers=admin_h).json()
        assert len(labs) > 0
        # Duplicate computer code
        r_dup = self.client.post(
            "/api/v1/computers",
            headers=admin_h,
            json={"computer_code": "CS-A-PC01", "name": "Dup PC", "laboratory_id": labs[0]["id"]},
        )
        assert r_dup.status_code == 409
        # Non-existent lab
        r_badlab = self.client.post(
            "/api/v1/computers",
            headers=admin_h,
            json={"computer_code": "GHOST-PC99", "name": "Ghost", "laboratory_id": 999999},
        )
        assert r_badlab.status_code == 404

    def test_10_11_12_13_22_complaint_validations(self):
        student_h = self._login("student@labpulse.edu", "LabUser@123")
        pcs = self.client.get("/api/v1/computers", headers=student_h).json()
        pc_id = pcs[0]["id"]

        # 10. Empty description
        r_empty = self.client.post(
            "/api/v1/complaints",
            headers=student_h,
            data={"computer_id": pc_id, "category": "MOUSE", "description": "   ", "severity": "LOW"},
        )
        assert r_empty.status_code == 400

        # 11. Unsupported file type
        r_badfile = self.client.post(
            "/api/v1/complaints",
            headers=student_h,
            data={"computer_id": pc_id, "category": "MOUSE", "description": "Broken wheel", "severity": "LOW"},
            files={"image": ("script.exe", io.BytesIO(b"MZfakeexe"), "application/octet-stream")},
        )
        assert r_badfile.status_code == 400

        # 12. Oversized file (>5MB)
        big_png = b"\x89PNG\r\n\x1a\n" + (b"0" * (5 * 1024 * 1024 + 1024))
        r_big = self.client.post(
            "/api/v1/complaints",
            headers=student_h,
            data={"computer_id": pc_id, "category": "MOUSE", "description": "Oversized photo", "severity": "LOW"},
            files={"image": ("huge.png", io.BytesIO(big_png), "image/png")},
        )
        assert r_big.status_code == 413

        # 22. Non-existing complaint
        assert self.client.get("/api/v1/complaints/999999", headers=student_h).status_code == 404

    def test_16_17_18_19_20_reservations_and_concurrency(self):
        s1_h = self._login("student@labpulse.edu", "LabUser@123")
        s2_h = self._login("sophia@labpulse.edu", "LabUser@123")
        pcs = self.client.get("/api/v1/computers", headers=s1_h).json()

        faulty_pc = next((p for p in pcs if p["status"] == "FAULTY"), None)
        if faulty_pc:
            r_faulty = self.client.post(
                "/api/v1/reservations",
                headers=s1_h,
                json={
                    "computer_id": faulty_pc["id"],
                    "reservation_date": (date.today() + timedelta(days=3)).isoformat(),
                    "start_time": "09:00",
                    "end_time": "10:00",
                },
            )
            assert r_faulty.status_code == 400

        avail_pc = next(p for p in pcs if p["status"] == "AVAILABLE")
        future_day = (date.today() + timedelta(days=10)).isoformat()

        # 18. Invalid time range
        r_badtime = self.client.post(
            "/api/v1/reservations",
            headers=s1_h,
            json={"computer_id": avail_pc["id"], "reservation_date": future_day, "start_time": "14:00", "end_time": "12:00"},
        )
        assert r_badtime.status_code == 400

        # 19. Concurrent overlapping reservation attempts — exactly ONE must succeed!
        def book(hdr):
            return self.client.post(
                "/api/v1/reservations",
                headers=hdr,
                json={"computer_id": avail_pc["id"], "reservation_date": future_day, "start_time": "15:00", "end_time": "16:00"},
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(book, s1_h)
            f2 = pool.submit(book, s2_h)
            res1, res2 = f1.result(), f2.result()

        codes = sorted([res1.status_code, res2.status_code])
        assert codes == [201, 409], f"Expected [201, 409], got {codes}"

        winner = res1 if res1.status_code == 201 else res2
        loser_hdr = s2_h if res1.status_code == 201 else s1_h
        winner_hdr = s1_h if res1.status_code == 201 else s2_h
        res_id = winner.json()["id"]

        # 20. Another student cannot cancel someone else's reservation
        assert self.client.post(f"/api/v1/reservations/{res_id}/cancel", headers=loser_hdr, json={}).status_code == 403
        # Clean up
        assert self.client.post(f"/api/v1/reservations/{res_id}/cancel", headers=winner_hdr, json={}).status_code == 200
