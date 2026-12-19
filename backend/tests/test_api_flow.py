from fastapi.testclient import TestClient
from app.main import app


def test_full_gate_preparation_workflow():
    with TestClient(app) as client:
        # 1. Health & Syllabus
        r = client.get("/health")
        assert r.status_code == 200

        syl = client.get("/api/v1/syllabus")
        assert syl.status_code == 200
        syl_data = syl.json()
        assert len(syl_data["subjects"]) == 11  # 10 technical + General Aptitude

        # 2. Update syllabus topic progress
        first_topic_id = syl_data["subjects"][0]["topics"][0]["id"]
        upd = client.patch(f"/api/v1/syllabus/topics/{first_topic_id}", json={"concept_revised": True})
        assert upd.status_code == 200
        assert upd.json()["concept_revised"] is True

        # 3. Lectures list + lock check
        lecs = client.get("/api/v1/lectures")
        assert lecs.status_code == 200
        lec_data = lecs.json()
        assert lec_data["total_lectures"] == 14
        dbms_lec = next(l for l in lec_data["lectures"] if l["subject_code"] == "DBMS")
        assert dbms_lec["youtube_video_id"] == "FchQ6wZVqsA"
        assert dbms_lec["unlocked_test_unlocked"] is False

        # Cannot start locked DBMS PYQ test before completing lecture
        locked_start = client.post(f"/api/v1/tests/{dbms_lec['unlocked_test_id']}/start")
        assert locked_start.status_code == 403

        # Watch partial progress -> still locked
        p1 = client.patch(
            f"/api/v1/lectures/{dbms_lec['id']}/progress",
            json={"delta_seconds": 600, "last_position_seconds": 600},
        )
        assert p1.status_code == 200
        assert p1.json()["status"] == "in_progress"
        assert p1.json()["unlocked_test_unlocked"] is False

        # Complete DBMS lecture -> unlocks DBMS PYQ test
        p2 = client.patch(
            f"/api/v1/lectures/{dbms_lec['id']}/progress",
            json={"mark_completed": True},
        )
        assert p2.status_code == 200
        assert p2.json()["status"] == "completed"
        assert p2.json()["unlocked_test_unlocked"] is True

        # 4. Start & submit unlocked DBMS PYQ test
        start = client.post(f"/api/v1/tests/{dbms_lec['unlocked_test_id']}/start")
        assert start.status_code == 200
        session = start.json()
        assert len(session["questions"]) >= 1

        first_q = session["questions"][0]["question"]
        save = client.patch(
            f"/api/v1/tests/attempts/{session['attempt_id']}/response",
            json={
                "question_id": first_q["id"],
                "submitted_answer": "A",
                "palette_status": "answered",
                "is_marked_for_review": False,
                "time_spent_delta_seconds": 45,
            },
        )
        assert save.status_code == 200

        submit = client.post(
            f"/api/v1/tests/attempts/{session['attempt_id']}/submit",
            json={"time_consumed_seconds": 120},
        )
        assert submit.status_code == 200
        res = submit.json()
        assert res["status"] == "submitted"
        assert res["attempted_count"] == 1
        assert "recommendation" in res and "summary" in res["recommendation"]

        # 5. PYQ Bank & Mock Generator (GATE 2026 CS1 65-question full paper)
        pyqs = client.get("/api/v1/pyqs?exam_year=2026&limit=70")
        assert pyqs.status_code == 200
        assert len(pyqs.json()) == 70

        mock = client.post(
            "/api/v1/mocks/generate",
            json={"mode": "full_mock_pyq_year", "exam_year": 2026, "paper_set": "CS1"},
        )
        assert mock.status_code == 200
        assert mock.json()["total_questions"] == 65

        # 6. Analytics dashboard reflects actual progress
        ana = client.get("/api/v1/analytics")
        assert ana.status_code == 200
        ana_data = ana.json()
        assert ana_data["pyqs_attempted"] >= 1
        assert ana_data["subject_tests_completed"] >= 1
        assert ana_data["total_pyqs_in_bank"] >= 130


