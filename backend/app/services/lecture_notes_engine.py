import base64
import html
import io
import json
import re
import time
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import httpx
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import LectureNote, Subject, VideoLecture
from app.services.gate_notes_kb import GATE_NOTES_KB, resolve_kb_key


@dataclass
class YouTubeChapter:
    title: str
    start_seconds: int


@dataclass
class TranscriptSegment:
    start_seconds: int
    text: str


@dataclass
class YouTubeContext:
    chapters: List[YouTubeChapter]
    transcript: List[TranscriptSegment]
    video_title: Optional[str] = None


_CHAPTER_RE = re.compile(r"(?:^|\n)\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\s+[-–—:]?\s*([^\n]{3,90})")
_YT_CTX_CACHE: Dict[str, Tuple[float, YouTubeContext]] = {}
_YT_CTX_TTL_SECONDS = 1800.0


def _parse_hms_to_seconds(hours: Optional[str], minutes: str, seconds: str) -> int:
    h = int(hours) if hours else 0
    m = int(minutes)
    s = int(seconds)
    return h * 3600 + m * 60 + s


def extract_youtube_video_context(video_id: Optional[str]) -> YouTubeContext:
    """Best-effort extraction of public YouTube chapters and captions without blocking on failures."""
    if not video_id:
        return YouTubeContext(chapters=[], transcript=[])

    now_ts = time.monotonic()
    cached = _YT_CTX_CACHE.get(video_id)
    if cached and (now_ts - cached[0]) < _YT_CTX_TTL_SECONDS:
        return cached[1]

    chapters: List[YouTubeChapter] = []
    transcript: List[TranscriptSegment] = []
    video_title: Optional[str] = None

    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        }
        with httpx.Client(timeout=3.0, follow_redirects=True, headers=headers) as client:
            resp = client.get(f"https://www.youtube.com/watch?v={video_id}")
            if resp.status_code != 200:
                return YouTubeContext(chapters=[], transcript=[])
            page_html = resp.text

            m = re.search(r"ytInitialPlayerResponse\s*=\s*(\{.+?\});\s*(?:var|const|let|<)", page_html)
            if m:
                try:
                    player_data = json.loads(m.group(1))
                    vd = player_data.get("videoDetails") or {}
                    video_title = vd.get("title")
                    short_desc = vd.get("shortDescription") or ""
                    for match in _CHAPTER_RE.finditer(short_desc):
                        sec = _parse_hms_to_seconds(match.group(1), match.group(2), match.group(3))
                        chap_title = match.group(4).strip(" -–—:")
                        if chap_title:
                            chapters.append(YouTubeChapter(title=chap_title, start_seconds=sec))

                    captions_block = (
                        player_data.get("captions", {})
                        .get("playerCaptionsTracklistRenderer", {})
                        .get("captionTracks", [])
                    )
                    en_track = None
                    for tr in captions_block:
                        lang = (tr.get("languageCode") or "").lower()
                        if lang.startswith("en"):
                            en_track = tr
                            break
                    if not en_track and captions_block:
                        en_track = captions_block[0]

                    if en_track and en_track.get("baseUrl"):
                        cap_resp = client.get(en_track["baseUrl"])
                        if cap_resp.status_code == 200 and "<text" in cap_resp.text:
                            root = ET.fromstring(cap_resp.text)
                            for elem in root.findall("text"):
                                start_f = float(elem.attrib.get("start", "0"))
                                raw_txt = html.unescape("".join(elem.itertext())).replace("\n", " ").strip()
                                if raw_txt:
                                    transcript.append(
                                        TranscriptSegment(start_seconds=int(start_f), text=raw_txt)
                                    )
                except Exception:
                    pass
    except Exception:
        return YouTubeContext(chapters=[], transcript=[])

    # Deduplicate chapters keeping ascending order
    seen_sec = set()
    unique_chapters = []
    for c in sorted(chapters, key=lambda x: x.start_seconds):
        if c.start_seconds not in seen_sec:
            seen_sec.add(c.start_seconds)
            unique_chapters.append(c)

    ctx = YouTubeContext(chapters=unique_chapters, transcript=transcript, video_title=video_title)
    _YT_CTX_CACHE[video_id] = (time.monotonic(), ctx)
    return ctx


