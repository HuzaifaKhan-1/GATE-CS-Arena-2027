import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import fitz  # PyMuPDF
import pdfplumber
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import (
    OfficialAnswerKey,
    PYQImportBatch,
    PYQQuestion,
    PYQSource,
    PYQStagedQuestion,
    Subject,
    SyllabusTopic,
)

settings = get_settings()

SUBJECT_KEYWORDS: List[Tuple[str, List[str]]] = [
    ("DBMS", ["dbms", "sql", "relational algebra", "bcnf", "3nf", "2nf", "functional dependency", "transaction", "serializability", "conflict serializable", "b+ tree", "b-tree", "er diagram", "entity", "tuple calculus", "database", "primary key", "foreign key", "schedule s", "2pl", "timestamp ordering", "logical schema", "lossless"]),
    ("OS", ["semaphore", "deadlock", "page fault", "virtual memory", "tlb", "round robin", "sjf", "cpu scheduling", "mutex", "fork()", "thread", "inode", "file system", "paging", "context switch", "page table", "page replacement", "belady", "disk scheduling", "process", "thrashing"]),
    ("CN", ["tcp", "udp", "ipv4", "cidr", "subnet", "nat", "csma/cd", "ethernet", "routing", "distance vector", "link state", "dns", "http", "sliding window", "congestion", "mac address", "crc", "checksum", "socket", "datagram", "packet", "bandwidth", "propagation delay", "arp", "aloha", "broadcast", "protocol"]),
    ("TOC", ["dfa", "nfa", "regular expression", "context-free", "cfg", "pda", "pushdown", "pumping lemma", "turing machine", "undecidable", "decidable", "recursively enumerable", "finite automata", "language l", "grammar", "ambiguous", "myhill-nerode", "chomsky"]),
    ("CD", ["lexical", "parser", "ll(1)", "lr(1)", "lalr", "slr", "syntax-directed", "shift-reduce", "three-address", "liveness", "constant propagation", "common subexpression", "activation record", "first(", "follow(", "compiler", "dag", "basic block", "dominator", "runtime environment"]),
    ("ALGO", ["asymptotic", "big-o", "theta(", "omega(", "recurrence", "quicksort", "mergesort", "heapsort", "dynamic programming", "greedy", "kruskal", "prim", "dijkstra", "bellman-ford", "floyd-warshall", "bfs", "dfs", "minimum spanning tree", "shortest path", "hashing", "hash table", "hash function", "knapsack", "np-complete", "time complexity", "divide and conquer"]),
    ("PDS", ["c program", "printf", "pointer", "recursion", "linked list", "binary search tree", "binary tree", "bst", "avl", "binary heap", "max-heap", "min-heap", "stack", "queue", "array", "struct ", "int main", "void ", "char *", "preorder", "postorder", "inorder", "malloc", "heap"]),
    ("COA", ["pipeline", "hazard", "cache", "direct mapped", "set-associative", "hit ratio", "addressing mode", "alu", "microprogrammed", "hardwired", "dma", "interrupt", "instruction format", "cpi", "speedup", "main memory", "miss penalty", "write-back", "write-through"]),
    ("DL", ["boolean", "k-map", "karnaugh", "minterm", "maxterm", "flip-flop", "mux", "multiplexer", "decoder", "counter", "two's complement", "two’s complement", "2's complement", "sign-magnitude", "8-bit signed", "ieee 754", "ieee-754", "floating-point", "floating point", "logic gate", "nand", "nor", "xor", "prime implicant"]),
    ("EM", ["proposition", "predicate", "quantifier", "poset", "hasse", "lattice", "group", "homomorphism", "chromatic", "planar", "bipartite", "eigenvalue", "eigenvector", "matrix", "matrices", "determinant", "rank", "limit", "derivative", "integral", "continuity", "probability", "bayes", "expectation", "variance", "poisson", "binomial", "combinatorics", "generating function", "equivalence relation", "binary relation", "bijection", "urn", "dice", "random variable", "ℝ", "∫"]),
    ("GA", ["antonym", "synonym", "grammar", "sentence", "paragraph", "ratio", "percentage", "profit", "speed", "distance", "clock", "mirror", "folded", "pattern", "statement", "conclusion", "cube", "tiles", "javelin"]),
]


