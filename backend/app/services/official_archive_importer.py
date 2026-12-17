import io
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import fitz
from PIL import Image

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import OfficialAnswerKey, PYQQuestion, PYQSource, Subject
from app.services.importer import (
    _parse_single_key_row,
    extract_questions_from_pdf,
    guess_subject_id,
    guess_topic_id,
    parse_answer_key_pdf,
)
from app.services.win_ocr import ocr_images_windows

settings = get_settings()
OFFICIAL_PDF_ROOT = Path(__file__).resolve().parent.parent.parent / "data" / "official_pdfs"


def _save_question_record(
    db: Session,
    source: PYQSource,
    subject_id: int,
    exam_year: int,
    paper_set: str,
    qnum: str,
    qtype: str,
    marks: float,
    question_text: str,
    options: List[Dict[str, str]],
    image_urls: List[str],
    ans: Any,
    official_key_str: str,
    nat_min: Optional[float],
    nat_max: Optional[float],
    is_mta: bool,
    answer_verified: bool,
    needs_review: bool,
) -> None:
    exists = (
        db.query(PYQQuestion)
        .filter(
            PYQQuestion.exam_year == exam_year,
            PYQQuestion.paper_set == paper_set,
            PYQQuestion.question_number == qnum,
        )
        .first()
    )
    if exists:
        return

    topic_id = guess_topic_id(db, subject_id, question_text)
    neg = round(marks / 3.0, 2) if qtype == "MCQ" else 0.0

    q_obj = PYQQuestion(
        source_id=source.id,
        subject_id=subject_id,
        topic_id=topic_id,
        exam_year=exam_year,
        paper_set=paper_set,
        question_number=qnum,
        question_type=qtype,
        marks=marks,
        negative_marks=neg,
        difficulty="medium" if marks == 1.0 else "hard",
        question_text=question_text,
        image_urls=image_urls,
        options=options,
        correct_answer=ans if answer_verified else None,
        nat_range_min=nat_min if answer_verified else None,
        nat_range_max=nat_max if answer_verified else None,
        explanation=None,
        explanation_type="ai_generated",
        source_reference_url=source.question_paper_url,
        answer_verified=answer_verified,
        needs_review=needs_review,
        is_sample_preview=False,
    )
    db.add(q_obj)
    db.flush()

    if official_key_str:
        existing_key = (
            db.query(OfficialAnswerKey)
            .filter(
                OfficialAnswerKey.exam_year == exam_year,
                OfficialAnswerKey.paper_set == paper_set,
                OfficialAnswerKey.question_number == qnum,
            )
            .first()
        )
        if not existing_key:
            db.add(
                OfficialAnswerKey(
                    source_id=source.id,
                    question_id=q_obj.id,
                    exam_year=exam_year,
                    paper_set=paper_set,
                    question_number=qnum,
                    question_type=qtype,
                    official_key=official_key_str,
                    nat_min=nat_min,
                    nat_max=nat_max,
                    is_mta=is_mta,
                )
            )


