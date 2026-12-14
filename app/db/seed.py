"""Realistic Ho Chi Minh City primary classroom seed data for immediate hackathon demo."""

from __future__ import annotations

import json
import sqlite3
from typing import Dict, List, Tuple

from app.config import AUDIO_DIR
from app.db.database import append_audit_log, get_conn, init_db
from app.engine.alignment import HypothesisWord, align_and_score
from app.engine.vietnamese_phonology import tokenize_vietnamese
from app.services.audio_synth import synthesize_reading_wav


PASSAGES_SEED = [
    {
        "title": "Buổi sáng ở vườn nhà",
        "grade": 1,
        "semester": 2,
        "difficulty_level": "Grade 1 · Sem 2",
        "text_vi": (
            "Sáng sớm bé dậy đi ra vườn nhà. Gió nhẹ thổi qua hàng hoa đỏ. "
            "Mẹ hỏi bé có thích uống sữa ấm không. Bé cười ngoan rồi về bàn học bài mới."
        ),
        "text_ko_summary": "이른 아침 아이가 집 정원에 나가 꽃과 바람을 보고, 엄마와 따뜻한 우유 이야기를 나눈 뒤 공부하러 돌아오는 1학년 2학기 기초 낭독 지문입니다.",
        "target_phonemes": ["hỏi/ngã", "v/d/gi", "s/x", "vần oa/ươn"],
    },
    {
        "title": "Chiều về bên dòng sông",
        "grade": 2,
        "semester": 1,
        "difficulty_level": "Grade 2 · Sem 1",
        "text_vi": (
            "Chiều nay nắng dịu, Minh theo ông về thăm vườn bưởi bên bờ sông. "
            "Gió thổi mát rượi làm lá xanh khẽ rung. Ông nghỉ chân dưới gốc cây, hỏi cháu chuyện lớp học. "
            "Minh kể bạn Lan quên mang sách toán nhưng cả tổ vẫn vui vẻ chia nhau học bài. "
            "Ông cười hiền, bảo cháu ngoan lắm rồi mua cho hai ông cháu hộp sữa tươi trên đường về nhà."
        ),
        "text_ko_summary": "오후에 민이가 할아버지와 강가 자몽 과수원에 다녀오며 학교 친구 이야기를 나누는 2학년 1학기 대표 스크리닝 지문입니다. 남부 방언 요소(về, gió, nghỉ, hỏi, sữa)와 성조·운·초성 오류 탐지 포인트를 고루 포함합니다.",
        "target_phonemes": ["hỏi/ngã (nghỉ, hỏi)", "v/d/gi (về, gió, vườn)", "tr/ch", "s/x (sông, sách, sữa)", "vần uôi/ên"],
    },
    {
        "title": "Đêm trăng trung thu ở xóm nhỏ",
        "grade": 2,
        "semester": 2,
        "difficulty_level": "Grade 2 · Sem 2",
        "text_vi": (
            "Trăng rằm tháng tám sáng tỏ khắp sân trường. Các bạn nhỏ rước đèn ông sao chạy quanh vườn hoa. "
            "Cô giáo hỏi ai thuộc bài thơ về chị Hằng. Bé Hà mạnh dạn đọc to, giọng trong trẻo giữa tiếng vỗ tay giòn giã."
        ),
        "text_ko_summary": "중추절 보름달 아래 학교 운동장에서 등불을 들고 시를 낭송하는 2학년 2학기 지문입니다.",
        "target_phonemes": ["tr/ch (trăng, trường, trẻo)", "s/x (sáng, sân, sao, xóm)", "hỏi/ngã (nhỏ, hỏi, giã)"],
    },
    {
        "title": "Người bạn mới ở thư viện",
        "grade": 3,
        "semester": 1,
        "difficulty_level": "Grade 3 · Sem 1",
        "text_vi": (
            "Giờ ra chơi, Nam ghé thư viện tìm cuốn truyện về biển đảo Việt Nam. "
            "Gần cửa sổ, một bạn gái đang chăm chú vẽ con tàu vượt sóng lớn. "
            "Nam khẽ hỏi tên bức tranh, bạn mỉm cười bảo đó là ước mơ làm thủy thủ để giữ gìn quê hương."
        ),
        "text_ko_summary": "쉬는 시간 도서관에서 베트남 바다에 관한 책을 찾다 새 친구와 꿈을 나누는 3학년 1학기 지문입니다.",
        "target_phonemes": ["gi/d/v (giờ, giữ, vẽ, vượt)", "hỏi/ngã (biển, đảo, hỏi, mỉm)", "vần uyên/ươc"],
    },
]