def _classify_transcript_chunk(text: str) -> Tuple[str, str]:
    low = text.lower()
    if any(k in low for k in ["formula", "equation", "equals", "ratio", "complexity", "o(", "theta", "log"]):
        return "formula", "Extracted Formula / Complexity"
    if any(k in low for k in ["trick", "shortcut", "remember", "shortcut", "hack", "quick", "easy way"]):
        return "trick", "Lecture Shortcut Mentioned"
    if any(k in low for k in ["careful", "mistake", "trap", "exception", "don't", "never", "note that"]):
        return "trap", "Important Caution / Edge Case"
    if any(k in low for k in ["difference", "versus", "vs", "compare", "whereas"]):
        return "comparison", "Key Distinction"
    return "remember", "Lecture Key Point"


def _summarize_transcript_segments(
    transcript: List[TranscriptSegment],
    chapters: List[YouTubeChapter],
    max_notes: int = 8,
) -> List[Dict[str, Any]]:
    """Extract high-signal timestamped notes from raw transcript segments if available."""
    if not transcript:
        return []

    # Bucket transcript into ~6-8 windows
    total_end = max(t.start_seconds for t in transcript) + 1
    bucket_size = max(120, total_end // max_notes)
    buckets: Dict[int, List[TranscriptSegment]] = {}
    for seg in transcript:
        b = seg.start_seconds // bucket_size
        buckets.setdefault(b, []).append(seg)

    signal_keywords = [
        "formula", "trick", "important", "remember", "complexity", "theorem",
        "always", "never", "deadlock", "normal", "key", "algorithm", "matrix",
        "eigen", "probability", "integral", "cache", "pipeline", "tcp", "ip",
        "grammar", "turing", "decidable", "pointer", "recursion", "tree", "heap",
    ]

    extracted: List[Dict[str, Any]] = []
    for idx in sorted(buckets.keys())[:max_notes]:
        segs = buckets[idx]
        start_sec = segs[0].start_seconds
        # Pick highest-signal sentences
        scored: List[Tuple[int, str]] = []
        joined = " ".join(s.text for s in segs)
        sentences = re.split(r"(?<=[.!?])\s+|\s{2,}", joined)
        for sent in sentences:
            clean = sent.strip()
            if len(clean) < 25 or len(clean) > 220:
                continue
            low = clean.lower()
            score = sum(1 for kw in signal_keywords if kw in low)
            if score > 0:
                scored.append((score, clean))
        scored.sort(key=lambda x: x[0], reverse=True)
        chosen = [s[1] for s in scored[:3]]
        if not chosen:
            continue

        # Match nearest chapter name if available
        topic_name = "Video Segment Highlight"
        for ch in chapters:
            if ch.start_seconds <= start_sec + 30:
                topic_name = ch.title

        cat, title_prefix = _classify_transcript_chunk(" ".join(chosen))
        extracted.append(
            {
                "timestamp_seconds": start_sec,
                "end_timestamp_seconds": start_sec + bucket_size,
                "topic_name": topic_name,
                "category": cat,
                "title": f"{title_prefix}: {topic_name}",
                "highlight_formula": None,
                "content": "\n".join(f"• {c}" for c in chosen),
                "source_type": "auto_transcript",
            }
        )
    return extracted


def _try_llm_notes_from_transcript(
    lecture_title: str,
    subject_name: str,
    transcript: List[TranscriptSegment],
    chapters: List[YouTubeChapter],
) -> Optional[List[Dict[str, Any]]]:
    """Optional LLM synthesis when GEMINI_API_KEY or OPENAI_API_KEY is configured."""
    settings = get_settings()
    if not transcript and not chapters:
        return None
    if not settings.GEMINI_API_KEY and not settings.OPENAI_API_KEY:
        return None

    # Compact transcript sample (up to ~8000 chars) with timestamps
    lines: List[str] = []
    if chapters:
        lines.append("CHAPTERS: " + "; ".join(f"[{c.start_seconds}s] {c.title}" for c in chapters[:25]))
    step = max(1, len(transcript) // 80)
    for seg in transcript[::step]:
        lines.append(f"[{seg.start_seconds}s] {seg.text}")
    context_text = "\n".join(lines)[:9000]

    prompt = (
        f"You are an expert GATE CS 2027 short-notes maker. Create 6-10 ultra-crisp, high-yield short notes "
        f"for the lecture '{lecture_title}' ({subject_name}) from the following timestamped context.\n"
        "Return ONLY valid JSON array of objects with keys: "
        "timestamp_seconds (int), topic_name (str), category (one of: formula, trick, remember, trap, comparison), "
        "title (str), highlight_formula (str or null, concise formula/rule), content (str with • bullet lines, using $...$ for math).\n\n"
        f"{context_text}"
    )

    try:
        if settings.GEMINI_API_KEY:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.0-flash:generateContent?key={settings.GEMINI_API_KEY}"
            )
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
            }
            with httpx.Client(timeout=15.0) as client:
                r = client.post(url, json=payload)
                if r.status_code == 200:
                    data = r.json()
                    raw = data["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(raw)
                    if isinstance(parsed, list) and parsed:
                        return _normalize_llm_items(parsed)

        if settings.OPENAI_API_KEY:
            payload = {
                "model": "gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            }
            with httpx.Client(timeout=15.0) as client:
                r = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json=payload,
                )
                if r.status_code == 200:
                    raw = r.json()["choices"][0]["message"]["content"]
                    raw = re.sub(r"^```json\s*|\s*```$", "", raw.strip())
                    parsed = json.loads(raw)
                    if isinstance(parsed, list) and parsed:
                        return _normalize_llm_items(parsed)
    except Exception:
        return None
    return None


def _normalize_llm_items(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    valid_cats = {"formula", "trick", "remember", "trap", "comparison"}
    normalized: List[Dict[str, Any]] = []
    for item in items:
        cat = str(item.get("category", "remember")).lower()
        if cat not in valid_cats:
            cat = "remember"
        ts = max(0, int(item.get("timestamp_seconds", 0)))
        normalized.append(
            {
                "timestamp_seconds": ts,
                "end_timestamp_seconds": None,
                "topic_name": str(item.get("topic_name", "Key Topic"))[:250],
                "category": cat,
                "title": str(item.get("title", "Short Note"))[:250],
                "highlight_formula": item.get("highlight_formula"),
                "content": str(item.get("content", "")).strip() or "• Review this concept carefully.",
                "source_type": "auto_ai",
            }
        )
    return normalized


_CHAPTER_STOPWORDS = {
    "about", "basics", "basic", "concept", "concepts", "control", "conversion",
    "design", "form", "forms", "intro", "introduction", "model", "models",
    "overview", "part", "practice", "problem", "problems", "properties",
    "queries", "query", "rule", "rules", "shortcut", "shortcuts", "summary",
    "system", "systems", "theory", "trap", "traps", "trick", "tricks",
    "types", "using", "video", "with",
}

_SHORT_DOMAIN_TOKENS = {
    "1nf", "2nf", "3nf", "2pl", "alu", "avl", "bfs", "bcnf", "bst", "cfg",
    "cpu", "dag", "dbms", "dfa", "dfs", "dp", "er", "fd", "io", "ip", "ir",
    "ll", "lr", "mst", "nat", "nfa", "np", "os", "pda", "ra", "ram", "sql",
    "ssa", "tcp", "tm", "trc", "udp",
}


def _extract_topic_tokens(text: str) -> List[str]:
    tokens = [w for w in re.split(r"[^a-z0-9]+", text.lower()) if w]
    result: List[str] = []
    for tok in tokens:
        if tok in _CHAPTER_STOPWORDS:
            continue
        if len(tok) >= 4 or tok in _SHORT_DOMAIN_TOKENS:
            result.append(tok)
    return result


def _align_timestamp_to_chapters(
    fraction: float,
    topic_name: str,
    title: str,
    duration_seconds: int,
    chapters: List[YouTubeChapter],
) -> int:
    """Align a curated note's timestamp to the best-matching YouTube chapter, else proportional duration."""
    if chapters:
        topic_tokens = _extract_topic_tokens(topic_name)
        title_tokens = _extract_topic_tokens(title)
        best_score = 0
        best_start: Optional[int] = None

        for ch in chapters:
            ch_words = set(re.split(r"[^a-z0-9]+", ch.title.lower()))
            ch_low = ch.title.lower()
            score = 0
            for kw in topic_tokens:
                if kw in ch_words or (len(kw) >= 5 and kw in ch_low):
                    score += 3
            for kw in title_tokens:
                if kw not in topic_tokens and (kw in ch_words or (len(kw) >= 5 and kw in ch_low)):
                    score += 1
            if score > best_score:
                best_score = score
                best_start = ch.start_seconds

        if best_score >= 3 and best_start is not None:
            return best_start

    effective_duration = duration_seconds if duration_seconds > 0 else 3600
    return int(round(fraction * effective_duration))


def generate_and_store_lecture_notes(
    db: Session,
    user_id: str,
    lecture: VideoLecture,
    subject: Subject,
    force_regenerate: bool = False,
) -> Tuple[List[LectureNote], str]:
    """Generate (or retrieve) timestamped colorful short notes for a lecture and user."""
    existing = (
        db.query(LectureNote)
        .filter(LectureNote.user_id == user_id, LectureNote.lecture_id == lecture.id)
        .order_by(LectureNote.timestamp_seconds.asc(), LectureNote.display_order.asc())
        .all()
    )
    if existing and not force_regenerate:
        mode = existing[0].source_type
        return existing, mode

    # Preserve custom notes and starred titles when regenerating
    starred_titles = {n.title for n in existing if n.is_starred}
    if force_regenerate:
        (
            db.query(LectureNote)
            .filter(
                LectureNote.user_id == user_id,
                LectureNote.lecture_id == lecture.id,
                LectureNote.source_type != "user_custom",
            )
            .delete(synchronize_session=False)
        )
        db.flush()

    yt_ctx = extract_youtube_video_context(lecture.youtube_video_id)
    effective_duration = lecture.duration_seconds if lecture.duration_seconds > 0 else 3600

    generated_items: Optional[List[Dict[str, Any]]] = None
    generation_mode = "auto_curated"

    # 1. Try optional LLM synthesis if API key is configured and transcript/chapters exist
    llm_items = _try_llm_notes_from_transcript(
        lecture_title=lecture.title,
        subject_name=subject.name,
        transcript=yt_ctx.transcript,
        chapters=yt_ctx.chapters,
    )
    if llm_items:
        generated_items = llm_items
        generation_mode = "auto_ai"
    else:
        # 2. Build rich curated GATE CS knowledge notes aligned to chapters/duration
        kb_key = resolve_kb_key(subject.code, lecture.title)
        kb_pack = GATE_NOTES_KB.get(kb_key, GATE_NOTES_KB["GA"])
        curated_items: List[Dict[str, Any]] = []
        for i, item in enumerate(kb_pack):
            ts = _align_timestamp_to_chapters(
                item["fraction"], item["topic_name"], item["title"], effective_duration, yt_ctx.chapters
            )
            next_frac = kb_pack[i + 1]["fraction"] if i + 1 < len(kb_pack) else 1.0
            end_ts = int(round(next_frac * effective_duration))
            curated_items.append(
                {
                    "timestamp_seconds": ts,
                    "end_timestamp_seconds": max(ts + 60, end_ts),
                    "topic_name": item["topic_name"],
                    "category": item["category"],
                    "title": item["title"],
                    "highlight_formula": item.get("highlight_formula"),
                    "content": item["content"],
                    "source_type": "auto_curated",
                }
            )

        # 3. For custom URL slots or videos with extracted transcripts, enrich with transcript highlights
        if lecture.is_custom_url_slot and yt_ctx.transcript:
            tx_notes = _summarize_transcript_segments(yt_ctx.transcript, yt_ctx.chapters, max_notes=5)
            if tx_notes:
                curated_items.extend(tx_notes)
                generation_mode = "auto_transcript+curated"

        generated_items = curated_items

    # Sort by timestamp and insert
    generated_items.sort(key=lambda x: x["timestamp_seconds"])
    for idx, item in enumerate(generated_items):
        note = LectureNote(
            user_id=user_id,
            lecture_id=lecture.id,
            topic_name=item["topic_name"],
            category=item["category"],
            title=item["title"],
            content=item["content"],
            highlight_formula=item.get("highlight_formula"),
            timestamp_seconds=item["timestamp_seconds"],
            end_timestamp_seconds=item.get("end_timestamp_seconds"),
            source_type=item["source_type"],
            is_starred=item["title"] in starred_titles,
            display_order=idx,
        )
        db.add(note)

    db.commit()
    all_notes = (
        db.query(LectureNote)
        .filter(LectureNote.user_id == user_id, LectureNote.lecture_id == lecture.id)
        .order_by(LectureNote.timestamp_seconds.asc(), LectureNote.display_order.asc())
        .all()
    )
    return all_notes, generation_mode


def _save_screen_frame_image(image_data_url: str, lecture_id: int) -> Tuple[Optional[str], Optional[bytes], Optional[Path]]:
    """Decode a base64 data URL, resize/compress to JPEG, and persist under MEDIA_DIR/note_frames."""
    m = re.match(r"^data:image/(?:jpeg|jpg|png|webp);base64,(.+)$", image_data_url.strip(), re.IGNORECASE | re.DOTALL)
    if not m:
        return None, None, None
    try:
        raw_bytes = base64.b64decode(m.group(1), validate=True)
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        max_w = 1024
        if img.width > max_w:
            new_h = max(1, int(round(img.height * (max_w / img.width))))
            img = img.resize((max_w, new_h), Image.Resampling.LANCZOS)
        out_buf = io.BytesIO()
        img.save(out_buf, format="JPEG", quality=82, optimize=True)
        jpeg_bytes = out_buf.getvalue()

        settings = get_settings()
        rel_dir = Path("note_frames") / str(lecture_id)
        abs_dir = Path(settings.MEDIA_DIR) / rel_dir
        abs_dir.mkdir(parents=True, exist_ok=True)
        filename = f"frame_{uuid.uuid4().hex[:12]}.jpg"
        abs_path = abs_dir / filename
        abs_path.write_bytes(jpeg_bytes)
        public_url = f"/media/note_frames/{lecture_id}/{filename}"
        return public_url, jpeg_bytes, abs_path
    except Exception:
        return None, None, None


def _try_vision_ai_on_frame(
    jpeg_bytes: bytes,
    lecture_title: str,
    subject_name: str,
    timestamp_seconds: int,
    chapter_hint: Optional[str],
    ocr_text: Optional[str],
    vision_api_key: Optional[str],
    vision_provider: str = "auto",
) -> Optional[Dict[str, Any]]:
    """Use Gemini Vision or OpenAI Vision to extract formulas, tricks, and key points visible on screen."""
    settings = get_settings()
    explicit_key = (vision_api_key or "").strip()

    use_openai = False
    api_key = ""
    if explicit_key:
        if vision_provider == "openai" or (vision_provider == "auto" and explicit_key.startswith("sk-")):
            use_openai = True
            api_key = explicit_key
        else:
            api_key = explicit_key
    elif vision_provider == "openai" and settings.OPENAI_API_KEY:
        use_openai = True
        api_key = settings.OPENAI_API_KEY
    elif settings.GEMINI_API_KEY:
        api_key = settings.GEMINI_API_KEY
    elif settings.OPENAI_API_KEY:
        use_openai = True
        api_key = settings.OPENAI_API_KEY

    if not api_key:
        return None

    h = timestamp_seconds // 3600
    m = (timestamp_seconds % 3600) // 60
    s = timestamp_seconds % 60
    ts_str = f"{h:02d}:{m:02d}:{s:02d}"
    hint_parts = [f"Lecture: {lecture_title} ({subject_name})", f"Timestamp: {ts_str}"]
    if chapter_hint:
        hint_parts.append(f"Current Chapter: {chapter_hint}")
    if ocr_text and ocr_text.strip():
        hint_parts.append(f"OCR hint:\n{ocr_text.strip()[:1200]}")

    prompt = (
        "You are a GATE CS short-notes maker watching a lecture slide/board in real time.\n"
        + "\n".join(hint_parts)
        + "\n\nInspect the attached video frame carefully. Extract everything important shown on screen "
        "(formulas, short tricks, theorems, algorithms, SQL/code rules, edge cases, comparisons).\n"
        "Return ONLY valid JSON with keys:\n"
        "- should_create (boolean: false ONLY if the screen has no educational content like a blank transition or only a talking head)\n"
        "- category (one of: formula, trick, remember, trap, comparison)\n"
        "- topic_name (short 2-5 word topic)\n"
        "- title (crisp 3-8 word note title)\n"
        "- highlight_formula (string or null: exact main formula/rule visible on screen using $...$ math)\n"
        "- content (string: 2-5 ultra-crisp bullet points starting with '• ', using **bold** and $...$ math)"
    )

    b64_img = base64.b64encode(jpeg_bytes).decode("ascii")
    try:
        if not use_openai:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.0-flash:generateContent?key={api_key}"
            )
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {"inlineData": {"mimeType": "image/jpeg", "data": b64_img}},
                        ]
                    }
                ],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.15},
            }
            with httpx.Client(timeout=18.0) as client:
                r = client.post(url, json=payload)
                if r.status_code == 200:
                    raw = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    parsed = json.loads(raw)
                    if isinstance(parsed, dict):
                        return parsed
        else:
            payload = {
                "model": "gpt-4o-mini",
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"},
                            },
                        ],
                    }
                ],
                "temperature": 0.15,
            }
            with httpx.Client(timeout=18.0) as client:
                r = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json=payload,
                )
                if r.status_code == 200:
                    raw = r.json()["choices"][0]["message"]["content"]
                    raw = re.sub(r"^```json\s*|\s*```$", "", raw.strip())
                    parsed = json.loads(raw)
                    if isinstance(parsed, dict):
                        return parsed
    except Exception:
        return None
    return None