def _import_digital_paper(
    db: Session,
    subjects_by_code: Dict[str, Subject],
    exam_year: int,
    paper_set: str,
    qp_path: Path,
    key_path: Path,
) -> None:
    if not qp_path.exists() or not key_path.exists():
        return
    if (
        db.query(PYQQuestion)
        .filter(PYQQuestion.exam_year == exam_year, PYQQuestion.paper_set == paper_set)
        .count()
        >= 60
    ):
        return

    source = (
        db.query(PYQSource)
        .filter(PYQSource.exam_year == exam_year, PYQSource.paper_set == paper_set)
        .first()
    )
    if not source:
        return

    keys = parse_answer_key_pdf(key_path.read_bytes())
    extracted = extract_questions_from_pdf(
        qp_path.read_bytes(), f"official_{exam_year}_{paper_set}", keys, subjects_by_code
    )
    fallback_subj_id = subjects_by_code["EM"].id

    for q_data in extracted:
        qnum = q_data["question_number"]
        raw_num = re.sub(r"^Q\.?\s*", "", qnum, flags=re.I)
        k_info = keys.get(raw_num)
        is_mta = bool(k_info and k_info["is_mta"])
        ans = q_data["extracted_answer"]
        ans_verified = ans is not None and not is_mta
        subj_id = q_data["subject_id"] or fallback_subj_id
        needs_review = (q_data["subject_id"] is None) or (not ans_verified) or bool(q_data["validation_errors"])

        qtype = q_data["question_type"]
        nat_min, nat_max = None, None
        if qtype == "NAT" and ans_verified:
            if isinstance(ans, list) and ans and isinstance(ans[0], dict):
                nat_min, nat_max = float(ans[0]["min"]), float(ans[0]["max"])
            elif isinstance(ans, list) and len(ans) == 2:
                nat_min, nat_max = float(ans[0]), float(ans[1])

        _save_question_record(
            db=db,
            source=source,
            subject_id=subj_id,
            exam_year=exam_year,
            paper_set=paper_set,
            qnum=qnum,
            qtype=qtype,
            marks=float(q_data["marks"]),
            question_text=q_data["question_text"] or f"See official figure for GATE {exam_year} {paper_set} {qnum}.",
            options=q_data["options"],
            image_urls=q_data["image_paths"],
            ans=ans,
            official_key_str=k_info["official_key"] if k_info else "",
            nat_min=nat_min,
            nat_max=nat_max,
            is_mta=is_mta,
            answer_verified=ans_verified,
            needs_review=needs_review,
        )
    db.commit()


