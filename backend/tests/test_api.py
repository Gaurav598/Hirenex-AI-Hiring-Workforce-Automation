"""Comprehensive API & bug-regression test suite using isolated temp SQLite DB."""

import hashlib
import hmac
import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

_TMP_DB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TMP_DB.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.name}"

from fastapi.testclient import TestClient  # noqa: E402
from app.call_sync import apply_hunar_call_payload  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.job_parser import canonicalize_city, parse_job_description  # noqa: E402
from app.main import app  # noqa: E402
from app.messaging import deliver_channel_detailed  # noqa: E402
from app.models import AttendanceEvent, VoiceAgent, VoiceCall, Worker  # noqa: E402
from app.people_search import _extract_pdl_phone  # noqa: E402
from app.security import csv_safe_cell, normalize_phone, sanitize_external_url  # noqa: E402
from app.talent_graph import score_person_detailed  # noqa: E402


class HirynexApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cm = TestClient(app)
        cls.client = cls.cm.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.cm.__exit__(None, None, None)
        engine.dispose()
        for suffix in ("", "-wal", "-shm"):
            path = f"{_TMP_DB.name}{suffix}"
            if os.path.exists(path):
                os.remove(path)

    def test_security_helpers(self) -> None:
        self.assertEqual(normalize_phone("9876543210"), "+919876543210")
        self.assertEqual(normalize_phone("91 98765-43210"), "+919876543210")
        self.assertEqual(normalize_phone("00919876543210"), "+919876543210")
        self.assertEqual(normalize_phone("DEMO-LANDLINE-001"), "DEMO-LANDLINE-001")
        self.assertEqual(sanitize_external_url("javascript:alert(1)"), "")
        self.assertEqual(sanitize_external_url("https://example.com/rec.mp3"), "https://example.com/rec.mp3")
        self.assertEqual(csv_safe_cell("=SUM(A1:A2)"), "'=SUM(A1:A2)")

    def test_jd_parser_word_boundaries_and_city_aliases(self) -> None:
        parsed = parse_job_description(
            "Open position in Bangalore for a Python developer comfortable with night shifts, 3+ years, Hindi.",
            title="Software Engineer",
        )
        # "position" must NOT trigger "pos" skill
        self.assertNotIn("pos", parsed["skills"])
        self.assertIn("python", parsed["skills"])
        self.assertEqual(parsed["location_guess"], "Bengaluru")
        self.assertEqual(parsed["min_years"], 3)
        self.assertEqual(parsed["shift"], "night/rotational")
        self.assertEqual(canonicalize_city("gurgaon"), "Gurugram")
        self.assertNotIn("comfortable", parsed["keywords"])

    def test_pdl_phone_extraction_bug_fix(self) -> None:
        # Previously mobile_phone string could be indexed at [0] -> "+"
        self.assertEqual(_extract_pdl_phone({"mobile_phone": "+919876543210", "phone_numbers": []}), "+919876543210")
        self.assertEqual(_extract_pdl_phone({"mobile_phone": "", "phone_numbers": []}), "")
        self.assertEqual(_extract_pdl_phone({"phone_numbers": ["9876501234"]}), "+919876501234")

    def test_score_person_detailed_returns_reasons(self) -> None:
        parsed = parse_job_description("Warehouse Associate in Bengaluru with forklift and Hindi")
        score, reasons = score_person_detailed(
            {"headline": "Warehouse Associate", "location": "Bengaluru", "skills": ["forklift", "hindi"]},
            parsed,
        )
        self.assertGreaterEqual(score, 70)
        self.assertTrue(any("Bengaluru" in r for r in reasons))

    def test_twilio_non_200_reported_as_failed(self) -> None:
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_resp.text = "Authenticate error"
        with (
            patch.object(settings, "twilio_account_sid", "AC123"),
            patch.object(settings, "twilio_auth_token", "tok"),
            patch.object(settings, "twilio_whatsapp_from", "+14155238886"),
            patch("app.messaging.httpx.post", return_value=mock_resp),
        ):
            status, detail = deliver_channel_detailed("whatsapp", "+919876543210", "", "hi")
            self.assertEqual(status, "failed")
            self.assertIn("401", detail)

    def test_health_db_ping_and_security_headers(self) -> None:
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["db_ok"])
        self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
        self.assertTrue(resp.headers.get("X-Request-ID"))

    def test_jobs_candidates_bulk_and_search_flow(self) -> None:
        job_resp = self.client.post(
            "/api/jobs",
            json={
                "title": "Store Manager",
                "company": "Retail Co",
                "location": "Bangalore",
                "description": "Store Manager with POS and Excel, 2+ years, English and Kannada.",
            },
        )
        self.assertEqual(job_resp.status_code, 200)
        job_id = job_resp.json()["id"]
        self.assertEqual(job_resp.json()["location"], "Bengaluru")
        self.assertIn("pos", job_resp.json()["parsed"]["skills"])

        # Search demo & verify fallback_reason when pdl requested without key
        sr = self.client.post(
            "/api/search",
            json={"job_id": job_id, "provider": "pdl", "limit": 3, "save_to_job": True},
        )
        self.assertEqual(sr.status_code, 200)
        self.assertEqual(sr.json()["provider_used"], "demo")
        self.assertIn("PDL_API_KEY", sr.json()["fallback_reason"])

        # Bulk import + dedupe
        bulk = self.client.post(
            "/api/candidates/bulk",
            json={
                "job_id": job_id,
                "candidates": [
                    {"full_name": "Real Tester", "phone": "9876543210", "email": "real@example.com"},
                    {"full_name": "Real Tester", "phone": "+919876543210", "email": "real@example.com"},
                ],
            },
        )
        self.assertEqual(bulk.status_code, 200)
        self.assertEqual(bulk.json()["created_count"], 1)
        self.assertEqual(bulk.json()["skipped_duplicates"], 1)
        real_id = bulk.json()["created"][0]["id"]

        # PATCH JSON body + notes + legacy query param compatibility
        patch_resp = self.client.patch(f"/api/candidates/{real_id}", json={"status": "shortlisted", "notes": "Strong match"})
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.json()["status"], "shortlisted")
        self.assertEqual(patch_resp.json()["notes"], "Strong match")

        legacy = self.client.patch(f"/api/candidates/{real_id}?status=opted_out")
        self.assertEqual(legacy.status_code, 200)
        self.assertEqual(legacy.json()["status"], "opted_out")

        # Outreach respects opted_out & blocks demo candidates from voice
        demo_id = sr.json()["saved"][0]["id"]
        blocked = self.client.post(
            "/api/outreach/launch",
            json={"job_id": job_id, "candidate_ids": [demo_id], "channels": ["voice"]},
        )
        self.assertEqual(blocked.status_code, 400)

        outreach = self.client.post(
            "/api/outreach/launch",
            json={"job_id": job_id, "candidate_ids": [demo_id, real_id], "channels": ["whatsapp", "email"]},
        )
        self.assertEqual(outreach.status_code, 200)
        self.assertEqual(outreach.json()["skipped_opted_out"], 1)
        self.assertEqual(outreach.json()["messages_simulated"], 2)

        # CSV export
        csv_resp = self.client.get("/api/dashboard/export-candidates")
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("Real Tester", csv_resp.text)

        # Delete candidate & job safely (FK SET NULL)
        self.assertEqual(self.client.delete(f"/api/candidates/{real_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/jobs/{job_id}").status_code, 200)

    def test_attendance_distinct_counts_pin_required_and_demo_landline_block(self) -> None:
        # Missing PIN on landline_ivr must fail with 400
        self.assertEqual(
            self.client.post("/api/attendance/mark", json={"employee_code": "E0001", "method": "landline_ivr"}).status_code,
            400,
        )
        # Wrong PIN fails with 401
        self.assertEqual(
            self.client.post(
                "/api/attendance/mark",
                json={"employee_code": "E0001", "spoken_pin": "9999", "method": "landline_ivr"},
            ).status_code,
            401,
        )
        # Mark E0001 TWICE today; unique present count must stay 1
        for _ in range(2):
            ok = self.client.post(
                "/api/attendance/mark",
                json={"employee_code": "E0001", "spoken_pin": "1000", "method": "landline_ivr", "status": "present"},
            )
            self.assertEqual(ok.status_code, 200)

        summ = self.client.get("/api/attendance/summary").json()
        self.assertEqual(summ["present_today"], 1)
        filtered = self.client.get("/api/attendance/sites?q=S001").json()
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["present"], 1)
        self.assertEqual(filtered[0]["attendance_pct"], 10.0)

        # Export attendance CSV
        exp = self.client.get("/api/attendance/export")
        self.assertEqual(exp.status_code, 200)
        self.assertIn("E0001", exp.text)

        # Demo landline must be blocked for live voice check-in
        db = SessionLocal()
        try:
            agent = VoiceAgent(hunar_agent_id="ag_test", name="Att", kind="attendance")
            db.add(agent)
            db.commit()
            worker = db.query(Worker).filter(Worker.employee_code == "E0002").first()
            block = self.client.post(
                "/api/attendance/voice-checkin",
                json={"worker_id": worker.id, "agent_id": agent.id},
            )
            self.assertEqual(block.status_code, 400)
        finally:
            db.close()

    def test_call_sync_idempotency_and_unverified_identity_flagged(self) -> None:
        db = SessionLocal()
        try:
            worker = db.query(Worker).filter(Worker.employee_code == "E0003").first()
            call = VoiceCall(
                hunar_call_id="hc_idempotent_1",
                worker_id=worker.id,
                purpose="attendance",
                callee_name=worker.name,
                mobile_number="+919876543210",
                status="IN_PROGRESS",
            )
            db.add(call)
            db.commit()

            payload = {
                "id": "hc_idempotent_1",
                "status": "COMPLETED",
                "result": {
                    "employee_code": "E0003",
                    "attendance_status": "present",
                    "identity_verified": "no",
                    "notes": "PIN mismatch",
                },
            }
            apply_hunar_call_payload(db, payload)
            apply_hunar_call_payload(db, payload)

            events = db.query(AttendanceEvent).filter(AttendanceEvent.hunar_call_id == "hc_idempotent_1").all()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0].status, "needs_review")
            self.assertEqual(events[0].identity_verified, "no")
        finally:
            db.close()

    def test_optional_api_auth_and_webhook_hmac(self) -> None:
        with patch.object(settings, "api_auth_token", "secret-token-123"):
            # Health remains public for orchestrators
            self.assertEqual(self.client.get("/api/health").status_code, 200)
            self.assertEqual(self.client.get("/api/jobs").status_code, 401)
            self.assertEqual(
                self.client.get("/api/jobs", headers={"Authorization": "Bearer secret-token-123"}).status_code,
                200,
            )

        body = json.dumps({"id": "missing_call", "status": "COMPLETED"}).encode("utf-8")
        secret = "whsec_test_123"
        sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        with patch.object(settings, "hunar_webhook_secret", secret):
            self.assertEqual(
                self.client.post("/api/webhooks/hunar", content=body, headers={"Content-Type": "application/json"}).status_code,
                401,
            )
            self.assertEqual(
                self.client.post(
                    "/api/webhooks/hunar",
                    content=body,
                    headers={"Content-Type": "application/json", "X-Hunar-Signature": f"sha256={sig}"},
                ).status_code,
                200,
            )


if __name__ == "__main__":
    unittest.main()
