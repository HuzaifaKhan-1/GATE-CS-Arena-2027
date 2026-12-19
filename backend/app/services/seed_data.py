import json
import re
import sqlite3
from pathlib import Path
from typing import Dict, List
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import (
    OfficialAnswerKey,
    PYQQuestion,
    PYQSource,
    Subject,
    SyllabusTopic,
    Test,
    TestAttempt,
    TestQuestion,
    VideoLecture,
)
from app.services.importer import (
    extract_questions_from_pdf,
    guess_topic_id,
    parse_answer_key_pdf,
)
from app.services.official_archive_importer import import_all_2020_to_2026_papers

# Official GATE CS 2027 Syllabus (Section 1-10 + General Aptitude)
OFFICIAL_SYLLABUS = [
    {
        "section_number": 1,
        "code": "EM",
        "name": "Engineering Mathematics",
        "short_name": "Engg. Maths",
        "is_general_aptitude": False,
        "default_mock_weight": 8,
        "description": "Discrete Mathematics, Linear Algebra, Calculus, and Probability & Statistics",
        "topics": [
            "Discrete Mathematics",
            "Linear Algebra",
            "Calculus",
            "Probability and Statistics",
        ],
    },
    {
        "section_number": 2,
        "code": "DL",
        "name": "Digital Logic",
        "short_name": "Digital Logic",
        "is_general_aptitude": False,
        "default_mock_weight": 4,
        "description": "Boolean algebra, combinational & sequential circuits, and number representations",
        "topics": [
            "Boolean algebra and minimization",
            "Combinational and sequential circuits",
            "Number representation and arithmetic",
            "Fixed and floating-point representation",
        ],
    },
    {
        "section_number": 3,
        "code": "COA",
        "name": "Computer Organization and Architecture",
        "short_name": "COA",
        "is_general_aptitude": False,
        "default_mock_weight": 6,
        "description": "Instruction sets, control unit, memory hierarchy, cache, I/O, and pipelining",
        "topics": [
            "Instruction sets and addressing modes",
            "ALU",
            "Hardwired and microprogrammed control",
            "Memory interfacing and hierarchy",
            "Cache mapping",
            "I/O interfaces, interrupts and DMA",
            "Instruction pipelining and hazards",
        ],
    },
    {
        "section_number": 4,
        "code": "PDS",
        "name": "Programming and Data Structures",
        "short_name": "Prog & DS",
        "is_general_aptitude": False,
        "default_mock_weight": 7,
        "description": "Programming in C, recursion, linear structures, trees, heaps, and graphs",
        "topics": [
            "Programming in C",
            "Recursion",
            "Arrays",
            "Stacks and queues",
            "Linked lists",
            "Trees and binary search trees",
            "Binary heaps",
            "Graphs",
        ],
    },
    {
        "section_number": 5,
        "code": "ALGO",
        "name": "Algorithms",
        "short_name": "Algorithms",
        "is_general_aptitude": False,
        "default_mock_weight": 6,
        "description": "Searching, sorting, complexity, greedy, DP, divide & conquer, and graph algorithms",
        "topics": [
            "Searching, sorting and hashing",
            "Time and space complexity",
            "Greedy algorithms",
            "Dynamic programming",
            "Divide and conquer",
            "Graph traversal",
            "Minimum spanning trees",
            "Shortest paths",
        ],
    },
    {
        "section_number": 6,
        "code": "TOC",
        "name": "Theory of Computation",
        "short_name": "TOC",
        "is_general_aptitude": False,
        "default_mock_weight": 5,
        "description": "Regular languages, finite automata, CFGs, PDAs, Turing machines, and undecidability",
        "topics": [
            "Regular expressions and finite automata",
            "Context-free grammars",
            "Push-down automata",
            "Regular and context-free languages",
            "Pumping lemma",
            "Turing machines",
            "Undecidability",
        ],
    },
    {
        "section_number": 7,
        "code": "CD",
        "name": "Compiler Design",
        "short_name": "Compilers",
        "is_general_aptitude": False,
        "default_mock_weight": 3,
        "description": "Lexical analysis, parsing, SDT, runtime, IR generation, and data-flow optimization",
        "topics": [
            "Lexical analysis",
            "Parsing",
            "Syntax-directed translation",
            "Runtime environments",
            "Intermediate code generation",
            "Local optimization",
            "Data-flow analysis",
            "Constant propagation",
            "Liveness analysis",
            "Common subexpression elimination",
        ],
    },
    {
        "section_number": 8,
        "code": "OS",
        "name": "Operating Systems",
        "short_name": "OS",
        "is_general_aptitude": False,
        "default_mock_weight": 5,
        "description": "Processes, threads, IPC, synchronization, deadlocks, scheduling, virtual memory, and files",
        "topics": [
            "System calls",
            "Processes and threads",
            "Inter-process communication",
            "Concurrency and synchronization",
            "Deadlocks",
            "CPU and I/O scheduling",
            "Memory management and virtual memory",
            "File systems",
        ],
    },
    {
        "section_number": 9,
        "code": "DBMS",
        "name": "Databases",
        "short_name": "DBMS",
        "is_general_aptitude": False,
        "default_mock_weight": 5,
        "description": "ER model, relational algebra, SQL, normalization, indexing, and transactions",
        "topics": [
            "ER model",
            "Relational model",
            "Relational algebra",
            "Tuple calculus",
            "SQL",
            "Integrity constraints",
            "Normal forms",
            "File organization",
            "Indexing, B-trees and B+ trees",
            "Transactions and concurrency control",
        ],
    },
    {
        "section_number": 10,
        "code": "CN",
        "name": "Computer Networks",
        "short_name": "Networks",
        "is_general_aptitude": False,
        "default_mock_weight": 6,
        "description": "Layering, switching, MAC, Ethernet, routing, IPv4, CIDR, NAT, TCP, DNS, and HTTP",
        "topics": [
            "Network layering",
            "Circuit, packet and virtual circuit switching",
            "Performance metrics",
            "Error detection",
            "Medium access control",
            "Ethernet",
            "Distance vector and link state routing",
            "IPv4 fragmentation",
            "CIDR",
            "NAT",
            "TCP flow and congestion control",
            "Socket API",
            "DNS and HTTP",
        ],
    },
    {
        "section_number": 11,
        "code": "GA",
        "name": "General Aptitude",
        "short_name": "Gen. Aptitude",
        "is_general_aptitude": True,
        "default_mock_weight": 10,
        "description": "Verbal Aptitude, Quantitative Aptitude, Analytical Aptitude, and Spatial Aptitude",
        "topics": [
            "Verbal Aptitude",
            "Quantitative Aptitude",
            "Analytical Aptitude",
            "Spatial Aptitude",
        ],
    },
]