def test_email_progress_persists_across_relogin():
    with TestClient(app) as client:
        # Register with mixed-case email
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": "Aspirant.One@Example.COM",
                "password": "securepassword123",
                "full_name": "Aspirant One",
                "target_year": 2027,
            },
        )
        assert reg.status_code == 201
        token1 = reg.json()["access_token"]
        assert reg.json()["user"]["email"] == "aspirant.one@example.com"
        h1 = {"Authorization": f"Bearer {token1}"}

        # Save syllabus, video, and profile progress under Aspirant One
        syl = client.get("/api/v1/syllabus", headers=h1).json()
        topic_id = syl["subjects"][0]["topics"][0]["id"]
        client.patch(
            f"/api/v1/syllabus/topics/{topic_id}",
            json={"concept_revised": True, "pyqs_completed": True},
            headers=h1,
        )

        lecs = client.get("/api/v1/lectures", headers=h1).json()
        os_lec = next(l for l in lecs["lectures"] if l["subject_code"] == "OS")
        client.patch(
            f"/api/v1/lectures/{os_lec['id']}/progress",
            json={"mark_completed": True},
            headers=h1,
        )

        # Register a second separate user and verify isolation
        reg2 = client.post(
            "/api/v1/auth/register",
            json={
                "email": "aspirant.two@example.com",
                "password": "securepassword123",
                "full_name": "Aspirant Two",
                "target_year": 2027,
            },
        )
        assert reg2.status_code == 201
        h2 = {"Authorization": f"Bearer {reg2.json()['access_token']}"}
        syl2 = client.get("/api/v1/syllabus", headers=h2).json()
        assert syl2["completed_steps"] == 0
        lecs2 = client.get("/api/v1/lectures", headers=h2).json()
        os_lec2 = next(l for l in lecs2["lectures"] if l["subject_code"] == "OS")
        assert os_lec2["status"] == "not_started"

        # Sign back in with the same email (different casing) and verify all progress persists
        relogin = client.post(
            "/api/v1/auth/login",
            json={"email": "aspirant.one@example.com", "password": "securepassword123"},
        )
        assert relogin.status_code == 200
        h1_relogin = {"Authorization": f"Bearer {relogin.json()['access_token']}"}

        syl_re = client.get("/api/v1/syllabus", headers=h1_relogin).json()
        assert syl_re["completed_steps"] == 2
        lecs_re = client.get("/api/v1/lectures", headers=h1_relogin).json()
        os_lec_re = next(l for l in lecs_re["lectures"] if l["subject_code"] == "OS")
        assert os_lec_re["status"] == "completed"
        assert os_lec_re["unlocked_test_unlocked"] is True

        # Verify claiming a passwordless account preserves its existing progress
        from app.core.database import SessionLocal
        from app.models.models import User, UserTopicProgress

        db = SessionLocal()
        try:
            legacy = User(email="legacy.user@example.com", full_name="Legacy User", password_hash=None)
            db.add(legacy)
            db.flush()
            db.add(UserTopicProgress(user_id=legacy.id, topic_id=topic_id, concept_revised=True))
            db.commit()
        finally:
            db.close()

        login_legacy = client.post(
            "/api/v1/auth/login",
            json={"email": "legacy.user@example.com", "password": "newpassword123"},
        )
        assert login_legacy.status_code == 401
        assert "Create Account" in login_legacy.json()["detail"]

        claim = client.post(
            "/api/v1/auth/register",
            json={
                "email": "legacy.user@example.com",
                "password": "newpassword123",
                "full_name": "Legacy User",
                "target_year": 2027,
            },
        )
        assert claim.status_code == 201
        h_claim = {"Authorization": f"Bearer {claim.json()['access_token']}"}
        syl_claim = client.get("/api/v1/syllabus", headers=h_claim).json()
        assert syl_claim["completed_steps"] == 1