STUDENTS_SEED = [
    ("Nguyễn Minh Khang", "HS-2A-01", "Chị Nguyễn Thị Lan", "0903-112-845"),
    ("Trần Bảo Ngọc", "HS-2A-02", "Anh Trần Văn Hùng", "0908-224-510"),
    ("Lê Hoàng Phúc", "HS-2A-03", "Chị Phạm Thu Thảo", "0912-339-702"),
    ("Phạm Gia Hân", "HS-2A-04", "Anh Phạm Quốc Tuấn", "0938-445-190"),
    ("Võ Nhật Minh", "HS-2A-05", "Chị Võ Ngọc Diệp", "0977-512-334"),
    ("Đặng Khánh Vy", "HS-2A-06", "Anh Đặng Minh Trí", "0909-678-219"),
    ("Bùi Tuấn Kiệt", "HS-2A-07", "Chị Bùi Thị Hoa", "0918-741-983"),
    ("Huỳnh Thảo Nhi", "HS-2A-08", "Anh Huỳnh Thanh Sơn", "0932-890-456"),
]


def _build_custom_hyp_words(
    passage_text: str,
    replacements: Dict[str, str],
    omit_indices: Tuple[int, ...] = (),
    self_correct_index: int | None = None,
    duration_sec: float = 52.0,
) -> List[HypothesisWord]:
    """Generate deterministic word-level ASR output with exact timestamps."""
    ref_tokens = tokenize_vietnamese(passage_text)
    total = max(len(ref_tokens), 1)
    slot_ms = int((duration_sec * 1000) / (total + 1))
    cursor = 180
    words: List[HypothesisWord] = []

    for idx, tok in enumerate(ref_tokens):
        if idx in omit_indices:
            cursor += int(slot_ms * 0.45)
            continue

        low = tok.lower()
        if self_correct_index is not None and idx == self_correct_index:
            # Child stumbles on tone then self-corrects cleanly!
            stumble = "chuyện" if low != "chuyện" else "chuyên"
            if low == "học":
                stumble = "họp"
            elif low == "vườn":
                stumble = "vươn"
            elif low == "người":
                stumble = "ngươi"
            else:
                stumble = low[:-1] + "a" if len(low) > 2 else low
            dur1 = max(240, int(slot_ms * 0.42))
            words.append(HypothesisWord(word=stumble, start_ms=cursor, end_ms=cursor + dur1, confidence=0.73))
            cursor += dur1 + 95
            dur2 = max(300, int(slot_ms * 0.62))
            words.append(HypothesisWord(word=tok, start_ms=cursor, end_ms=cursor + dur2, confidence=0.95))
            cursor += dur2 + 80
            continue

        spoken = replacements.get(low, tok)
        if tok and tok[0].isupper() and spoken:
            spoken = spoken[0].upper() + spoken[1:]
        dur = max(270, int(slot_ms * (0.78 + (idx % 3) * 0.07)))
        conf = 0.96 if spoken.lower() == low else 0.85
        words.append(HypothesisWord(word=spoken, start_ms=cursor, end_ms=cursor + dur, confidence=conf))
        cursor += dur + 75

    return words