def _build_note_from_ocr_text(
    ocr_text: str,
    lecture_title: str,
    timestamp_seconds: int,
    chapter_hint: Optional[str],
    force_capture: bool,
) -> Optional[Dict[str, Any]]:
    """Structure raw on-screen OCR text into a concise colorful short note without requiring external API keys."""
    raw_lines = [re.sub(r"\s+", " ", ln).strip(" -|•·\t") for ln in (ocr_text or "").splitlines()]
    clean_lines: List[str] = []
    seen_low = set()
    for ln in raw_lines:
        # Keep lines with at least 3 alphanumeric chars and avoid YouTube UI chrome noise
        alnum = re.findall(r"[A-Za-z0-9]", ln)
        if len(alnum) < 4:
            continue
        low = ln.lower()
        if any(noise in low for noise in ["subscribe", "watch on youtube", "share", "copy link", "skip ad", "playback speed"]):
            continue
        if low in seen_low:
            continue
        seen_low.add(low)
        clean_lines.append(ln)

    combined_chars = sum(len(re.findall(r"[A-Za-z0-9]", ln)) for ln in clean_lines)
    if combined_chars < 12 and not force_capture:
        return None

    h = timestamp_seconds // 3600
    m = (timestamp_seconds % 3600) // 60
    s = timestamp_seconds % 60
    ts_str = f"{h:02d}:{m:02d}:{s:02d}"

    topic_name = chapter_hint or lecture_title
    formula_line: Optional[str] = None
    for ln in clean_lines:
        if any(sym in ln for sym in ["=", "->", "=>", "<=", ">=", "O(", "Theta(", "log(", "mod ", "∪", "∩", "∑"]):
            if 6 <= len(ln) <= 140:
                formula_line = ln
                break

    joined_low = " ".join(clean_lines).lower()
    if formula_line or any(k in joined_low for k in ["formula", "theorem", "complexity", "equation"]):
        category = "formula"
    elif any(k in joined_low for k in ["trick", "shortcut", "quick", "easy", "hack"]):
        category = "trick"
    elif any(k in joined_low for k in ["trap", "mistake", "careful", "exception", "never", "note:"]):
        category = "trap"
    elif any(k in joined_low for k in [" vs ", "versus", "difference", "compare"]):
        category = "comparison"
    else:
        category = "remember"

    if clean_lines:
        first = clean_lines[0]
        title = first[:90] if 8 <= len(first) <= 90 else f"On-Screen Capture: {topic_name[:50]}"
        bullet_candidates = [ln for ln in clean_lines[:6] if ln != formula_line][:5]
        if not bullet_candidates:
            bullet_candidates = clean_lines[:4]
        content = "\n".join(f"• {ln}" for ln in bullet_candidates)
    else:
        title = f"Captured Slide @ {ts_str}"
        content = f"• Visual slide/board snapshot captured at `{ts_str}` during **{topic_name}**."

    return {
        "category": category,
        "topic_name": topic_name[:250],
        "title": title[:250],
        "highlight_formula": formula_line,
        "content": content,
    }


