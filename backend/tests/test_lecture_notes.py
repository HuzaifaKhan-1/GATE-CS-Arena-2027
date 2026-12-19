from unittest.mock import patch
import pymupdf
from fastapi.testclient import TestClient

from app.main import app
from app.services.lecture_notes_engine import (
    YouTubeChapter,
    YouTubeContext,
    _align_timestamp_to_chapters,
)


def test_chapter_alignment_avoids_stopword_false_positives():
    chapters = [
        YouTubeChapter(title="Ch-1.2 Transactions, ACID Properties, States", start_seconds=1364),
        YouTubeChapter(title="Ch-1.4 Conflict serializability", start_seconds=3730),
        YouTubeChapter(title="Ch-2.3 Conversion form ER Diagram to Relational Model", start_seconds=14603),
        YouTubeChapter(title="Ch-4.4 Lossy/Lossless-Dependency Preserving Decomposition", start_seconds=25892),
        YouTubeChapter(title="Ch-6.1 Relational algebra", start_seconds=34293),
        YouTubeChapter(title="Ch-6.2 SQL", start_seconds=37191),
    ]

    # Should match Ch-4.4 Decomposition, NOT Ch-1.2 Properties
    assert (
        _align_timestamp_to_chapters(
            0.25,
            "Decomposition Properties",
            "Lossless Join vs Dependency Preservation Trap",
            41800,
            chapters,
        )
        == 25892
    )

    # Should match Ch-6.1 Relational algebra, NOT Ch-2.3 Relational Model
    assert (
        _align_timestamp_to_chapters(
            0.34,
            "Relational Algebra & TRC",
            "RA Operators vs SQL Equivalents",
            41800,
            chapters,
        )
        == 34293
    )

    # Short domain token "SQL" should match Ch-6.2 SQL
    assert (
        _align_timestamp_to_chapters(
            0.45,
            "SQL Queries & Aggregation",
            "SQL NULL, GROUP BY & Subquery Traps",
            41800,
            chapters,
        )
        == 37191
    )


def test_lecture_short_notes_crud_regeneration_and_pdf_export():
    empty_ctx = YouTubeContext(chapters=[], transcript=[], video_title=None)
    with patch("app.services.lecture_notes_engine.extract_youtube_video_context", return_value=empty_ctx):
        with TestClient(app) as client:
            lecs = client.get("/api/v1/lectures").json()["lectures"]
            dbms_lec = next(l for l in lecs if l["subject_code"] == "DBMS")
            lin_alg_lec = next(l for l in lecs if l["title"] == "Linear Algebra")

            # 1. Auto-generate colorful short notes on first fetch
            notes_resp = client.get(f"/api/v1/lectures/{dbms_lec['id']}/notes")
            assert notes_resp.status_code == 200
            data = notes_resp.json()
            assert data["subject_code"] == "DBMS"
            assert data["total_notes"] >= 8
            assert data["formula_count"] >= 1
            assert data["trick_count"] >= 1
            assert data["remember_count"] >= 1
            assert data["trap_count"] >= 1
            assert data["comparison_count"] >= 1

            # Linear Algebra slot should resolve specifically to EM_LINEAR_ALGEBRA
            la_resp = client.get(f"/api/v1/lectures/{lin_alg_lec['id']}/notes")
            assert la_resp.status_code == 200
            la_titles = " ".join(n["title"] for n in la_resp.json()["notes"])
            assert "Eigen" in la_titles or "Rank" in la_titles

            # 2. Quick-capture custom note at current video timestamp
            create_resp = client.post(
                f"/api/v1/lectures/{dbms_lec['id']}/notes",
                json={
                    "topic_name": "B+ Tree Quick Trick",
                    "category": "trick",
                    "title": "My Custom B+ Tree Check",
                    "highlight_formula": "Leaf order $p_{leaf}$ has record pointer $P_r$",
                    "content": "• Remember $P_r$ is ONLY in leaf nodes for B+ trees.",
                    "timestamp_seconds": 1500,
                    "is_starred": True,
                },
            )
            assert create_resp.status_code == 201
            custom_note = create_resp.json()
            assert custom_note["source_type"] == "user_custom"
            assert custom_note["is_starred"] is True

            # 3. Star an auto-generated note and edit custom note
            first_auto = data["notes"][0]
            star_resp = client.patch(
                f"/api/v1/lectures/{dbms_lec['id']}/notes/{first_auto['id']}",
                json={"is_starred": True},
            )
            assert star_resp.status_code == 200
            assert star_resp.json()["is_starred"] is True

            # 4. Regenerating preserves user_custom notes and starred state
            regen_resp = client.post(
                f"/api/v1/lectures/{dbms_lec['id']}/notes/generate",
                json={"force_regenerate": True},
            )
            assert regen_resp.status_code == 200
            regen_notes = regen_resp.json()["notes"]
            assert any(n["id"] == custom_note["id"] for n in regen_notes)
            assert any(n["title"] == first_auto["title"] and n["is_starred"] for n in regen_notes)

            # 5. Export full PDF and inspect with PyMuPDF
            pdf_all = client.get(f"/api/v1/lectures/{dbms_lec['id']}/notes/pdf?scope=all")
            assert pdf_all.status_code == 200
            assert pdf_all.headers["content-type"] == "application/pdf"
            assert "GATE_Short_Notes_DBMS" in pdf_all.headers["content-disposition"]
            assert pdf_all.content[:4] == b"%PDF"

            doc = pymupdf.open(stream=pdf_all.content, filetype="pdf")
            assert len(doc) >= 1
            full_text = "\n".join(page.get_text() for page in doc)
            doc.close()
            assert "DBMS in One Shot" in full_text
            assert "My Custom B+ Tree Check" in full_text
            assert "GATE CS ARENA 2027 | DBMS" in full_text

            # 6. Export watched-so-far PDF (cutoff=0 still includes user_custom + t=0 notes)
            pdf_watched = client.get(
                f"/api/v1/lectures/{dbms_lec['id']}/notes/pdf?scope=watched&max_seconds=2000"
            )
            assert pdf_watched.status_code == 200
            doc_w = pymupdf.open(stream=pdf_watched.content, filetype="pdf")
            watched_text = "\n".join(page.get_text() for page in doc_w)
            doc_w.close()
            assert "Captured up to 00:33:20" in watched_text

            # 7. Export starred-only PDF
            pdf_starred = client.get(
                f"/api/v1/lectures/{dbms_lec['id']}/notes/pdf?scope=all&starred_only=true"
            )
            assert pdf_starred.status_code == 200
            doc_s = pymupdf.open(stream=pdf_starred.content, filetype="pdf")
            starred_text = "\n".join(page.get_text() for page in doc_s)
            doc_s.close()
            assert "PINNED" in starred_text

            # 8. Mark custom-duration lecture completed -> scope=watched includes all notes
            client.patch(
                f"/api/v1/lectures/{lin_alg_lec['id']}/progress",
                json={"mark_completed": True},
            )
            pdf_la = client.get(f"/api/v1/lectures/{lin_alg_lec['id']}/notes/pdf?scope=watched")
            assert pdf_la.status_code == 200
            doc_la = pymupdf.open(stream=pdf_la.content, filetype="pdf")
            la_pdf_text = "\n".join(page.get_text() for page in doc_la)
            doc_la.close()
            assert "Completed Lecture Notes" in la_pdf_text

            # 9. Delete custom note
            del_resp = client.delete(
                f"/api/v1/lectures/{dbms_lec['id']}/notes/{custom_note['id']}"
            )
            assert del_resp.status_code == 200
            assert del_resp.json()["deleted"] is True