def _insert_session(
    conn: sqlite3.Connection,
    *,
    student_id: int,
    passage_id: int,
    passage_text: str,
    grade: int,
    semester: int,
    dialect_profile: str,
    duration_sec: float,
    hyp_words: List[HypothesisWord],
    created_at: str,
    status: str = "reviewed",
    audio_tag: str = "seed",
    teacher_name: str = "Cô Nguyễn Thị Mai",
) -> int:
    aligned, metrics = align_and_score(
        passage_text=passage_text,
        hyp_words=hyp_words,
        duration_sec=duration_sec,
        dialect_profile=dialect_profile,
        grade=grade,
        semester=semester,
    )
    transcript = " ".join(w.word for w in hyp_words)

    cur = conn.execute(
        """
        INSERT INTO screening_sessions (
            student_id, passage_id, dialect_profile, duration_sec, audio_filename,
            asr_provider, raw_transcript, wcpm, accuracy_pct, risk_band,
            effective_correct_count, total_ref_words, dialect_excluded_count,
            self_correction_count, error_summary_json, status, created_at, reviewed_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            student_id,
            passage_id,
            dialect_profile,
            duration_sec,
            None,
            "mock-vi-asr-v1",
            transcript,
            metrics.wcpm,
            metrics.accuracy_pct,
            metrics.risk_band,
            metrics.effective_correct_count,
            metrics.total_ref_words,
            metrics.dialect_excluded_count,
            metrics.self_correction_count,
            json.dumps(metrics.error_counts, ensure_ascii=False),
            status,
            created_at,
            created_at if status == "reviewed" else None,
        ),
    )
    session_id = int(cur.lastrowid)

    # Synthesize real playable WAV audio file synchronized to word timestamps
    audio_filename = f"session_{session_id}_{audio_tag}.wav"
    audio_path = AUDIO_DIR / audio_filename
    synthesize_reading_wav(audio_path, hyp_words, duration_sec)
    conn.execute(
        "UPDATE screening_sessions SET audio_filename = ? WHERE id = ?",
        (audio_filename, session_id),
    )

    for tok in aligned:
        conn.execute(
            """
            INSERT INTO token_alignments (
                session_id, seq_index, ref_word, hyp_word, start_ms, end_ms,
                asr_confidence, auto_category, dialect_rule_code,
                teacher_override_category, effective_category, teacher_note,
                ref_phonology_json, hyp_phonology_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                tok.seq_index,
                tok.ref_word,
                tok.hyp_word,
                tok.start_ms,
                tok.end_ms,
                tok.asr_confidence,
                tok.auto_category,
                tok.dialect_rule_code,
                tok.teacher_override_category,
                tok.effective_category,
                tok.teacher_note,
                json.dumps(tok.ref_phonology, ensure_ascii=False) if tok.ref_phonology else None,
                json.dumps(tok.hyp_phonology, ensure_ascii=False) if tok.hyp_phonology else None,
            ),
        )

    append_audit_log(
        conn,
        session_id=session_id,
        actor_name="Đọc Rõ AI Engine (mock-vi-asr-v1)",
        action_type="session_scored",
        previous_value=None,
        new_value={
            "dialect_profile": dialect_profile,
            "wcpm": metrics.wcpm,
            "accuracy_pct": metrics.accuracy_pct,
            "risk_band": metrics.risk_band,
            "dialect_excluded_count": metrics.dialect_excluded_count,
        },
        reason="Đã căn chỉnh tiếng Việt và chấm điểm tự động qua bộ lọc phương ngữ",
        created_at=created_at,
    )

    if status == "reviewed":
        append_audit_log(
            conn,
            session_id=session_id,
            actor_name=teacher_name,
            action_type="teacher_verified",
            previous_value={"status": "pending_review"},
            new_value={"status": "reviewed", "wcpm": metrics.wcpm, "risk_band": metrics.risk_band},
            reason="Giáo viên nghe lại bản ghi và xác nhận phán định",
            created_at=created_at,
        )

    return session_id