def capture_note_from_screen_frame(
    db: Session,
    user_id: str,
    lecture: VideoLecture,
    subject: Subject,
    timestamp_seconds: int,
    image_data_url: str,
    ocr_text: Optional[str] = None,
    vision_api_key: Optional[str] = None,
    vision_provider: str = "auto",
    force_capture: bool = False,
) -> Tuple[bool, str, Optional[LectureNote]]:
    """Analyze a live video frame from the user's screen and create a timestamped short-note card."""
    if not force_capture:
        nearby = (
            db.query(LectureNote)
            .filter(
                LectureNote.user_id == user_id,
                LectureNote.lecture_id == lecture.id,
                LectureNote.source_type == "auto_screen",
                LectureNote.timestamp_seconds >= max(0, timestamp_seconds - 12),
                LectureNote.timestamp_seconds <= timestamp_seconds + 12,
            )
            .first()
        )
        if nearby:
            return False, "Recent screen note already captured for this moment.", None

    public_url, jpeg_bytes, abs_path = _save_screen_frame_image(image_data_url, lecture.id)
    if not public_url or not jpeg_bytes:
        return False, "Invalid screen frame image data.", None

    # Find nearest chapter title if available
    chapter_hint: Optional[str] = None
    yt_ctx = extract_youtube_video_context(lecture.youtube_video_id)
    for ch in yt_ctx.chapters:
        if ch.start_seconds <= timestamp_seconds + 15:
            chapter_hint = ch.title

    ai_result = _try_vision_ai_on_frame(
        jpeg_bytes=jpeg_bytes,
        lecture_title=lecture.title,
        subject_name=subject.name,
        timestamp_seconds=timestamp_seconds,
        chapter_hint=chapter_hint,
        ocr_text=ocr_text,
        vision_api_key=vision_api_key,
        vision_provider=vision_provider,
    )

    valid_cats = {"formula", "trick", "remember", "trap", "comparison"}
    structured: Optional[Dict[str, Any]] = None
    if ai_result is not None:
        if ai_result.get("should_create") is False and not force_capture:
            if abs_path and abs_path.exists():
                abs_path.unlink(missing_ok=True)
            return False, "No new slide or formula detected on screen yet.", None
        cat = str(ai_result.get("category", "remember")).lower()
        if cat not in valid_cats:
            cat = "remember"
        structured = {
            "category": cat,
            "topic_name": str(ai_result.get("topic_name") or chapter_hint or lecture.title)[:250],
            "title": str(ai_result.get("title") or f"Screen Note @ {timestamp_seconds}s")[:250],
            "highlight_formula": ai_result.get("highlight_formula"),
            "content": str(ai_result.get("content") or "").strip() or "• Captured from video screen.",
        }
    else:
        structured = _build_note_from_ocr_text(
            ocr_text=ocr_text or "",
            lecture_title=lecture.title,
            timestamp_seconds=timestamp_seconds,
            chapter_hint=chapter_hint,
            force_capture=force_capture,
        )
        if structured is None:
            if abs_path and abs_path.exists():
                abs_path.unlink(missing_ok=True)
            return False, "No readable slide text detected yet; waiting for next slide change.", None

    note = LectureNote(
        user_id=user_id,
        lecture_id=lecture.id,
        topic_name=structured["topic_name"],
        category=structured["category"],
        title=structured["title"],
        content=structured["content"],
        highlight_formula=structured.get("highlight_formula"),
        image_url=public_url,
        timestamp_seconds=timestamp_seconds,
        source_type="auto_screen",
        is_starred=False,
        display_order=500,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return True, "Captured short note from screen.", note