def _import_2020_paper(db: Session, subjects_by_code: Dict[str, Subject]) -> None:
    """
    GATE 2020 CS (IIT Delhi):
    Pages 17-18 contain digital text Answer Key (GA 1..10 + CS 1..55).
    Pages 1-16 contain Q.No. markers with embedded raster question figures.
    """
    qp_path = OFFICIAL_PDF_ROOT / "2020" / "CS.pdf"
    if not qp_path.exists():
        return
    if db.query(PYQQuestion).filter(PYQQuestion.exam_year == 2020, PYQQuestion.paper_set == "CS").count() >= 60:
        return
    source = db.query(PYQSource).filter(PYQSource.exam_year == 2020, PYQSource.paper_set == "CS").first()
    if not source:
        return

    doc = fitz.open(str(qp_path))
    # Parse Answer Keys from pages 17-18
    ak_text = "\n".join(doc[p].get_text("text") for p in range(16, len(doc)))
    # Format in 2020 key: "1 \n6 \nMCQ \nGA \nD \n1" -> normalize multi-line tokens into lines
    lines = [ln.strip() for ln in ak_text.splitlines() if ln.strip()]
    key_entries: List[Dict[str, Any]] = []
    i = 0
    while i < len(lines):
        if re.match(r"^\d{1,2}$", lines[i]) and i + 5 < len(lines) and lines[i + 2].upper() in ("MCQ", "MSQ", "NAT"):
            qno = int(lines[i])
            qtype = lines[i + 2].upper()
            sec = lines[i + 3].upper()
            # Key may wrap across 1-2 lines before Marks ("1" or "2")
            j = i + 4
            key_parts = []
            while j < len(lines) and lines[j] not in ("1", "2"):
                key_parts.append(lines[j])
                j += 1
            marks = float(lines[j]) if j < len(lines) and lines[j] in ("1", "2") else 1.0
            key_str = " ".join(key_parts)
            row = _parse_single_key_row(str(qno), qtype, key_str, marks, sec)
            row["global_num"] = qno if sec == "GA" else (10 + qno)
            row["display_qnum"] = f"GA Q.{qno}" if sec == "GA" else f"CS Q.{qno}"
            key_entries.append(row)
            i = j + 1
        else:
            i += 1

    # Locate Q.No. k positions across pages 1..16 and crop high-res PNGs
    media_root = Path(settings.MEDIA_DIR) / "imports" / "official_2020_CS"
    media_root.mkdir(parents=True, exist_ok=True)
    markers: List[Tuple[int, int, float]] = []  # (page_idx, global_num, y0)
    in_cs_section = False
    for pno in range(0, 16):
        page = doc[pno]
        blocks = sorted(page.get_text("blocks"), key=lambda b: (b[1], b[0]))
        for b in blocks:
            txt = b[4].strip()
            if "CS:" in txt or "Computer Science" in txt or "Q1 - Q25" in txt:
                in_cs_section = True
            for m in re.finditer(r"Q\.No\.\s*(\d{1,2})", txt):
                n = int(m.group(1))
                g_num = n if (not in_cs_section and pno < 3) else (10 + n)
                markers.append((pno, g_num, b[1]))

    # Deduplicate markers keeping first occurrence
    seen_g = set()
    uniq_markers = []
    for m in markers:
        if m[1] not in seen_g:
            seen_g.add(m[1])
            uniq_markers.append(m)

    crop_paths: Dict[int, Path] = {}
    for idx, (pno, g_num, y0) in enumerate(uniq_markers):
        page = doc[pno]
        y_end = page.rect.height - 24.0
        if idx + 1 < len(uniq_markers) and uniq_markers[idx + 1][0] == pno:
            y_end = max(y0 + 40.0, uniq_markers[idx + 1][2] - 6.0)
        clip = fitz.Rect(20.0, max(16.0, y0 - 4.0), page.rect.width - 20.0, min(page.rect.height - 16.0, y_end))
        pix = page.get_pixmap(clip=clip, dpi=140)
        out_p = media_root / f"q_{g_num}.png"
        pix.save(str(out_p))
        crop_paths[g_num] = out_p

    ocr_texts = ocr_images_windows(list(crop_paths.values()))
    key_by_g = {k["global_num"]: k for k in key_entries}
    fallback_subj_id = subjects_by_code["EM"].id

    for g_num in range(1, 66):
        k_info = key_by_g.get(g_num)
        if not k_info:
            continue
        p = crop_paths.get(g_num)
        ocr_txt = ocr_texts.get(str(p.resolve()), "").strip() if p else ""
        # Remove leading Q.No. line noise
        clean_txt = re.sub(r"^Q\.?\s*No\.?\s*\d{1,2}\s*", "", ocr_txt).strip()
        q_text = clean_txt or f"GATE 2020 CS {k_info['display_qnum']} (see official question image)."

        sec_hint = "GA" if g_num <= 10 else "CS"
        subj_id = guess_subject_id(q_text, subjects_by_code, k_info["display_qnum"], sec_hint) or fallback_subj_id
        ans = k_info["parsed_answer"]
        ans_verified = ans is not None and not k_info["is_mta"]
        img_urls = [f"/media/imports/official_2020_CS/q_{g_num}.png"] if p else []

        _save_question_record(
            db=db,
            source=source,
            subject_id=subj_id,
            exam_year=2020,
            paper_set="CS",
            qnum=k_info["display_qnum"],
            qtype=k_info["question_type"],
            marks=float(k_info["marks"] or 1.0),
            question_text=q_text,
            options=[],
            image_urls=img_urls,
            ans=ans,
            official_key_str=k_info["official_key"],
            nat_min=k_info["nat_min"],
            nat_max=k_info["nat_max"],
            is_mta=k_info["is_mta"],
            answer_verified=ans_verified,
            needs_review=k_info["is_mta"],
        )
    db.commit()