def seed_if_empty() -> None:
    """Populate database with rich Ho Chi Minh City Grade 2 classroom demo data if empty."""
    init_db()
    with get_conn() as conn:
        existing = conn.execute("SELECT COUNT(*) AS cnt FROM classrooms").fetchone()["cnt"]
        if existing > 0:
            return

        # 1. Classroom
        cur = conn.execute(
            """
            INSERT INTO classrooms (name, grade, semester, school_name, dialect_profile, teacher_name, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "2A",
                2,
                1,
                "Trường Tiểu học Nguyễn Bỉnh Khiêm (Q.1, TP.HCM)",
                "south_hcm",
                "Cô Nguyễn Thị Mai",
                "2026-09-05T08:00:00Z",
            ),
        )
        classroom_id = int(cur.lastrowid)

        # 2. Passages
        passage_ids: List[int] = []
        for p in PASSAGES_SEED:
            wc = len(tokenize_vietnamese(p["text_vi"]))
            pcur = conn.execute(
                """
                INSERT INTO passages (title, grade, semester, word_count, text_vi, text_ko_summary, difficulty_level, target_phonemes_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    p["title"],
                    p["grade"],
                    p["semester"],
                    wc,
                    p["text_vi"],
                    p["text_ko_summary"],
                    p["difficulty_level"],
                    json.dumps(p["target_phonemes"], ensure_ascii=False),
                ),
            )
            passage_ids.append(int(pcur.lastrowid))

        # 3. Students
        student_ids: List[int] = []
        for name, code, parent_name, phone in STUDENTS_SEED:
            scur = conn.execute(
                """
                INSERT INTO students (classroom_id, full_name, student_code, preferred_dialect_override, parent_name, parent_zalo_phone, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (classroom_id, name, code, None, parent_name, phone, "2026-09-05T08:15:00Z"),
            )
            student_ids.append(int(scur.lastrowid))

        main_passage = PASSAGES_SEED[1]  # Grade 2 Sem 1 ("Chiều về bên dòng sông")
        main_pid = passage_ids[1]
        p_text = main_passage["text_vi"]

        # 4. Flagship Demo Student: Nguyễn Minh Khang (3 monthly sessions showing steady progress!)
        # Oct 2026 (at_risk -> 31 WCPM, 83%)
        khang_oct = _build_custom_hyp_words(
            p_text,
            replacements={
                "về": "dề", "gió": "dó", "nghỉ": "nghĩ", "hỏi": "hõi",  # Southern variants (not penalized!)
                "nắng": "nằng", "sông": "sòng", "mát": "mạt", "sách": "sạch", "tươi": "tười",  # tone_error
                "bưởi": "bươi", "quên": "quăn", "chuyện": "chuyên", "vui": "viu",  # rime_reversal
                "bạn": "pạn", "đường": "dường", "dịu": "tịu",  # onset_confusion
            },
            omit_indices=(12, 29, 44),
            duration_sec=85.0,
        )
        _insert_session(
            conn,
            student_id=student_ids[0],
            passage_id=main_pid,
            passage_text=p_text,
            grade=2,
            semester=1,
            dialect_profile="south_hcm",
            duration_sec=85.0,
            hyp_words=khang_oct,
            created_at="2026-10-12T02:30:00Z",
            status="reviewed",
            audio_tag="khang_oct",
        )

        # Nov 2026 (watch -> ~41 WCPM, 89%)
        khang_nov = _build_custom_hyp_words(
            p_text,
            replacements={
                "về": "dề", "gió": "dó", "nghỉ": "nghĩ", "hỏi": "hõi", "sữa": "xữa",
                "nắng": "nằng", "sách": "sạch", "tươi": "tười",
                "quên": "quăn", "vui": "viu",
                "đường": "dường",
            },
            omit_indices=(29,),
            self_correct_index=35,
            duration_sec=76.0,
        )
        _insert_session(
            conn,
            student_id=student_ids[0],
            passage_id=main_pid,
            passage_text=p_text,
            grade=2,
            semester=1,
            dialect_profile="south_hcm",
            duration_sec=76.0,
            hyp_words=khang_nov,
            created_at="2026-11-11T02:20:00Z",
            status="reviewed",
            audio_tag="khang_nov",
        )

        # Dec 2026 (latest — flagship interactive demo session!)
        # Exact same recording shows dramatic 3-tier shift by dialect profile:
        #   south_hcm       -> ~54 WCPM, 93%+ -> ON_TRACK (Green)
        #   north_hanoi     -> ~49 WCPM, ~86% -> WATCH (Amber)
        #   strict_standard -> ~48 WCPM, ~83% -> AT_RISK (Red)
        khang_dec = _build_custom_hyp_words(
            p_text,
            replacements={
                # Southern HCM dialect variants (excluded in south_hcm, penalized in north_hanoi / strict)
                "về": "dề",       # appears 2x! SOUTH_ONSET_V_D_GI (penalized in north_hanoi!)
                "vườn": "dườn",   # SOUTH_ONSET_V_D_GI (penalized in north_hanoi!)
                "gió": "dó",      # SOUTH_ONSET_V_D_GI (penalized in strict_standard)
                "nghỉ": "nghĩ",   # SOUTH_TONE_HOI_NGA (penalized in north_hanoi!)
                "hỏi": "hõi",     # SOUTH_TONE_HOI_NGA (penalized in north_hanoi!)
                "sữa": "xữa",     # SOUTH_ONSET_S_X (penalized in strict_standard)
                # Genuine errors for teacher to inspect & override
                "sách": "sạch",   # tone_error (sắc -> nặng)
                "nắng": "nằng",   # tone_error (sắc -> huyền)
                "quên": "quăn",   # rime_reversal (ên -> ăn)
                "bạn": "pạn",     # onset_confusion (b -> p)
            },
            omit_indices=(24,),    # 1 omission ("gốc")
            self_correct_index=41, # 1 self_correction ("học")
            duration_sec=75.0,
        )
        khang_latest_sid = _insert_session(
            conn,
            student_id=student_ids[0],
            passage_id=main_pid,
            passage_text=p_text,
            grade=2,
            semester=1,
            dialect_profile="south_hcm",
            duration_sec=75.0,
            hyp_words=khang_dec,
            created_at="2026-12-13T03:10:00Z",
            status="pending_review",
            audio_tag="khang_dec",
        )

        # Pre-seed shareable Parent Report Token for Khang
        conn.execute(
            """
            INSERT INTO parent_report_tokens (token, student_id, session_id, expires_at, created_at, view_count)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "zalo-demo-khang-2026",
                student_ids[0],
                khang_latest_sid,
                "2027-06-30T23:59:59Z",
                "2026-12-13T03:15:00Z",
                2,
            ),
        )

        # 5. Remaining 7 Classmates for Rich Class Dashboard Aggregation
        classmate_profiles = [
            # (idx, duration, replacements, omits, sc_idx, status, date)
            (
                1, 56.0,
                {"về": "dề", "nghỉ": "nghĩ", "hỏi": "hõi", "gió": "dó"},  # Pure Southern fluent -> on_track!
                (), 20, "reviewed", "2026-12-10T02:15:00Z",
            ),
            (
                2, 92.0,
                {
                    "về": "dề", "hỏi": "hõi",
                    "nắng": "nằng", "mát": "mạt", "sách": "sạch", "tươi": "tười", "cháu": "chàu",
                    "quên": "quăn", "vui": "viu", "bưởi": "bươi",
                    "bạn": "pạn", "đường": "dường",
                },
                (14, 33, 51), None, "reviewed", "2026-12-10T02:40:00Z",  # at_risk
            ),
            (
                3, 54.0,
                {"về": "dề", "gió": "dó", "sữa": "xữa", "mát": "mạt"},  # on_track
                (), None, "reviewed", "2026-12-11T01:50:00Z",
            ),
            (
                4, 84.0,
                {
                    "nghỉ": "nghĩ", "hỏi": "hõi",
                    "sách": "sạch", "nắng": "nằng", "toán": "toàn", "lá": "là",
                    "quên": "quăn", "bờ": "bơ",
                    "đường": "dường", "lớp": "nớp",
                },
                (19, 45), 30, "reviewed", "2026-12-11T02:20:00Z",  # at_risk
            ),
            (
                5, 66.0,
                {
                    "về": "dề", "gió": "dó", "nghỉ": "nghĩ",
                    "sách": "sạch", "nắng": "nằng",
                    "quên": "quăn",
                    "lớp": "nớp",
                },
                (25,), 18, "reviewed", "2026-12-12T02:00:00Z",  # watch
            ),
            (
                6, 52.0,
                {"về": "dề", "vườn": "dườn", "hỏi": "hõi"},  # on_track
                (), None, "reviewed", "2026-12-12T02:35:00Z",
            ),
            (
                7, 71.0,
                {
                    "về": "dề", "sữa": "xữa",
                    "nắng": "nằng", "tươi": "tười", "cháu": "chàu",
                    "vui": "viu", "bưởi": "bươi",
                },
                (38,), None, "reviewed", "2026-12-12T03:05:00Z",  # watch
            ),
        ]

        for s_idx, dur, repl, omits, sc_idx, st, dt in classmate_profiles:
            hw = _build_custom_hyp_words(
                p_text,
                replacements=repl,
                omit_indices=omits,
                self_correct_index=sc_idx,
                duration_sec=dur,
            )
            _insert_session(
                conn,
                student_id=student_ids[s_idx],
                passage_id=main_pid,
                passage_text=p_text,
                grade=2,
                semester=1,
                dialect_profile="south_hcm",
                duration_sec=dur,
                hyp_words=hw,
                created_at=dt,
                status=st,
                audio_tag=f"student_{s_idx + 1}",
            )