# Verified KnowledgeGATE by Sanchit Sir One-Shot Lectures + Custom URL Lecture Slots
VIDEO_LECTURES_SEED = [
    {
        "subject_code": "DBMS",
        "topic_slug": None,
        "title": "DBMS in One Shot",
        "instructor": "Sanchit Jain (KnowledgeGATE)",
        "youtube_url": "https://www.youtube.com/watch?v=FchQ6wZVqsA",
        "youtube_video_id": "FchQ6wZVqsA",
        "duration_seconds": 11 * 3600 + 37 * 60 + 44,  # 11:37:44
        "is_custom_url_slot": False,
        "url_verified": True,
        "unlock_test_slug": "lecture-pyq-dbms",
        "display_order": 1,
    },
    {
        "subject_code": "CN",
        "topic_slug": None,
        "title": "CN in One Shot",
        "instructor": "Sanchit Jain (KnowledgeGATE)",
        "youtube_url": "https://www.youtube.com/watch?v=APVCgkqWcQ4",
        "youtube_video_id": "APVCgkqWcQ4",
        "duration_seconds": 11 * 3600 + 54 * 60 + 44,  # 11:54:44
        "is_custom_url_slot": False,
        "url_verified": True,
        "unlock_test_slug": "lecture-pyq-cn",
        "display_order": 2,
    },
    {
        "subject_code": "EM",
        "topic_slug": "discrete-mathematics",
        "title": "Discrete Maths in One Shot",
        "instructor": "Sanchit Jain (KnowledgeGATE)",
        "youtube_url": "https://www.youtube.com/watch?v=h4sd7wRcyR0",
        "youtube_video_id": "h4sd7wRcyR0",
        "duration_seconds": 11 * 3600 + 29 * 60 + 53,  # 11:29:53
        "is_custom_url_slot": False,
        "url_verified": True,
        "unlock_test_slug": "lecture-pyq-discrete-maths",
        "display_order": 3,
    },
    {
        "subject_code": "OS",
        "topic_slug": None,
        "title": "OS in One Shot",
        "instructor": "Sanchit Jain (KnowledgeGATE)",
        "youtube_url": "https://www.youtube.com/watch?v=009FHqBo87Q",
        "youtube_video_id": "009FHqBo87Q",
        "duration_seconds": 11 * 3600 + 56 * 60 + 34,  # 11:56:34
        "is_custom_url_slot": False,
        "url_verified": True,
        "unlock_test_slug": "lecture-pyq-os",
        "display_order": 4,
    },
    {
        "subject_code": "PDS",
        "topic_slug": None,
        "title": "DS in One Shot",
        "instructor": "Sanchit Jain (KnowledgeGATE)",
        "youtube_url": "https://www.youtube.com/watch?v=2o2vX0ZqQ_Y",
        "youtube_video_id": "2o2vX0ZqQ_Y",
        "duration_seconds": 11 * 3600 + 53 * 60 + 42,  # 11:53:42
        "is_custom_url_slot": False,
        "url_verified": True,
        "unlock_test_slug": "lecture-pyq-ds",
        "display_order": 5,
    },
    {
        "subject_code": "DL",
        "topic_slug": None,
        "title": "DL in One Shot",
        "instructor": "Sanchit Jain (KnowledgeGATE)",
        "youtube_url": "https://www.youtube.com/watch?v=lH0sYax5Yg0",
        "youtube_video_id": "lH0sYax5Yg0",
        "duration_seconds": 11 * 3600 + 58 * 60 + 7,  # 11:58:07
        "is_custom_url_slot": False,
        "url_verified": True,
        "unlock_test_slug": "lecture-pyq-dl",
        "display_order": 6,
    },
    {
        "subject_code": "COA",
        "topic_slug": None,
        "title": "COA in One Shot",
        "instructor": "Sanchit Jain (KnowledgeGATE)",
        "youtube_url": "https://www.youtube.com/watch?v=nezosHntjPg",
        "youtube_video_id": "nezosHntjPg",
        "duration_seconds": 11 * 3600 + 13 * 60 + 55,  # 11:13:55
        "is_custom_url_slot": False,
        "url_verified": True,
        "unlock_test_slug": "lecture-pyq-coa",
        "display_order": 7,
    },
    {
        "subject_code": "TOC",
        "topic_slug": None,
        "title": "TOC in One Shot",
        "instructor": "Sanchit Jain (KnowledgeGATE)",
        "youtube_url": "https://www.youtube.com/watch?v=gK_V_lzNQg8",
        "youtube_video_id": "gK_V_lzNQg8",
        "duration_seconds": 11 * 3600 + 43 * 60 + 38,  # 11:43:38
        "is_custom_url_slot": False,
        "url_verified": True,
        "unlock_test_slug": "lecture-pyq-toc",
        "display_order": 8,
    },
    {
        "subject_code": "ALGO",
        "topic_slug": None,
        "title": "Algorithms in One Shot",
        "instructor": "Sanchit Jain (KnowledgeGATE)",
        "youtube_url": "https://www.youtube.com/watch?v=aaHL0KygWqE",
        "youtube_video_id": "aaHL0KygWqE",
        "duration_seconds": 11 * 3600 + 9 * 60 + 54,  # 11:09:54
        "is_custom_url_slot": False,
        "url_verified": True,
        "unlock_test_slug": "lecture-pyq-algo",
        "display_order": 9,
    },
    # Custom URL lecture slots
    {
        "subject_code": "EM",
        "topic_slug": "linear-algebra",
        "title": "Linear Algebra",
        "instructor": "Add your YouTube URL",
        "youtube_url": None,
        "youtube_video_id": None,
        "duration_seconds": 0,
        "is_custom_url_slot": True,
        "url_verified": False,
        "unlock_test_slug": "lecture-pyq-linear-algebra",
        "display_order": 10,
    },
    {
        "subject_code": "EM",
        "topic_slug": "calculus",
        "title": "Calculus",
        "instructor": "Add your YouTube URL",
        "youtube_url": None,
        "youtube_video_id": None,
        "duration_seconds": 0,
        "is_custom_url_slot": True,
        "url_verified": False,
        "unlock_test_slug": "lecture-pyq-calculus",
        "display_order": 11,
    },
    {
        "subject_code": "EM",
        "topic_slug": "probability-and-statistics",
        "title": "Probability and Statistics",
        "instructor": "Add your YouTube URL",
        "youtube_url": None,
        "youtube_video_id": None,
        "duration_seconds": 0,
        "is_custom_url_slot": True,
        "url_verified": False,
        "unlock_test_slug": "lecture-pyq-probability",
        "display_order": 12,
    },
    {
        "subject_code": "PDS",
        "topic_slug": "programming-in-c",
        "title": "Programming in C",
        "instructor": "Add your YouTube URL",
        "youtube_url": None,
        "youtube_video_id": None,
        "duration_seconds": 0,
        "is_custom_url_slot": True,
        "url_verified": False,
        "unlock_test_slug": "lecture-pyq-c-prog",
        "display_order": 13,
    },
    {
        "subject_code": "CD",
        "topic_slug": None,
        "title": "Compiler Design",
        "instructor": "Add your YouTube URL",
        "youtube_url": None,
        "youtube_video_id": None,
        "duration_seconds": 0,
        "is_custom_url_slot": True,
        "url_verified": False,
        "unlock_test_slug": "lecture-pyq-cd",
        "display_order": 14,
    },
]