def guess_subject_id(text: str, subjects_by_code: Dict[str, Subject], q_num: str = "", section_hint: str = "") -> Optional[int]:
    if section_hint.upper() == "GA" or q_num.upper().startswith("GA"):
        return subjects_by_code["GA"].id if "GA" in subjects_by_code else None
    num_match = re.search(r"(\d+)", q_num or "")
    if num_match:
        n = int(num_match.group(1))
        if 1 <= n <= 10 and section_hint.upper() in ("", "GA"):
            # In modern GATE CS papers (2010+), Q1-Q10 are General Aptitude
            if "GA" in subjects_by_code and (section_hint.upper() == "GA" or any(kw in text.lower() for kw in SUBJECT_KEYWORDS[-1][1])):
                return subjects_by_code["GA"].id

    lower = text.lower()
    best_code = None
    best_hits = 0
    for code, keywords in SUBJECT_KEYWORDS:
        if code == "GA" and num_match and int(num_match.group(1)) > 10:
            continue
        hits = sum(1 for kw in keywords if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best_code = code

    if best_code and best_code in subjects_by_code:
        return subjects_by_code[best_code].id
    return None


def guess_topic_id(db: Session, subject_id: Optional[int], text: str) -> Optional[int]:
    if not subject_id:
        return None
    topics = db.query(SyllabusTopic).filter(SyllabusTopic.subject_id == subject_id).all()
    if not topics:
        return None
    lower = text.lower()
    best_topic = None
    best_score = 0
    for t in topics:
        words = [w for w in re.split(r"[^a-z0-9]+", t.name.lower()) if len(w) >= 3 and w not in ("and", "the", "for")]
        score = sum(1 for w in words if w in lower)
        if score > best_score:
            best_score = score
            best_topic = t
    return best_topic.id if best_topic else topics[0].id


def _parse_single_key_row(qnum: str, qtype: str, raw_ans: str, marks: Optional[float], section: str = "") -> Dict[str, Any]:
    qnum = re.sub(r"^Q\.?\s*", "", qnum.strip(), flags=re.I).upper()
    qtype = qtype.strip().upper()
    raw_ans = " ".join(raw_ans.strip().split())
    parsed_ans: Any = raw_ans
    nat_min: Optional[float] = None
    nat_max: Optional[float] = None
    is_mta = raw_ans.upper() == "MTA"

    if not is_mta:
        if qtype == "MCQ":
            or_parts = [p.strip().upper() for p in re.split(r"\s+OR\s+", raw_ans, flags=re.I) if p.strip()]
            parsed_ans = or_parts if len(or_parts) > 1 else raw_ans.upper()
        elif qtype == "MSQ":
            parsed_ans = sorted({p.strip().upper() for p in re.split(r"[;,\s]+", raw_ans) if p.strip() and p.upper() != "OR"})
        elif qtype == "NAT":
            or_parts = [p.strip() for p in re.split(r"\s+OR\s+", raw_ans, flags=re.I) if p.strip()]
            ranges = []
            for part in or_parts:
                range_m = re.match(r"^([-+]?\d+(?:\.\d+)?)\s*(?:to|-)\s*([-+]?\d+(?:\.\d+)?)$", part, re.I)
                if range_m:
                    lo, hi = float(range_m.group(1)), float(range_m.group(2))
                    ranges.append({"min": lo, "max": hi})
                else:
                    val_m = re.search(r"[-+]?\d+(?:\.\d+)?", part)
                    if val_m:
                        v = float(val_m.group(0))
                        ranges.append({"min": v, "max": v})
            if len(ranges) == 1:
                nat_min = ranges[0]["min"]
                nat_max = ranges[0]["max"]
                parsed_ans = [nat_min, nat_max]
            elif len(ranges) > 1:
                nat_min = ranges[0]["min"]
                nat_max = ranges[0]["max"]
                parsed_ans = ranges

    return {
        "question_number": qnum,
        "question_type": qtype,
        "section": section.strip().upper(),
        "official_key": raw_ans,
        "parsed_answer": parsed_ans,
        "nat_min": nat_min,
        "nat_max": nat_max,
        "is_mta": is_mta,
        "marks": marks,
    }


def parse_answer_key_pdf(pdf_bytes: bytes) -> Dict[str, Dict[str, Any]]:
    """
    Parse official GATE Answer Key PDFs using pdfplumber table extraction first,
    falling back to text regex parsing.
    """
    import io

    keys: Dict[str, Dict[str, Any]] = {}
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            for tbl in page.extract_tables() or []:
                for row in tbl:
                    cells = [c.strip() for c in row if c is not None and c.strip()]
                    if len(cells) < 4:
                        continue
                    # Header row check
                    if any(h in cells[0].lower() for h in ("q. no", "q.no", "question")):
                        continue
                    # Typical IIT GATE table: [QNo, Session, Type, Section, Key/Range, Marks]
                    qnum = cells[0]
                    if not re.match(r"^(?:Q\.?\s*)?(?:\d{1,2}|GA\d{1,2})$", qnum, re.I):
                        continue
                    qtype = next((c for c in cells if c.upper() in ("MCQ", "MSQ", "NAT")), None)
                    if not qtype:
                        continue
                    type_idx = cells.index(qtype)
                    section = ""
                    key_str = ""
                    marks = None
                    # Usually after qtype: [Section, Key, Marks] or [Key, Marks]
                    remaining = cells[type_idx + 1 :]
                    if len(remaining) >= 3:
                        section = remaining[0]
                        key_str = remaining[1]
                        try:
                            marks = float(remaining[2])
                        except ValueError:
                            marks = None
                    elif len(remaining) == 2:
                        key_str = remaining[0]
                        try:
                            marks = float(remaining[1])
                        except ValueError:
                            marks = None
                    elif len(remaining) == 1:
                        key_str = remaining[0]

                    if key_str:
                        row_dict = _parse_single_key_row(qnum, qtype, key_str, marks, section)
                        keys[row_dict["question_number"]] = row_dict

    if keys:
        return keys

    # Fallback: text-based parsing
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    text = "\n".join(page.get_text("text") for page in doc)
    return parse_answer_key_text(text)


def parse_answer_key_text(text: str) -> Dict[str, Dict[str, Any]]:
    keys: Dict[str, Dict[str, Any]] = {}
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    pattern = re.compile(
        r"^(?:Q\.?\s*)?(\d{1,2}|GA\d{1,2})\s+(?:\d+\s+)?(MCQ|MSQ|NAT)\s+(?:(?:GA|CS-?\d?)\s+)?([A-D](?:\s*[;,]\s*[A-D])*|MTA|[-+]?\d+(?:\.\d+)?(?:\s*(?:to|-)\s*[-+]?\d+(?:\.\d+)?)?)(?:\s+(\d+(?:\.\d+)?))?",
        re.IGNORECASE,
    )
    for ln in lines:
        m = pattern.match(ln)
        if not m:
            continue
        marks = float(m.group(4)) if m.group(4) else None
        row_dict = _parse_single_key_row(m.group(1), m.group(2), m.group(3), marks)
        keys[row_dict["question_number"]] = row_dict
    return keys


def _clean_gate_page_text(text: str) -> str:
    cleaned_lines = []
    for ln in text.splitlines():
        s = ln.strip()
        if re.match(r"^Organi[sz]ing Institute:", s, re.I):
            continue
        if re.match(r"^Page\s+\d+\s+of\s+\d+$", s, re.I):
            continue
        if re.match(r"^(?:GATE\s+\d{4}\s+)?Computer Science\s*(&|and)\s*Information Technology", s, re.I):
            continue
        if re.match(r"^(?:GATE\s+\d{4}\s+)?General Aptitude\s*\(GA\)$", s, re.I):
            continue
        if re.match(r"^(?:Q\.\d+\s*)?[–-]\s*Q\.\d+\s+Carry\s+(ONE|TWO)\s+marks?\s+Each", s, re.I):
            continue
        if re.match(r"^CS\d?$", s, re.I):
            continue
        if re.match(r"^END OF THE QUESTION PAPER", s, re.I):
            continue
        cleaned_lines.append(ln)
    return "\n".join(cleaned_lines)


def _crop_question_region(
    page: fitz.Page,
    q_rect_y0: float,
    q_rect_y1: float,
    out_path: Path,
) -> Optional[str]:
    """
    Render a crisp PNG snapshot of the question region when diagrams, circuits,
    or mathematical tables/fractions are detected on the page.
    """
    page_rect = page.rect
    y0 = max(20.0, q_rect_y0 - 6.0)
    y1 = min(page_rect.height - 45.0, q_rect_y1 + 6.0)
    if y1 - y0 < 30:
        return None
    clip = fitz.Rect(24.0, y0, page_rect.width - 24.0, y1)
    pix = page.get_pixmap(clip=clip, dpi=160)
    pix.save(str(out_path))
    return out_path.name


def extract_questions_from_pdf(
    pdf_bytes: bytes,
    batch_id: str,
    answer_keys: Dict[str, Dict[str, Any]],
    subjects_by_code: Dict[str, Subject],
) -> List[Dict[str, Any]]:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    media_root = Path(settings.MEDIA_DIR) / "imports" / batch_id
    media_root.mkdir(parents=True, exist_ok=True)

    full_text_parts: List[str] = []
    page_has_graphics: Dict[int, bool] = {}

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        blocks = page.get_text("blocks")
        # Sort blocks top-to-bottom, left-to-right so split Q.N headers stay before question body
        blocks_sorted = sorted([b for b in blocks if b[6] == 0 and b[4].strip()], key=lambda b: (round(b[1] / 10), b[0]))
        raw_text = "\n".join(b[4].strip() for b in blocks_sorted)
        if not raw_text.strip():
            pix = page.get_pixmap(dpi=150)
            img_name = f"page_{page_idx + 1}.png"
            img_path = media_root / img_name
            pix.save(str(img_path))
            page_has_graphics[page_idx + 1] = True
            try:
                import pytesseract  # type: ignore
                from PIL import Image
                raw_text = pytesseract.image_to_string(Image.open(img_path))
            except Exception:
                raw_text = f"[SCANNED PAGE {page_idx + 1}: OCR unavailable — review page image {img_name}]"
        else:
            imgs = page.get_images(full=True)
            drawings = page.get_drawings()
            page_has_graphics[page_idx + 1] = len(imgs) > 0 or len(drawings) > 8

        cleaned = _clean_gate_page_text(raw_text)
        full_text_parts.append(f"\n[[PAGE_{page_idx + 1}]]\n" + cleaned)

    combined_text = "\n".join(full_text_parts)

    # Match GATE question headers: Q.1 .. Q.65 (alone on line or followed by question start text, excluding Q.1 - Q.5 ranges)
    q_splitter = re.compile(
        r"(?m)^\s*Q\.?\s*(\d{1,2}|GA\d{1,2})\b(?:\s*$|\s+(?![–-]\s*Q\.?\s*\d)[A-Z‘“'\"(\[])"
    )
    raw_matches = list(q_splitter.finditer(combined_text))
    matches = []
    seen_qnums = set()
    for m in raw_matches:
        qn = m.group(1).upper()
        if qn.isdigit() and not (1 <= int(qn) <= 65):
            continue
        if qn in seen_qnums:
            continue
        seen_qnums.add(qn)
        matches.append(m)

    extracted: List[Dict[str, Any]] = []
    for idx, match in enumerate(matches):
        qnum = match.group(1).upper()
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(combined_text)
        block = combined_text[start:end].strip()

        page_nums = [int(p) for p in re.findall(r"\[\[PAGE_(\d+)\]\]", combined_text[: match.start()])]
        current_page = page_nums[-1] if page_nums else 1
        clean_block = re.sub(r"\[\[PAGE_\d+\]\]", "", block).strip()

        # Parse options strictly: (A), (B), (C), (D) or A), A.
        opt_pattern = re.compile(
            r"(?m)^\s*(?:\(([A-D])\)|([A-D])[.)])\s*(.+?)(?=^\s*(?:\([A-D]\)|[A-D][.)])\s*|\Z)",
            re.DOTALL,
        )
        opt_matches = list(opt_pattern.finditer(clean_block))
        options: List[Dict[str, str]] = []
        question_text = clean_block
        if opt_matches and len(opt_matches) >= 2:
            question_text = clean_block[: opt_matches[0].start()].strip()
            for om in opt_matches:
                lbl = (om.group(1) or om.group(2)).upper()
                opt_txt = " ".join(om.group(3).split())
                options.append({"label": lbl, "text": opt_txt})

        question_text = re.sub(r"[ \t]+", " ", question_text)
        question_text = re.sub(r"\n{3,}", "\n\n", question_text).strip()

        key_info = answer_keys.get(qnum)
        qtype = "MCQ"
        marks = 1.0 if int(re.search(r"\d+", qnum).group(0)) <= 5 or (11 <= int(re.search(r"\d+", qnum).group(0)) <= 35) else 2.0
        section_hint = ""
        extracted_ans = None
        validation_errors: List[str] = []

        if key_info:
            qtype = key_info["question_type"]
            extracted_ans = key_info["parsed_answer"]
            section_hint = key_info.get("section", "")
            if key_info.get("marks"):
                marks = float(key_info["marks"])
            if key_info.get("is_mta"):
                validation_errors.append("Marked MTA (Marks to All) in official answer key — review before publishing.")
        else:
            if not options:
                qtype = "NAT"
            validation_errors.append("No matching entry found in official answer key — manual verification required.")

        if qtype in ("MCQ", "MSQ") and len(options) < 4:
            validation_errors.append(f"Expected 4 options for {qtype}, extracted {len(options)}.")
        if len(question_text) < 12:
            validation_errors.append("Question text appears too short or image-based.")

        # Preserve original diagram/table image if the page has graphics or options look figure-based
        image_urls: List[str] = []
        figure_cue = any(w in question_text.lower() for w in ["figure", "diagram", "shown below", "circuit", "following table", "list i", "graph", "tree"])
        empty_opts = any(len(o["text"].strip()) <= 2 for o in options)
        if page_has_graphics.get(current_page) or figure_cue or empty_opts:
            page = doc[current_page - 1]
            # Locate Q.<qnum> bounding box on this page
            q_hits = page.search_for(f"Q.{qnum}") or page.search_for(f"Q{qnum}")
            y0 = q_hits[0].y0 if q_hits else 40.0
            # Look for next question on same page
            next_y1 = page.rect.height - 50.0
            if idx + 1 < len(matches):
                next_qnum = matches[idx + 1].group(1).upper()
                next_hits = page.search_for(f"Q.{next_qnum}") or page.search_for(f"Q{next_qnum}")
                if next_hits and next_hits[0].y0 > y0 + 20:
                    next_y1 = next_hits[0].y0 - 8.0
            fname = f"q_{qnum}_p{current_page}.png"
            saved_name = _crop_question_region(page, y0, next_y1, media_root / fname)
            if saved_name:
                image_urls.append(f"/media/imports/{batch_id}/{saved_name}")

        combined_for_classify = question_text + " " + " ".join(o["text"] for o in options)
        subject_id = guess_subject_id(combined_for_classify, subjects_by_code, qnum, section_hint)
        if not subject_id:
            validation_errors.append("Could not confidently classify syllabus subject.")

        confidence = 0.96
        if validation_errors:
            confidence = max(0.30, 0.96 - 0.18 * len(validation_errors))

        extracted.append(
            {
                "question_number": f"Q.{qnum}" if not qnum.startswith("Q") else qnum,
                "question_type": qtype,
                "marks": marks,
                "subject_id": subject_id,
                "question_text": question_text,
                "options": options,
                "extracted_answer": extracted_ans,
                "image_paths": image_urls,
                "extraction_confidence": round(confidence, 2),
                "validation_errors": validation_errors,
            }
        )

    return extracted


def create_import_batch_from_pdfs(
    db: Session,
    user_id: Optional[str],
    exam_year: int,
    paper_set: str,
    question_pdf_bytes: bytes,
    question_pdf_filename: str,
    answer_key_pdf_bytes: Optional[bytes] = None,
    answer_key_pdf_filename: Optional[str] = None,
    source_url: Optional[str] = None,
) -> PYQImportBatch:
    batch_id = str(uuid.uuid4())
    subjects_by_code = {s.code: s for s in db.query(Subject).all()}

    answer_keys: Dict[str, Dict[str, Any]] = {}
    if answer_key_pdf_bytes:
        answer_keys = parse_answer_key_pdf(answer_key_pdf_bytes)

    extracted = extract_questions_from_pdf(question_pdf_bytes, batch_id, answer_keys, subjects_by_code)

    flagged_count = sum(1 for q in extracted if q["validation_errors"])
    batch = PYQImportBatch(
        id=batch_id,
        uploaded_by=user_id,
        exam_year=exam_year,
        paper_set=paper_set,
        question_pdf_filename=question_pdf_filename,
        answer_key_pdf_filename=answer_key_pdf_filename,
        source_url=source_url,
        status="pending_review",
        total_extracted=len(extracted),
        flagged_count=flagged_count,
    )
    db.add(batch)
    db.flush()

    for q in extracted:
        topic_id = guess_topic_id(db, q["subject_id"], q["question_text"])
        db.add(
            PYQStagedQuestion(
                batch_id=batch.id,
                question_number=q["question_number"],
                question_type=q["question_type"],
                marks=q["marks"],
                subject_id=q["subject_id"],
                topic_id=topic_id,
                question_text=q["question_text"],
                options=q["options"],
                extracted_answer=q["extracted_answer"],
                image_paths=q["image_paths"],
                extraction_confidence=q["extraction_confidence"],
                validation_errors=q["validation_errors"],
                review_status="pending",
            )
        )

    db.commit()
    db.refresh(batch)
    return batch


def publish_staged_question(
    db: Session,
    staged: PYQStagedQuestion,
    batch: PYQImportBatch,
) -> PYQQuestion:
    if staged.extracted_answer is None:
        raise ValueError("Cannot publish a PYQ without a verified official answer.")
    if not staged.subject_id:
        raise ValueError("Cannot publish a PYQ without assigning a syllabus subject.")

    source = (
        db.query(PYQSource)
        .filter(PYQSource.exam_year == batch.exam_year, PYQSource.paper_set == batch.paper_set)
        .first()
    )
    if not source:
        source = PYQSource(
            exam_year=batch.exam_year,
            paper_set=batch.paper_set,
            organizing_institute="Official GATE Organizing Institute",
            question_paper_url=batch.source_url,
        )
        db.add(source)
        db.flush()

    existing = (
        db.query(PYQQuestion)
        .filter(
            PYQQuestion.exam_year == batch.exam_year,
            PYQQuestion.paper_set == batch.paper_set,
            PYQQuestion.question_number == staged.question_number,
        )
        .first()
    )
    if existing:
        raise ValueError(f"Duplicate question {batch.exam_year} {batch.paper_set} {staged.question_number} already exists.")

    neg = round(float(staged.marks) / 3.0, 2) if staged.question_type == "MCQ" else 0.0
    nat_min = None
    nat_max = None
    if staged.question_type == "NAT" and isinstance(staged.extracted_answer, list) and len(staged.extracted_answer) == 2:
        nat_min = float(staged.extracted_answer[0])
        nat_max = float(staged.extracted_answer[1])
    elif staged.question_type == "NAT" and isinstance(staged.extracted_answer, (int, float)):
        nat_min = float(staged.extracted_answer)
        nat_max = float(staged.extracted_answer)

    q = PYQQuestion(
        source_id=source.id,
        subject_id=staged.subject_id,
        topic_id=staged.topic_id,
        exam_year=batch.exam_year,
        paper_set=batch.paper_set,
        question_number=staged.question_number,
        question_type=staged.question_type,
        marks=staged.marks,
        negative_marks=neg,
        difficulty="medium",
        question_text=staged.question_text,
        image_urls=staged.image_paths,
        options=staged.options,
        correct_answer=staged.extracted_answer,
        nat_range_min=nat_min,
        nat_range_max=nat_max,
        explanation_type="ai_generated",
        source_reference_url=batch.source_url,
        answer_verified=True,
        needs_review=False,
        is_sample_preview=False,
    )
    db.add(q)
    db.flush()

    db.add(
        OfficialAnswerKey(
            source_id=source.id,
            question_id=q.id,
            exam_year=batch.exam_year,
            paper_set=batch.paper_set,
            question_number=staged.question_number,
            question_type=staged.question_type,
            official_key=str(staged.extracted_answer),
            nat_min=nat_min,
            nat_max=nat_max,
            is_mta=False,
        )
    )

    staged.review_status = "published"
    db.commit()
    db.refresh(q)
    return q