def _parse_2021_answer_keys(key_pdf_path: Path) -> Dict[str, List[Dict[str, Any]]]:
    """
    Extract GATE 2021 CS1 (pages 1-3) and CS2 (pages 4-6) official answer keys
    using table grid detection + verified glyph templates for MCQ/MSQ + OCR for NAT.
    """
    doc = fitz.open(str(key_pdf_path))

    def cluster(vals):
        if not vals:
            return []
        groups = [[vals[0]]]
        for v in vals[1:]:
            if v - groups[-1][-1] <= 5:
                groups[-1].append(v)
            else:
                groups.append([v])
        return [sum(g) // len(g) for g in groups]

    def get_grid(im):
        w, h = im.size
        px = im.load()
        hs = cluster([y for y in range(h) if sum(1 for x in range(0, w, 4) if px[x, y] < 180) > (w // 4) * 0.45])
        vs = cluster([x for x in range(w) if sum(1 for y in range(0, h, 4) if px[x, y] < 180) > (h // 4) * 0.35])
        return hs, vs

    def to_vec(crop_im):
        bw = crop_im.point(lambda p: 1 if p < 170 else 0)
        bbox = bw.getbbox()
        if not bbox:
            return None
        g = crop_im.crop(bbox).resize((24, 24), Image.Resampling.BILINEAR)
        return [1.0 if g.getpixel((x, y)) < 170 else 0.0 for y in range(24) for x in range(24)]

    def match_glyph(vec, templates):
        best_ch, best_err, second_err = None, 1e9, 1e9
        for ch, tvec in templates.items():
            err = sum((a - b) ** 2 for a, b in zip(vec, tvec)) / len(vec)
            if err < best_err:
                second_err = best_err
                best_err = err
                best_ch = ch
            elif err < second_err:
                second_err = err
        return best_ch, best_err, second_err - best_err

    def split_x_components(crop_im):
        bw = crop_im.point(lambda p: 1 if p < 170 else 0)
        bbox = bw.getbbox()
        if not bbox:
            return []
        sub = crop_im.crop(bbox)
        sw, sh = sub.size
        col_ink = [any(sub.getpixel((x, y)) < 170 for y in range(sh)) for x in range(sw)]
        spans, in_s, start = [], False, 0
        for x, ink in enumerate(col_ink):
            if ink and not in_s:
                in_s, start = True, x
            elif not ink and in_s:
                in_s = False
                spans.append((start, x))
        if in_s:
            spans.append((start, sw))
        comps = []
        for x0, x1 in spans:
            c = sub.crop((x0, 0, x1, sh))
            cb = c.point(lambda p: 1 if p < 170 else 0).getbbox()
            if cb and (cb[2] - cb[0]) >= 12 and (cb[3] - cb[1]) >= 14:
                comps.append(c.crop(cb))
        return comps

    pix0 = doc[0].get_pixmap(dpi=250)
    im0 = Image.open(io.BytesIO(pix0.tobytes("png"))).convert("L")
    hs0, vs0 = get_grid(im0)
    templates = {
        ch: to_vec(im0.crop((vs0[4] + 8, hs0[r] + 8, vs0[5] - 8, hs0[r + 1] - 8)))
        for ch, r in [("A", 17), ("B", 18), ("C", 12), ("D", 14)]
    }

    import tempfile
    sets_out: Dict[str, List[Dict[str, Any]]] = {"CS1": [], "CS2": []}
    with tempfile.TemporaryDirectory() as td:
        ocr_jobs = []
        row_meta = []
        for pno in range(len(doc)):
            pset = "CS1" if pno < 3 else "CS2"
            pix = doc[pno].get_pixmap(dpi=250)
            im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")
            hs, vs = get_grid(im)
            for r in range(1, len(hs) - 1):
                c_t = im.crop((vs[2] + 6, hs[r] + 6, vs[3] - 6, hs[r + 1] - 6))
                # Skip blank separator rows (such as between GA Q.10 and CS Q.1)
                if not c_t.point(lambda p: 1 if p < 170 else 0).getbbox():
                    continue
                rid = f"p{pno+1}_r{r}"
                c_k = im.crop((vs[4] + 6, hs[r] + 6, vs[5] - 6, hs[r + 1] - 6))
                c_m = im.crop((vs[5] + 6, hs[r] + 6, vs[6] - 6, hs[r + 1] - 6))
                for tag, cim in [("t", c_t), ("k", c_k), ("m", c_m)]:
                    p = Path(td) / f"{rid}_{tag}.png"
                    cim.resize((cim.width * 2, cim.height * 2), Image.Resampling.BICUBIC).save(str(p))
                    ocr_jobs.append((rid, tag, p))
                row_meta.append((pset, rid, c_k))

        ocr_res = ocr_images_windows([x[2] for x in ocr_jobs])
        ocr_map: Dict[str, Dict[str, str]] = {}
        for rid, tag, p in ocr_jobs:
            ocr_map.setdefault(rid, {})[tag] = ocr_res.get(str(p.resolve()), "").replace("\n", " ").strip()

        counters = {"CS1": 0, "CS2": 0}
        for pset, rid, c_k in row_meta:
            counters[pset] += 1
            idx = counters[pset]
            info = ocr_map[rid]
            qtype = info["t"].upper()
            if qtype not in ("MCQ", "MSQ", "NAT"):
                qtype = "MCQ"
            marks = 1.0 if idx <= 5 or (11 <= idx <= 35) else 2.0
            if info["m"] in ("1", "2"):
                marks = float(info["m"])

            display_qnum = f"GA Q.{idx}" if idx <= 10 else f"CS Q.{idx - 10}"
            raw_ocr_k = info["k"].replace("t0", "to").replace("toll", "to 11")

            parsed_ans: Any = None
            official_str = raw_ocr_k
            nat_min, nat_max = None, None
            verified = False

            if qtype in ("MCQ", "MSQ"):
                comps = split_x_components(c_k)
                letters = []
                min_margin = 1.0
                for comp in comps:
                    vec = to_vec(comp)
                    if not vec:
                        continue
                    ch, err, margin = match_glyph(vec, templates)
                    if err < 0.22:
                        letters.append(ch)
                        min_margin = min(min_margin, margin)
                if qtype == "MCQ":
                    if "OR" in raw_ocr_k.upper() and len(letters) >= 2:
                        parsed_ans = [letters[0], letters[-1]]
                        official_str = f"{letters[0]} OR {letters[-1]}"
                        verified = min_margin >= 0.10
                    elif len(letters) == 1 and min_margin >= 0.10:
                        parsed_ans = letters[0]
                        official_str = letters[0]
                        verified = True
                else:
                    # MSQ
                    if letters and min_margin >= 0.10:
                        parsed_ans = sorted(set(letters))
                        official_str = ";".join(parsed_ans)
                        verified = True
            else:
                # NAT
                if raw_ocr_k:
                    row_parsed = _parse_single_key_row(str(idx), "NAT", raw_ocr_k, marks)
                    if isinstance(row_parsed["parsed_answer"], list):
                        parsed_ans = row_parsed["parsed_answer"]
                        nat_min = row_parsed["nat_min"]
                        nat_max = row_parsed["nat_max"]
                        official_str = raw_ocr_k
                        verified = True

            sets_out[pset].append(
                {
                    "global_num": idx,
                    "display_qnum": display_qnum,
                    "question_type": qtype,
                    "marks": marks,
                    "parsed_answer": parsed_ans,
                    "official_key": official_str,
                    "nat_min": nat_min,
                    "nat_max": nat_max,
                    "verified": verified,
                }
            )
    return sets_out


def _import_2021_papers(db: Session, subjects_by_code: Dict[str, Subject]) -> None:
    qp_path = OFFICIAL_PDF_ROOT / "2021" / "CS.pdf"
    key_path = OFFICIAL_PDF_ROOT / "2021" / "CS_Keys.pdf"
    if not qp_path.exists() or not key_path.exists():
        return

    need_cs1 = db.query(PYQQuestion).filter(PYQQuestion.exam_year == 2021, PYQQuestion.paper_set == "CS1").count() < 60
    need_cs2 = db.query(PYQQuestion).filter(PYQQuestion.exam_year == 2021, PYQQuestion.paper_set == "CS2").count() < 60
    if not need_cs1 and not need_cs2:
        return

    keys_by_set = _parse_2021_answer_keys(key_path)
    doc = fitz.open(str(qp_path))

    # Session 1 divider is page 1 (idx 0), Session 2 divider is page 45 (idx 44)
    session_ranges = []
    if need_cs1:
        session_ranges.append(("CS1", range(1, 44)))
    if need_cs2:
        session_ranges.append(("CS2", range(45, len(doc))))

    fallback_subj_id = subjects_by_code["EM"].id

    for pset, page_range in session_ranges:
        source = db.query(PYQSource).filter(PYQSource.exam_year == 2021, PYQSource.paper_set == pset).first()
        if not source:
            continue

        media_root = Path(settings.MEDIA_DIR) / "imports" / f"official_2021_{pset}"
        media_root.mkdir(parents=True, exist_ok=True)
        page_imgs: List[Tuple[int, Path]] = []
        for pno in page_range:
            out_p = media_root / f"page_{pno+1}.png"
            if not out_p.exists():
                doc[pno].get_pixmap(dpi=130).save(str(out_p))
            page_imgs.append((pno, out_p))

        ocr_texts = ocr_images_windows([p for _, p in page_imgs])

        # Map each question (GA Q.1..10, CS Q.1..55 -> global 1..65) to page image & OCR text
        q_pages: Dict[int, List[Tuple[int, Path, str]]] = {}
        in_core_cs = False
        current_g = 1
        for pno, img_p in page_imgs:
            txt = ocr_texts.get(str(img_p.resolve()), "")
            if "CS, Set" in txt and "General Aptitude" not in txt and current_g >= 10:
                in_core_cs = True
            # Detect question header on page (Q.1..Q.55 or Q.I)
            found_nums = []
            for m in re.finditer(r"(?m)^Q[.\s]*(\d{1,2})\b(?![\s–-]+Q)", txt):
                n = int(m.group(1))
                if 1 <= n <= 55:
                    g = n if (not in_core_cs and n <= 10 and current_g <= 10) else (10 + n)
                    found_nums.append(g)
            if found_nums:
                current_g = found_nums[0]
                for g in found_nums:
                    q_pages.setdefault(g, []).append((pno, img_p, txt))
            else:
                q_pages.setdefault(current_g, []).append((pno, img_p, txt))

        for k_info in keys_by_set[pset]:
            g = k_info["global_num"]
            entries = q_pages.get(g, [])
            img_urls = [f"/media/imports/official_2021_{pset}/{e[1].name}" for e in entries[:2]]
            raw_txt = "\n".join(e[2] for e in entries).strip()
            q_text = raw_txt if raw_txt else f"GATE 2021 {pset} {k_info['display_qnum']} (see official scanned question image)."

            sec_hint = "GA" if g <= 10 else "CS"
            subj_id = guess_subject_id(q_text, subjects_by_code, k_info["display_qnum"], sec_hint) or fallback_subj_id

            _save_question_record(
                db=db,
                source=source,
                subject_id=subj_id,
                exam_year=2021,
                paper_set=pset,
                qnum=k_info["display_qnum"],
                qtype=k_info["question_type"],
                marks=k_info["marks"],
                question_text=q_text,
                options=[],
                image_urls=img_urls,
                ans=k_info["parsed_answer"],
                official_key_str=k_info["official_key"],
                nat_min=k_info["nat_min"],
                nat_max=k_info["nat_max"],
                is_mta=False,
                answer_verified=k_info["verified"],
                needs_review=not k_info["verified"],
            )
        db.commit()


def import_all_2020_to_2026_papers(db: Session, subjects_by_code: Dict[str, Subject]) -> None:
    # Digital papers (2026, 2025, 2024, 2023, 2022)
    digital_specs = [
        (2026, "CS1", "CS1.pdf", "CS1_Keys.pdf"),
        (2026, "CS2", "CS2.pdf", "CS2_Keys.pdf"),
        (2025, "CS1", "CS1.pdf", "CS1_Keys.pdf"),
        (2025, "CS2", "CS2.pdf", "CS2_Keys.pdf"),
        (2024, "CS1", "CS1.pdf", "CS1_Keys.pdf"),
        (2024, "CS2", "CS2.pdf", "CS2_Keys.pdf"),
        (2023, "CS", "CS.pdf", "CS_Keys.pdf"),
        (2022, "CS", "CS.pdf", "CS_Keys.pdf"),
    ]
    for yr, pset, qp_name, key_name in digital_specs:
        _import_digital_paper(
            db,
            subjects_by_code,
            yr,
            pset,
            OFFICIAL_PDF_ROOT / str(yr) / qp_name,
            OFFICIAL_PDF_ROOT / str(yr) / key_name,
        )

    # Scanned / hybrid official papers (2020 & 2021)
    _import_2020_paper(db, subjects_by_code)
    _import_2021_papers(db, subjects_by_code)