OFFICIAL_SOURCES_SEED = [
    (2026, "CS1", "IIT Guwahati", "https://gate2026.iitg.ac.in/doc/download/2026/QPs/CS1.pdf", "https://gate2026.iitg.ac.in/doc/download/2026/Keys/CS1_Keys.pdf"),
    (2026, "CS2", "IIT Guwahati", "https://gate2026.iitg.ac.in/doc/download/2026/QPs/CS2.pdf", "https://gate2026.iitg.ac.in/doc/download/2026/Keys/CS2_Keys.pdf"),
    (2025, "CS1", "IIT Roorkee", "https://gate2025.iitr.ac.in/doc/2025/2025_QP/CS1.pdf", "https://gate2025.iitr.ac.in/doc/2025/2025_Key/CS1_Keys.pdf"),
    (2025, "CS2", "IIT Roorkee", "https://gate2025.iitr.ac.in/doc/2025/2025_QP/CS2.pdf", "https://gate2025.iitr.ac.in/doc/2025/2025_Key/CS2_Keys.pdf"),
    (2024, "CS1", "IISc Bengaluru", "https://gate2026.iitg.ac.in/doc/download/2024/CS124S5.pdf", "https://gate2026.iitg.ac.in/doc/download/2024/CS1FinalAnswerKey.pdf"),
    (2024, "CS2", "IISc Bengaluru", "https://gate2026.iitg.ac.in/doc/download/2024/CS224S6.pdf", "https://gate2026.iitg.ac.in/doc/download/2024/CS2FinalAnswerKey.pdf"),
    (2023, "CS", "IIT Kanpur", "https://gate2026.iitg.ac.in/doc/download/2023/cs_2023.pdf", "https://gate2026.iitg.ac.in/doc/download/Answer_keys2023/CS_ANS_GATE2023.pdf"),
    (2022, "CS", "IIT Kharagpur", "https://gate2026.iitg.ac.in/doc/download/2022/cs_2022.pdf", "https://gate2026.iitg.ac.in/doc/download/Answer_keys2022/cs_2022.pdf"),
    (2021, "CS1", "IIT Bombay", "https://gate2026.iitg.ac.in/doc/download/2021/cs_2021.pdf", "https://gate2026.iitg.ac.in/doc/download/Answer_keys2021/cs_merged_2021.pdf"),
    (2021, "CS2", "IIT Bombay", "https://gate2026.iitg.ac.in/doc/download/2021/cs_2021.pdf", "https://gate2026.iitg.ac.in/doc/download/Answer_keys2021/cs_merged_2021.pdf"),
    (2020, "CS", "IIT Delhi", "https://gate2026.iitg.ac.in/doc/download/2020/cs_2020.pdf", "https://gate2026.iitg.ac.in/doc/download/2020/cs_2020.pdf"),
]


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _import_official_2026_papers(db: Session, subjects_by_code: Dict[str, Subject]) -> None:
    """
    Import authentic official GATE 2026 CS1 and CS2 papers & final answer keys
    downloaded from IIT Guwahati (gate2026.iitg.ac.in) if the PDFs exist locally.
    """
    pdf_dir = Path(__file__).resolve().parent.parent.parent / "data" / "official_pdfs" / "2026"
    if not pdf_dir.exists():
        return

    for pset in ("CS1", "CS2"):
        qp_path = pdf_dir / f"{pset}.pdf"
        key_path = pdf_dir / f"{pset}_Keys.pdf"
        if not qp_path.exists() or not key_path.exists():
            continue

        # Skip if already imported
        existing_count = (
            db.query(PYQQuestion)
            .filter(PYQQuestion.exam_year == 2026, PYQQuestion.paper_set == pset)
            .count()
        )
        if existing_count >= 60:
            continue

        source = (
            db.query(PYQSource)
            .filter(PYQSource.exam_year == 2026, PYQSource.paper_set == pset)
            .first()
        )
        if not source:
            continue

        keys = parse_answer_key_pdf(key_path.read_bytes())
        extracted = extract_questions_from_pdf(
            qp_path.read_bytes(), f"official_2026_{pset}", keys, subjects_by_code
        )

        fallback_subject_id = subjects_by_code["EM"].id
        for q_data in extracted:
            qnum = q_data["question_number"]
            exists = (
                db.query(PYQQuestion)
                .filter(
                    PYQQuestion.exam_year == 2026,
                    PYQQuestion.paper_set == pset,
                    PYQQuestion.question_number == qnum,
                )
                .first()
            )
            if exists:
                continue

            subj_id = q_data["subject_id"] or fallback_subject_id
            needs_review = q_data["subject_id"] is None or q_data["extracted_answer"] is None or bool(q_data["validation_errors"])
            topic_id = guess_topic_id(db, subj_id, q_data["question_text"])
            marks = float(q_data["marks"])
            qtype = q_data["question_type"]
            neg = round(marks / 3.0, 2) if qtype == "MCQ" else 0.0

            ans = q_data["extracted_answer"]
            nat_min = None
            nat_max = None
            if qtype == "NAT" and isinstance(ans, list) and len(ans) == 2:
                nat_min, nat_max = float(ans[0]), float(ans[1])
            elif qtype == "NAT" and isinstance(ans, (int, float)):
                nat_min, nat_max = float(ans), float(ans)

            q_obj = PYQQuestion(
                source_id=source.id,
                subject_id=subj_id,
                topic_id=topic_id,
                exam_year=2026,
                paper_set=pset,
                question_number=qnum,
                question_type=qtype,
                marks=marks,
                negative_marks=neg,
                difficulty="medium" if marks == 1.0 else "hard",
                question_text=q_data["question_text"] or f"See official figure for GATE 2026 {pset} {qnum}.",
                image_urls=q_data["image_paths"],
                options=q_data["options"],
                correct_answer=ans,
                nat_range_min=nat_min,
                nat_range_max=nat_max,
                explanation=None,
                explanation_type="ai_generated",
                source_reference_url=source.question_paper_url,
                answer_verified=ans is not None,
                needs_review=needs_review,
                is_sample_preview=False,
            )
            db.add(q_obj)
            db.flush()

            k_info = keys.get(re.sub(r"^Q\.?\s*", "", qnum, flags=re.I))
            if k_info:
                db.add(
                    OfficialAnswerKey(
                        source_id=source.id,
                        question_id=q_obj.id,
                        exam_year=2026,
                        paper_set=pset,
                        question_number=qnum,
                        question_type=qtype,
                        official_key=k_info["official_key"],
                        nat_min=nat_min,
                        nat_max=nat_max,
                        is_mta=k_info["is_mta"],
                    )
                )
        db.commit()


def _ensure_lecture_unlock_tests(db: Session, subjects_by_code: Dict[str, Subject]) -> None:
    """
    Create or sync the subject-wise / topic-wise PYQ Test linked to each Video Lecture.
    Each lecture unlocks its corresponding PYQ test upon completion.
    """
    lectures = db.query(VideoLecture).order_by(VideoLecture.display_order).all()
    for lec in lectures:
        test = db.query(Test).filter(Test.slug == lec.unlock_test_slug).first()

        q_query = (
            db.query(PYQQuestion)
            .filter(
                PYQQuestion.subject_id == lec.subject_id,
                PYQQuestion.answer_verified.is_(True),
                PYQQuestion.is_sample_preview.is_(False),
            )
            .order_by(PYQQuestion.exam_year.desc(), PYQQuestion.id.asc())
        )
        if lec.topic_id is not None:
            topic_qs = q_query.filter(PYQQuestion.topic_id == lec.topic_id).all()
            selected_qs = topic_qs if len(topic_qs) >= 5 else q_query.all()
        else:
            selected_qs = q_query.all()

        selected_qs = selected_qs[:30]
        total_marks = round(sum(float(q.marks) for q in selected_qs), 2)
        duration = max(15, len(selected_qs) * 3)

        if test:
            # Only refresh unattempted lecture tests when new PYQs are added
            has_attempts = db.query(TestAttempt).filter(TestAttempt.test_id == test.id).count() > 0
            if has_attempts or test.total_questions >= len(selected_qs):
                continue
            db.query(TestQuestion).filter(TestQuestion.test_id == test.id).delete()
            test.total_marks = total_marks
            test.total_questions = len(selected_qs)
            test.duration_minutes = duration
            db.flush()
        else:
            test = Test(
                slug=lec.unlock_test_slug,
                title=f"{lec.title.replace(' in One Shot', '')} — Official PYQ Test",
                description=f"Automatically unlocked upon completing '{lec.title}'. Authentic GATE PYQs mapped to this syllabus section.",
                test_type="lecture_pyq",
                subject_id=lec.subject_id,
                lecture_id=lec.id,
                duration_minutes=duration,
                total_marks=total_marks,
                total_questions=len(selected_qs),
                is_locked_by_lecture=True,
                config={"lecture_title": lec.title, "topic_id": lec.topic_id},
            )
            db.add(test)
            db.flush()

        for idx, q in enumerate(selected_qs, start=1):
            db.add(
                TestQuestion(
                    test_id=test.id,
                    question_id=q.id,
                    section_name="Technical",
                    question_order=idx,
                )
            )
    db.commit()


def _bootstrap_pyqs_from_bundled_db(db: Session, subjects_by_code: Dict[str, Subject]) -> None:
    """
    When running against a fresh external database (e.g. PostgreSQL on Render/Supabase)
    without raw PDFs present in the container, seed the 715+ verified PYQs and official keys
    from the bundled pre-extracted SQLite catalog.
    """
    if db.query(PYQQuestion).count() > 0:
        return

    bundled_path = Path(__file__).resolve().parent.parent.parent / "gate_arena.db"
    if not bundled_path.exists():
        return

    bind_url = str(db.get_bind().url) if db.get_bind() is not None else ""
    if bind_url.startswith("sqlite") and bundled_path.name in bind_url:
        return

    conn = sqlite3.connect(str(bundled_path))
    conn.row_factory = sqlite3.Row
    try:
        src_subjects = {r["id"]: r["code"] for r in conn.execute("SELECT id, code FROM subjects").fetchall()}
        src_topics = {
            r["id"]: (src_subjects.get(r["subject_id"]), r["slug"])
            for r in conn.execute("SELECT id, subject_id, slug FROM syllabus_topics").fetchall()
        }

        target_topics: Dict[tuple, int] = {}
        for t in db.query(SyllabusTopic).all():
            subj_code = next((c for c, s in subjects_by_code.items() if s.id == t.subject_id), None)
            if subj_code:
                target_topics[(subj_code, t.slug)] = t.id

        target_sources = {
            (s.exam_year, s.paper_set): s.id
            for s in db.query(PYQSource).all()
        }

        q_id_map: Dict[int, int] = {}
        rows = conn.execute("SELECT * FROM pyq_questions ORDER BY id ASC").fetchall()
        for r in rows:
            s_code = src_subjects.get(r["subject_id"])
            target_subj = subjects_by_code.get(s_code) if s_code else None
            if not target_subj:
                continue

            t_key = src_topics.get(r["topic_id"]) if r["topic_id"] else None
            target_topic_id = target_topics.get(t_key) if t_key else None
            target_source_id = target_sources.get((r["exam_year"], r["paper_set"]))

            q_obj = PYQQuestion(
                source_id=target_source_id,
                subject_id=target_subj.id,
                topic_id=target_topic_id,
                exam_year=r["exam_year"],
                paper_set=r["paper_set"],
                question_number=r["question_number"],
                question_type=r["question_type"],
                marks=r["marks"],
                negative_marks=r["negative_marks"],
                difficulty=r["difficulty"],
                question_text=r["question_text"],
                question_latex=r["question_latex"],
                image_urls=json.loads(r["image_urls"]) if isinstance(r["image_urls"], str) else (r["image_urls"] or []),
                options=json.loads(r["options"]) if isinstance(r["options"], str) else (r["options"] or []),
                correct_answer=json.loads(r["correct_answer"]) if isinstance(r["correct_answer"], str) else r["correct_answer"],
                nat_range_min=r["nat_range_min"],
                nat_range_max=r["nat_range_max"],
                explanation=r["explanation"],
                explanation_type=r["explanation_type"],
                source_reference_url=r["source_reference_url"],
                answer_verified=bool(r["answer_verified"]),
                needs_review=bool(r["needs_review"]),
                is_sample_preview=bool(r["is_sample_preview"]),
            )
            db.add(q_obj)
            db.flush()
            q_id_map[r["id"]] = q_obj.id

        key_rows = conn.execute("SELECT * FROM official_answer_keys ORDER BY id ASC").fetchall()
        for kr in key_rows:
            target_source_id = target_sources.get((kr["exam_year"], kr["paper_set"]))
            if not target_source_id:
                continue
            db.add(
                OfficialAnswerKey(
                    source_id=target_source_id,
                    question_id=q_id_map.get(kr["question_id"]),
                    exam_year=kr["exam_year"],
                    paper_set=kr["paper_set"],
                    question_number=kr["question_number"],
                    question_type=kr["question_type"],
                    official_key=kr["official_key"],
                    nat_min=kr["nat_min"],
                    nat_max=kr["nat_max"],
                    is_mta=bool(kr["is_mta"]),
                )
            )
        db.commit()
    finally:
        conn.close()


def seed_initial_data(db: Session) -> None:
    # 1. Seed Subjects & Topics
    subjects_by_code: Dict[str, Subject] = {}
    topics_by_key: Dict[str, SyllabusTopic] = {}

    for s_data in OFFICIAL_SYLLABUS:
        subj = db.query(Subject).filter(Subject.code == s_data["code"]).first()
        if not subj:
            subj = Subject(
                section_number=s_data["section_number"],
                code=s_data["code"],
                name=s_data["name"],
                short_name=s_data["short_name"],
                is_general_aptitude=s_data["is_general_aptitude"],
                default_mock_weight=s_data["default_mock_weight"],
                description=s_data["description"],
            )
            db.add(subj)
            db.flush()
        subjects_by_code[subj.code] = subj

        for idx, t_name in enumerate(s_data["topics"], start=1):
            slug = _slugify(t_name)
            topic = (
                db.query(SyllabusTopic)
                .filter(SyllabusTopic.subject_id == subj.id, SyllabusTopic.slug == slug)
                .first()
            )
            if not topic:
                topic = SyllabusTopic(
                    subject_id=subj.id,
                    name=t_name,
                    slug=slug,
                    display_order=idx,
                )
                db.add(topic)
                db.flush()
            topics_by_key[f"{subj.code}:{slug}"] = topic

    db.commit()

    # 2. Seed Video Lectures
    for lec_data in VIDEO_LECTURES_SEED:
        existing_lec = (
            db.query(VideoLecture)
            .filter(VideoLecture.unlock_test_slug == lec_data["unlock_test_slug"])
            .first()
        )
        if not existing_lec:
            subj = subjects_by_code[lec_data["subject_code"]]
            topic_id = None
            if lec_data["topic_slug"]:
                t = topics_by_key.get(f"{lec_data['subject_code']}:{lec_data['topic_slug']}")
                topic_id = t.id if t else None
            db.add(
                VideoLecture(
                    subject_id=subj.id,
                    topic_id=topic_id,
                    title=lec_data["title"],
                    instructor=lec_data["instructor"],
                    youtube_url=lec_data["youtube_url"],
                    youtube_video_id=lec_data["youtube_video_id"],
                    duration_seconds=lec_data["duration_seconds"],
                    is_custom_url_slot=lec_data["is_custom_url_slot"],
                    url_verified=lec_data["url_verified"],
                    unlock_test_slug=lec_data["unlock_test_slug"],
                    display_order=lec_data["display_order"],
                )
            )
    db.commit()

    # 3. Seed Official PYQ Sources
    for yr, pset, inst, qp_url, ak_url in OFFICIAL_SOURCES_SEED:
        src = (
            db.query(PYQSource)
            .filter(PYQSource.exam_year == yr, PYQSource.paper_set == pset)
            .first()
        )
        if not src:
            db.add(
                PYQSource(
                    exam_year=yr,
                    paper_set=pset,
                    organizing_institute=inst,
                    question_paper_url=qp_url,
                    answer_key_url=ak_url,
                    verification_source="Official GATE Organizing Institute Portal",
                )
            )
        else:
            src.question_paper_url = qp_url
            src.answer_key_url = ak_url
    db.commit()

    # 4. Auto-import official GATE CS papers (2020-2026)
    if get_settings().SEED_ONLY_LATEST_YEAR:
        _import_official_2026_papers(db, subjects_by_code)
    else:
        import_all_2020_to_2026_papers(db, subjects_by_code)

    # Fallback: bootstrap pre-extracted PYQs from bundled SQLite when raw PDFs are absent (e.g. fresh Postgres DB)
    _bootstrap_pyqs_from_bundled_db(db, subjects_by_code)

    # 5. Ensure every lecture has its auto-unlocked PYQ test
    _ensure_lecture_unlock_tests(db, subjects_by_code)
