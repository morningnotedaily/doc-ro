"""REST API endpoints for Đọc Rõ screening, auditable review, dashboard, and parent reports."""

from __future__ import annotations

import csv
import io
import json
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse

from app.config import AUDIO_DIR, settings
from app.db.database import append_audit_log, get_conn, utc_now_iso, verify_audit_chain
from app.engine.alignment import (
    VALID_CATEGORIES,
    align_and_score,
    compute_metrics,
    reclassify_tokens_for_dialect,
)
from app.engine.dialect_profiles import DIALECT_PROFILES
from app.schemas import (
    CreateSessionJsonRequest,
    DialectChangeRequest,
    ParentTokenCreateRequest,
    SessionVerifyRequest,
    TokenOverrideRequest,
)
from app.services.asr_adapter import get_asr_provider
from app.services.audio_synth import synthesize_reading_wav
from app.services.pdf_report import build_home_practice_tips, generate_parent_report_pdf

router = APIRouter(prefix="/api", tags=["docro"])


def _row_to_token_dict(r: Any) -> Dict[str, Any]:
    return {
        "id": r["id"],
        "session_id": r["session_id"],
        "seq_index": r["seq_index"],
        "ref_word": r["ref_word"],
        "hyp_word": r["hyp_word"],
        "start_ms": r["start_ms"],
        "end_ms": r["end_ms"],
        "asr_confidence": r["asr_confidence"],
        "auto_category": r["auto_category"],
        "dialect_rule_code": r["dialect_rule_code"],
        "teacher_override_category": r["teacher_override_category"],
        "effective_category": r["effective_category"],
        "teacher_note": r["teacher_note"],
        "ref_phonology": json.loads(r["ref_phonology_json"]) if r["ref_phonology_json"] else None,
        "hyp_phonology": json.loads(r["hyp_phonology_json"]) if r["hyp_phonology_json"] else None,
    }


def _row_to_audit_dict(r: Any) -> Dict[str, Any]:
    return {
        "id": r["id"],
        "session_id": r["session_id"],
        "token_id": r["token_id"],
        "actor_name": r["actor_name"],
        "action_type": r["action_type"],
        "previous_value": json.loads(r["previous_value_json"]) if r["previous_value_json"] else None,
        "new_value": json.loads(r["new_value_json"]) if r["new_value_json"] else {},
        "reason": r["reason"],
        "prev_hash": r["prev_hash"],
        "entry_hash": r["entry_hash"],
        "created_at": r["created_at"],
    }


def _fetch_session_detail(conn: Any, session_id: int) -> Dict[str, Any]:
    row = conn.execute(
        """
        SELECT s.*, st.full_name AS student_name, st.student_code, st.classroom_id,
               st.parent_name, st.parent_zalo_phone,
               p.title AS passage_title, p.grade AS passage_grade, p.semester AS passage_semester,
               p.text_vi AS passage_text_vi, p.word_count AS passage_word_count,
               c.name AS classroom_name, c.school_name, c.teacher_name
        FROM screening_sessions s
        JOIN students st ON st.id = s.student_id
        JOIN passages p ON p.id = s.passage_id
        JOIN classrooms c ON c.id = st.classroom_id
        WHERE s.id = ?
        """,
        (session_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Session not found")

    token_rows = conn.execute(
        "SELECT * FROM token_alignments WHERE session_id = ? ORDER BY seq_index ASC",
        (session_id,),
    ).fetchall()
    audit_rows = conn.execute(
        "SELECT * FROM audit_logs WHERE session_id = ? ORDER BY id DESC",
        (session_id,),
    ).fetchall()

    profile = DIALECT_PROFILES.get(row["dialect_profile"], DIALECT_PROFILES["south_hcm"])
    tokens = [_row_to_token_dict(r) for r in token_rows]
    audits = [_row_to_audit_dict(r) for r in audit_rows]
    integrity_ok = verify_audit_chain(conn, session_id)

    # Check if a parent report token already exists for this student/session
    pt_row = conn.execute(
        "SELECT token FROM parent_report_tokens WHERE session_id = ? ORDER BY created_at DESC LIMIT 1",
        (session_id,),
    ).fetchone()

    override_count = sum(1 for t in tokens if t["teacher_override_category"] is not None)

    return {
        "id": row["id"],
        "student_id": row["student_id"],
        "student_name": row["student_name"],
        "student_code": row["student_code"],
        "classroom_id": row["classroom_id"],
        "classroom_name": row["classroom_name"],
        "school_name": row["school_name"],
        "teacher_name": row["teacher_name"],
        "passage_id": row["passage_id"],
        "passage_title": row["passage_title"],
        "passage_grade": row["passage_grade"],
        "passage_semester": row["passage_semester"],
        "passage_text_vi": row["passage_text_vi"],
        "dialect_profile": row["dialect_profile"],
        "dialect_name_vi": profile.name_vi,
        "dialect_name_ko": profile.name_ko,
        "duration_sec": row["duration_sec"],
        "audio_url": f"/api/audio/{row['audio_filename']}" if row["audio_filename"] else None,
        "asr_provider": row["asr_provider"],
        "raw_transcript": row["raw_transcript"],
        "wcpm": row["wcpm"],
        "accuracy_pct": row["accuracy_pct"],
        "risk_band": row["risk_band"],
        "effective_correct_count": row["effective_correct_count"],
        "total_ref_words": row["total_ref_words"],
        "dialect_excluded_count": row["dialect_excluded_count"],
        "self_correction_count": row["self_correction_count"],
        "teacher_override_count": override_count,
        "error_summary": json.loads(row["error_summary_json"]),
        "status": row["status"],
        "created_at": row["created_at"],
        "reviewed_at": row["reviewed_at"],
        "parent_report_token": pt_row["token"] if pt_row else None,
        "audit_integrity_valid": integrity_ok,
        "disclaimer_vi": "Công cụ sàng lọc sư phạm — không phải chẩn đoán y khoa.",
        "disclaimer_ko": "교육용 읽기 위험 스크리닝 도구이며 의학적 난독증 진단이 아닙니다.",
        "tokens": tokens,
        "audit_logs": audits,
    }


def _create_scored_session(
    *,
    student_id: int,
    passage_id: int,
    dialect_profile: str,
    duration_sec: float,
    demo_scenario: str,
    actor_name: str,
    offline_synced: bool,
    uploaded_audio_bytes: Optional[bytes] = None,
    uploaded_ext: str = ".webm",
) -> Dict[str, Any]:
    if dialect_profile not in DIALECT_PROFILES:
        raise HTTPException(status_code=400, detail=f"Unknown dialect_profile: {dialect_profile}")

    with get_conn() as conn:
        student = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")
        passage = conn.execute("SELECT * FROM passages WHERE id = ?", (passage_id,)).fetchone()
        if not passage:
            raise HTTPException(status_code=404, detail="Passage not found")

        # Save uploaded audio temporarily if provided
        temp_audio_path: Optional[Path] = None
        if uploaded_audio_bytes and len(uploaded_audio_bytes) > 64:
            safe_ext = uploaded_ext if uploaded_ext in {".wav", ".webm", ".ogg", ".mp3", ".m4a"} else ".webm"
            temp_name = f"upload_{secrets.token_hex(6)}{safe_ext}"
            temp_audio_path = AUDIO_DIR / temp_name
            temp_audio_path.write_bytes(uploaded_audio_bytes)

        asr = get_asr_provider()
        asr_res = asr.transcribe(
            audio_path=temp_audio_path,
            passage_text=passage["text_vi"],
            duration_sec=duration_sec,
            demo_scenario=demo_scenario,
        )

        aligned, metrics = align_and_score(
            passage_text=passage["text_vi"],
            hyp_words=asr_res.words,
            duration_sec=asr_res.duration_sec,
            dialect_profile=dialect_profile,
            grade=passage["grade"],
            semester=passage["semester"],
        )

        now = utc_now_iso()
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
                asr_res.duration_sec,
                None,
                asr_res.provider,
                asr_res.transcript,
                metrics.wcpm,
                metrics.accuracy_pct,
                metrics.risk_band,
                metrics.effective_correct_count,
                metrics.total_ref_words,
                metrics.dialect_excluded_count,
                metrics.self_correction_count,
                json.dumps(metrics.error_counts, ensure_ascii=False),
                "pending_review",
                now,
                None,
            ),
        )
        session_id = int(cur.lastrowid)

        # Keep real uploaded audio if valid, otherwise synthesize synchronized WAV so word playback works!
        if temp_audio_path is not None and temp_audio_path.exists():
            final_audio_name = temp_audio_path.name
        else:
            final_audio_name = f"session_{session_id}_synth.wav"
            synthesize_reading_wav(AUDIO_DIR / final_audio_name, asr_res.words, asr_res.duration_sec)

        conn.execute(
            "UPDATE screening_sessions SET audio_filename = ? WHERE id = ?",
            (final_audio_name, session_id),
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
            actor_name=f"{actor_name} / {asr_res.provider}",
            action_type="offline_sync_scored" if offline_synced else "session_scored",
            previous_value=None,
            new_value={
                "dialect_profile": dialect_profile,
                "wcpm": metrics.wcpm,
                "accuracy_pct": metrics.accuracy_pct,
                "risk_band": metrics.risk_band,
                "dialect_excluded_count": metrics.dialect_excluded_count,
                "offline_synced": offline_synced,
            },
            reason=(
                "Đã gửi lại bản ghi ngoại tuyến và tự động căn chỉnh – chấm điểm"
                if offline_synced
                else "Bản ghi đọc 60 giây mới đã được căn chỉnh – chấm điểm tự động"
            ),
            created_at=now,
        )

        return _fetch_session_detail(conn, session_id)


@router.get("/health")
def health_check() -> Dict[str, Any]:
    with get_conn() as conn:
        students_cnt = conn.execute("SELECT COUNT(*) AS c FROM students").fetchone()["c"]
        sessions_cnt = conn.execute("SELECT COUNT(*) AS c FROM screening_sessions").fetchone()["c"]
        audits_cnt = conn.execute("SELECT COUNT(*) AS c FROM audit_logs").fetchone()["c"]
    return {
        "status": "ok",
        "app": settings.app_name,
        "asr_provider": settings.asr_provider,
        "default_dialect": settings.default_dialect,
        "counts": {
            "students": students_cnt,
            "sessions": sessions_cnt,
            "audit_logs": audits_cnt,
        },
    }


@router.get("/bootstrap")
def bootstrap_data() -> Dict[str, Any]:
    with get_conn() as conn:
        classrooms = [dict(r) for r in conn.execute("SELECT * FROM classrooms ORDER BY id ASC").fetchall()]
        students = [dict(r) for r in conn.execute("SELECT * FROM students ORDER BY id ASC").fetchall()]
        passages_raw = conn.execute("SELECT * FROM passages ORDER BY grade ASC, semester ASC, id ASC").fetchall()
        passages = []
        for p in passages_raw:
            d = dict(p)
            d["target_phonemes"] = json.loads(d.pop("target_phonemes_json"))
            passages.append(d)

        sessions = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.id, s.student_id, st.full_name AS student_name, st.student_code,
                       s.passage_id, p.title AS passage_title, s.dialect_profile,
                       s.wcpm, s.accuracy_pct, s.risk_band, s.dialect_excluded_count,
                       s.status, s.created_at
                FROM screening_sessions s
                JOIN students st ON st.id = s.student_id
                JOIN passages p ON p.id = s.passage_id
                ORDER BY s.created_at DESC, s.id DESC
                """
            ).fetchall()
        ]

    return {
        "classrooms": classrooms,
        "students": students,
        "passages": passages,
        "recent_sessions": sessions,
        "dialect_profiles": {k: v.to_dict() for k, v in DIALECT_PROFILES.items()},
        "asr_provider": settings.asr_provider,
    }


@router.get("/passages")
def list_passages(grade: Optional[int] = None, semester: Optional[int] = None) -> List[Dict[str, Any]]:
    query = "SELECT * FROM passages WHERE 1=1"
    params: List[Any] = []
    if grade is not None:
        query += " AND grade = ?"
        params.append(grade)
    if semester is not None:
        query += " AND semester = ?"
        params.append(semester)
    query += " ORDER BY grade ASC, semester ASC, id ASC"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["target_phonemes"] = json.loads(d.pop("target_phonemes_json"))
        out.append(d)
    return out


@router.get("/sessions")
def list_sessions(student_id: Optional[int] = None) -> List[Dict[str, Any]]:
    query = """
        SELECT s.id, s.student_id, st.full_name AS student_name, st.student_code,
               s.passage_id, p.title AS passage_title, s.dialect_profile,
               s.duration_sec, s.wcpm, s.accuracy_pct, s.risk_band,
               s.dialect_excluded_count, s.self_correction_count,
               s.error_summary_json, s.status, s.created_at
        FROM screening_sessions s
        JOIN students st ON st.id = s.student_id
        JOIN passages p ON p.id = s.passage_id
    """
    params: List[Any] = []
    if student_id is not None:
        query += " WHERE s.student_id = ?"
        params.append(student_id)
    query += " ORDER BY s.created_at DESC, s.id DESC"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    res = []
    for r in rows:
        d = dict(r)
        d["error_summary"] = json.loads(d.pop("error_summary_json"))
        res.append(d)
    return res


@router.post("/sessions")
async def create_session_multipart(
    student_id: int = Form(...),
    passage_id: int = Form(...),
    dialect_profile: str = Form("south_hcm"),
    duration_sec: float = Form(52.0),
    demo_scenario: str = Form("south_hcm_typical"),
    actor_name: str = Form("Cô Nguyễn Thị Mai"),
    offline_synced: bool = Form(False),
    audio: Optional[UploadFile] = File(default=None),
) -> Dict[str, Any]:
    audio_bytes: Optional[bytes] = None
    ext = ".webm"
    if audio is not None:
        audio_bytes = await audio.read()
        if audio.filename and "." in audio.filename:
            ext = "." + audio.filename.rsplit(".", 1)[-1].lower()

    return _create_scored_session(
        student_id=student_id,
        passage_id=passage_id,
        dialect_profile=dialect_profile,
        duration_sec=duration_sec,
        demo_scenario=demo_scenario,
        actor_name=actor_name,
        offline_synced=offline_synced,
        uploaded_audio_bytes=audio_bytes,
        uploaded_ext=ext,
    )


@router.post("/sessions/simulate")
def create_session_json(payload: CreateSessionJsonRequest) -> Dict[str, Any]:
    return _create_scored_session(
        student_id=payload.student_id,
        passage_id=payload.passage_id,
        dialect_profile=payload.dialect_profile,
        duration_sec=payload.duration_sec,
        demo_scenario=payload.demo_scenario,
        actor_name=payload.actor_name,
        offline_synced=payload.offline_synced,
    )


@router.get("/sessions/{session_id}")
def get_session(session_id: int) -> Dict[str, Any]:
    with get_conn() as conn:
        return _fetch_session_detail(conn, session_id)


@router.patch("/sessions/{session_id}/tokens/{token_id}")
def override_token(session_id: int, token_id: int, req: TokenOverrideRequest) -> Dict[str, Any]:
    """One-tap teacher judgment override with instant metric recalculation & append-only audit log."""
    if req.override_category is not None and req.override_category not in VALID_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid category '{req.override_category}'. Must be one of {sorted(VALID_CATEGORIES)}",
        )

    with get_conn() as conn:
        session_row = conn.execute(
            """
            SELECT s.*, p.grade, p.semester
            FROM screening_sessions s
            JOIN passages p ON p.id = s.passage_id
            WHERE s.id = ?
            """,
            (session_id,),
        ).fetchone()
        if not session_row:
            raise HTTPException(status_code=404, detail="Session not found")

        tok_row = conn.execute(
            "SELECT * FROM token_alignments WHERE id = ? AND session_id = ?",
            (token_id, session_id),
        ).fetchone()
        if not tok_row:
            raise HTTPException(status_code=404, detail="Token not found in session")

        prev_effective = tok_row["effective_category"]
        prev_override = tok_row["teacher_override_category"]
        prev_metrics = {
            "wcpm": session_row["wcpm"],
            "accuracy_pct": session_row["accuracy_pct"],
            "risk_band": session_row["risk_band"],
        }

        new_effective = req.override_category if req.override_category is not None else tok_row["auto_category"]

        conn.execute(
            """
            UPDATE token_alignments
            SET teacher_override_category = ?, effective_category = ?, teacher_note = ?
            WHERE id = ?
            """,
            (req.override_category, new_effective, req.teacher_note, token_id),
        )

        # Recalculate metrics immediately across all tokens in this session
        all_tokens = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM token_alignments WHERE session_id = ? ORDER BY seq_index ASC",
                (session_id,),
            ).fetchall()
        ]
        new_metrics = compute_metrics(
            all_tokens,
            duration_sec=session_row["duration_sec"],
            grade=session_row["grade"],
            semester=session_row["semester"],
        )

        conn.execute(
            """
            UPDATE screening_sessions
            SET wcpm = ?, accuracy_pct = ?, risk_band = ?,
                effective_correct_count = ?, total_ref_words = ?,
                dialect_excluded_count = ?, self_correction_count = ?,
                error_summary_json = ?
            WHERE id = ?
            """,
            (
                new_metrics.wcpm,
                new_metrics.accuracy_pct,
                new_metrics.risk_band,
                new_metrics.effective_correct_count,
                new_metrics.total_ref_words,
                new_metrics.dialect_excluded_count,
                new_metrics.self_correction_count,
                json.dumps(new_metrics.error_counts, ensure_ascii=False),
                session_id,
            ),
        )

        append_audit_log(
            conn,
            session_id=session_id,
            token_id=token_id,
            actor_name=req.actor_name,
            action_type="token_override" if req.override_category is not None else "token_override_reverted",
            previous_value={
                "word": tok_row["ref_word"] or tok_row["hyp_word"],
                "effective_category": prev_effective,
                "teacher_override_category": prev_override,
                **prev_metrics,
            },
            new_value={
                "word": tok_row["ref_word"] or tok_row["hyp_word"],
                "effective_category": new_effective,
                "teacher_override_category": req.override_category,
                "wcpm": new_metrics.wcpm,
                "accuracy_pct": new_metrics.accuracy_pct,
                "risk_band": new_metrics.risk_band,
            },
            reason=req.teacher_note or f"Giáo viên đổi phán định bằng một chạm: {prev_effective} → {new_effective}",
        )

        detail = _fetch_session_detail(conn, session_id)
        detail["last_delta"] = {
            "previous": prev_metrics,
            "current": {
                "wcpm": new_metrics.wcpm,
                "accuracy_pct": new_metrics.accuracy_pct,
                "risk_band": new_metrics.risk_band,
            },
        }
        return detail


@router.patch("/sessions/{session_id}/dialect")
def switch_session_dialect(session_id: int, req: DialectChangeRequest) -> Dict[str, Any]:
    """Re-interpret the exact same reading under a different regional dialect profile."""
    if req.dialect_profile not in DIALECT_PROFILES:
        raise HTTPException(status_code=400, detail=f"Unknown dialect_profile: {req.dialect_profile}")

    with get_conn() as conn:
        session_row = conn.execute(
            """
            SELECT s.*, p.grade, p.semester
            FROM screening_sessions s
            JOIN passages p ON p.id = s.passage_id
            WHERE s.id = ?
            """,
            (session_id,),
        ).fetchone()
        if not session_row:
            raise HTTPException(status_code=404, detail="Session not found")

        prev_state = {
            "dialect_profile": session_row["dialect_profile"],
            "wcpm": session_row["wcpm"],
            "accuracy_pct": session_row["accuracy_pct"],
            "risk_band": session_row["risk_band"],
            "dialect_excluded_count": session_row["dialect_excluded_count"],
        }

        token_rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM token_alignments WHERE session_id = ? ORDER BY seq_index ASC",
                (session_id,),
            ).fetchall()
        ]

        reclassified = reclassify_tokens_for_dialect(token_rows, req.dialect_profile)
        for tok in reclassified:
            conn.execute(
                """
                UPDATE token_alignments
                SET auto_category = ?, dialect_rule_code = ?, effective_category = ?
                WHERE id = ?
                """,
                (tok["auto_category"], tok["dialect_rule_code"], tok["effective_category"], tok["id"]),
            )

        new_metrics = compute_metrics(
            reclassified,
            duration_sec=session_row["duration_sec"],
            grade=session_row["grade"],
            semester=session_row["semester"],
        )

        conn.execute(
            """
            UPDATE screening_sessions
            SET dialect_profile = ?, wcpm = ?, accuracy_pct = ?, risk_band = ?,
                effective_correct_count = ?, total_ref_words = ?,
                dialect_excluded_count = ?, self_correction_count = ?,
                error_summary_json = ?
            WHERE id = ?
            """,
            (
                req.dialect_profile,
                new_metrics.wcpm,
                new_metrics.accuracy_pct,
                new_metrics.risk_band,
                new_metrics.effective_correct_count,
                new_metrics.total_ref_words,
                new_metrics.dialect_excluded_count,
                new_metrics.self_correction_count,
                json.dumps(new_metrics.error_counts, ensure_ascii=False),
                session_id,
            ),
        )

        append_audit_log(
            conn,
            session_id=session_id,
            actor_name=req.actor_name,
            action_type="dialect_profile_switched",
            previous_value=prev_state,
            new_value={
                "dialect_profile": req.dialect_profile,
                "wcpm": new_metrics.wcpm,
                "accuracy_pct": new_metrics.accuracy_pct,
                "risk_band": new_metrics.risk_band,
                "dialect_excluded_count": new_metrics.dialect_excluded_count,
            },
            reason=req.reason or f"Đổi cấu hình phương ngữ: {prev_state['dialect_profile']} → {req.dialect_profile}",
        )

        detail = _fetch_session_detail(conn, session_id)
        detail["dialect_comparison_delta"] = {
            "previous": prev_state,
            "current": {
                "dialect_profile": req.dialect_profile,
                "wcpm": new_metrics.wcpm,
                "accuracy_pct": new_metrics.accuracy_pct,
                "risk_band": new_metrics.risk_band,
                "dialect_excluded_count": new_metrics.dialect_excluded_count,
            },
        }
        return detail


@router.post("/sessions/{session_id}/finalize")
def finalize_session(session_id: int, req: SessionVerifyRequest) -> Dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM screening_sessions WHERE id = ?", (session_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Session not found")

        now = utc_now_iso()
        conn.execute(
            "UPDATE screening_sessions SET status = 'reviewed', reviewed_at = ? WHERE id = ?",
            (now, session_id),
        )
        append_audit_log(
            conn,
            session_id=session_id,
            actor_name=req.actor_name,
            action_type="teacher_verified",
            previous_value={"status": row["status"]},
            new_value={
                "status": "reviewed",
                "wcpm": row["wcpm"],
                "accuracy_pct": row["accuracy_pct"],
                "risk_band": row["risk_band"],
            },
            reason=req.reason,
            created_at=now,
        )
        return _fetch_session_detail(conn, session_id)


@router.get("/sessions/{session_id}/audit-logs")
def get_audit_logs(session_id: int) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_logs WHERE session_id = ? ORDER BY id DESC",
            (session_id,),
        ).fetchall()
        integrity = verify_audit_chain(conn, session_id)
    return {
        "session_id": session_id,
        "append_only_enforced": True,
        "hash_chain_valid": integrity,
        "entries": [_row_to_audit_dict(r) for r in rows],
    }


@router.get("/classrooms/{classroom_id}/dashboard")
def classroom_dashboard(classroom_id: int) -> Dict[str, Any]:
    """Class-level reading risk overview, recurring error aggregation, and teaching suggestions."""
    with get_conn() as conn:
        classroom = conn.execute("SELECT * FROM classrooms WHERE id = ?", (classroom_id,)).fetchone()
        if not classroom:
            raise HTTPException(status_code=404, detail="Classroom not found")

        students = conn.execute(
            "SELECT * FROM students WHERE classroom_id = ? ORDER BY student_code ASC",
            (classroom_id,),
        ).fetchall()

        latest_rows: List[Dict[str, Any]] = []
        risk_dist = {"on_track": 0, "watch": 0, "at_risk": 0, "unscreened": 0}
        class_errors = {
            "tone_error": 0,
            "rime_reversal": 0,
            "onset_confusion": 0,
            "omission": 0,
            "insertion": 0,
            "unreadable": 0,
        }
        error_student_groups: Dict[str, List[str]] = {k: [] for k in class_errors}
        total_dialect_excluded = 0
        wcpm_values: List[float] = []
        acc_values: List[float] = []

        for st in students:
            sess = conn.execute(
                """
                SELECT s.*, p.title AS passage_title
                FROM screening_sessions s
                JOIN passages p ON p.id = s.passage_id
                WHERE s.student_id = ?
                ORDER BY s.created_at DESC, s.id DESC
                LIMIT 1
                """,
                (st["id"],),
            ).fetchone()

            if not sess:
                risk_dist["unscreened"] += 1
                latest_rows.append({
                    "student_id": st["id"],
                    "student_name": st["full_name"],
                    "student_code": st["student_code"],
                    "session_id": None,
                    "risk_band": "unscreened",
                    "wcpm": None,
                    "accuracy_pct": None,
                })
                continue

            err_sum = json.loads(sess["error_summary_json"])
            risk_dist[sess["risk_band"]] = risk_dist.get(sess["risk_band"], 0) + 1
            wcpm_values.append(float(sess["wcpm"]))
            acc_values.append(float(sess["accuracy_pct"]))
            total_dialect_excluded += int(sess["dialect_excluded_count"])

            top_err = max(err_sum.items(), key=lambda kv: kv[1])[0] if any(err_sum.values()) else "none"
            for k, cnt in err_sum.items():
                if k in class_errors:
                    class_errors[k] += int(cnt)
                    if cnt >= 1:
                        error_student_groups[k].append(st["full_name"])

            pt = conn.execute(
                "SELECT token FROM parent_report_tokens WHERE student_id = ? ORDER BY created_at DESC LIMIT 1",
                (st["id"],),
            ).fetchone()

            latest_rows.append({
                "student_id": st["id"],
                "student_name": st["full_name"],
                "student_code": st["student_code"],
                "parent_name": st["parent_name"],
                "session_id": sess["id"],
                "passage_title": sess["passage_title"],
                "dialect_profile": sess["dialect_profile"],
                "wcpm": sess["wcpm"],
                "accuracy_pct": sess["accuracy_pct"],
                "risk_band": sess["risk_band"],
                "dialect_excluded_count": sess["dialect_excluded_count"],
                "top_error": top_err,
                "error_summary": err_sum,
                "status": sess["status"],
                "created_at": sess["created_at"],
                "parent_report_token": pt["token"] if pt else None,
            })

    # Generate actionable instructional small-group suggestions
    suggestion_meta = {
        "tone_error": {
            "focus_ko": "성조(Thanh điệu) 집중 소그룹",
            "focus_vi": "Nhóm luyện phân biệt thanh điệu (sắc / huyền / nặng)",
            "activity_ko": "10분 최소대립쌍 낭독(sách–sạch, nắng–nằng) + 손동작 성조 윤곽 따라 그리기",
            "activity_vi": "Đọc cặp tối thiểu 10 phút (sách–sạch, nắng–nằng) kết hợp vẽ đường thanh điệu.",
        },
        "rime_reversal": {
            "focus_ko": "운(Vần) 분해·조합 소그룹",
            "focus_vi": "Nhóm luyện ghép vần & tránh đảo vần",
            "activity_ko": "색상 분리 카드(초성+운)로 좌→우 음절 합성 드릴(qu+ên, v+ui, b+ưởi)",
            "activity_vi": "Dùng thẻ màu tách âm đầu – vần, đánh vần chậm từ trái sang phải.",
        },
        "onset_confusion": {
            "focus_ko": "초성(Phụ âm đầu) 조음 구별 소그룹",
            "focus_vi": "Nhóm luyện phân biệt phụ âm đầu (b/p, d/đ, l/n)",
            "activity_ko": "거울 조음 카드 활용 b/p·d/đ·l/n 3회 반복 낭독(남부 방언 v/d/gi는 제외)",
            "activity_vi": "Luyện khẩu hình cặp âm b/p, d/đ, l/n (không tính biến thể phương ngữ v/d/gi).",
        },
        "omission": {
            "focus_ko": "시선 추적·단어 생략 방지 소그룹",
            "focus_vi": "Nhóm luyện theo dòng tránh bỏ sót tiếng",
            "activity_ko": "종이 읽기 자(reading ruler)를 활용해 1음절 1지시 리듬 읽기",
            "activity_vi": "Sử dụng thước chỉ dòng giúp học sinh giữ nhịp đọc từng tiếng.",
        },
    }

    recommendations = []
    for err_key, total_cnt in sorted(class_errors.items(), key=lambda kv: kv[1], reverse=True):
        if err_key in suggestion_meta and total_cnt > 0:
            meta = suggestion_meta[err_key]
            recommendations.append({
                "error_type": err_key,
                "total_occurrences": total_cnt,
                "affected_students": error_student_groups[err_key],
                **meta,
            })

    return {
        "classroom": dict(classroom),
        "summary": {
            "total_students": len(students),
            "avg_wcpm": round(sum(wcpm_values) / max(len(wcpm_values), 1), 1) if wcpm_values else 0.0,
            "avg_accuracy_pct": round(sum(acc_values) / max(len(acc_values), 1), 1) if acc_values else 0.0,
            "risk_distribution": risk_dist,
            "total_dialect_excluded": total_dialect_excluded,
        },
        "recurring_errors": class_errors,
        "teaching_recommendations": recommendations,
        "students": latest_rows,
    }


@router.get("/classrooms/{classroom_id}/export.csv")
def export_classroom_csv(classroom_id: int) -> StreamingResponse:
    """Export classroom screening results as UTF-8 BOM CSV for Excel/MOET reporting."""
    dash = classroom_dashboard(classroom_id)
    buf = io.StringIO()
    # Add UTF-8 BOM so Vietnamese diacritics open cleanly in Microsoft Excel
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow([
        "Student Code",
        "Student Name",
        "Session Date",
        "Dialect Profile",
        "WCPM",
        "Accuracy (%)",
        "Risk Band",
        "Dialect Variants Excluded",
        "Tone Errors",
        "Rime Errors",
        "Onset Confusions",
        "Omissions",
        "Review Status",
    ])
    for s in dash["students"]:
        err = s.get("error_summary") or {}
        writer.writerow([
            s["student_code"],
            s["student_name"],
            str(s.get("created_at") or "")[:10],
            s.get("dialect_profile") or "",
            s.get("wcpm") if s.get("wcpm") is not None else "",
            s.get("accuracy_pct") if s.get("accuracy_pct") is not None else "",
            s.get("risk_band") or "",
            s.get("dialect_excluded_count") if s.get("dialect_excluded_count") is not None else "",
            err.get("tone_error", 0),
            err.get("rime_reversal", 0),
            err.get("onset_confusion", 0),
            err.get("omission", 0),
            s.get("status") or "",
        ])

    buf.seek(0)
    filename = f"docro_class_{dash['classroom']['name']}_screening.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/students/{student_id}/parent-report-token")
def create_or_get_parent_token(
    student_id: int,
    payload: Optional[ParentTokenCreateRequest] = None,
) -> Dict[str, Any]:
    with get_conn() as conn:
        st = conn.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
        if not st:
            raise HTTPException(status_code=404, detail="Student not found")

        target_sid = payload.session_id if payload and payload.session_id else None
        if target_sid is None:
            latest = conn.execute(
                "SELECT id FROM screening_sessions WHERE student_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
                (student_id,),
            ).fetchone()
            if not latest:
                raise HTTPException(status_code=400, detail="No screening sessions exist for this student")
            target_sid = latest["id"]

        existing = conn.execute(
            "SELECT * FROM parent_report_tokens WHERE student_id = ? AND session_id = ? ORDER BY created_at DESC LIMIT 1",
            (student_id, target_sid),
        ).fetchone()

        if existing:
            token = existing["token"]
            expires_at = existing["expires_at"]
        else:
            token = f"zalo-{secrets.token_urlsafe(9)}"
            now = utc_now_iso()
            expires_at = (datetime.now(timezone.utc) + timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute(
                """
                INSERT INTO parent_report_tokens (token, student_id, session_id, expires_at, created_at, view_count)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (token, student_id, target_sid, expires_at, now),
            )

    share_url = f"{settings.public_base_url.rstrip('/')}/report/{token}"
    return {
        "token": token,
        "student_id": student_id,
        "session_id": target_sid,
        "share_url": share_url,
        "pdf_url": f"/api/parent-reports/{token}/pdf",
        "expires_at": expires_at,
    }


def _build_parent_report_payload(conn: Any, token: str, increment_view: bool = True) -> Dict[str, Any]:
    pt = conn.execute("SELECT * FROM parent_report_tokens WHERE token = ?", (token,)).fetchone()
    if not pt:
        raise HTTPException(status_code=404, detail="Parent report token not found or expired")

    if increment_view:
        conn.execute(
            "UPDATE parent_report_tokens SET view_count = view_count + 1 WHERE token = ?",
            (token,),
        )

    student = dict(conn.execute("SELECT * FROM students WHERE id = ?", (pt["student_id"],)).fetchone())
    classroom = dict(conn.execute("SELECT * FROM classrooms WHERE id = ?", (student["classroom_id"],)).fetchone())
    session = dict(
        conn.execute(
            """
            SELECT s.*, p.title AS passage_title, p.grade AS passage_grade, p.semester AS passage_semester
            FROM screening_sessions s
            JOIN passages p ON p.id = s.passage_id
            WHERE s.id = ?
            """,
            (pt["session_id"],),
        ).fetchone()
    )
    session["error_summary"] = json.loads(session.pop("error_summary_json"))
    profile = DIALECT_PROFILES.get(session["dialect_profile"], DIALECT_PROFILES["south_hcm"])
    session["dialect_name_vi"] = profile.name_vi
    session["dialect_name_ko"] = profile.name_ko

    history_rows = conn.execute(
        """
        SELECT id, wcpm, accuracy_pct, risk_band, dialect_excluded_count, created_at
        FROM screening_sessions
        WHERE student_id = ?
        ORDER BY created_at ASC, id ASC
        """,
        (pt["student_id"],),
    ).fetchall()
    history = [dict(r) for r in history_rows]

    tips = build_home_practice_tips(session["error_summary"])
    share_url = f"{settings.public_base_url.rstrip('/')}/report/{token}"

    return {
        "token": token,
        "share_url": share_url,
        "pdf_url": f"/api/parent-reports/{token}/pdf",
        "view_count": pt["view_count"] + (1 if increment_view else 0),
        "student": student,
        "classroom": classroom,
        "session": session,
        "history": history,
        "home_practice_tips": tips,
        "disclaimer": {
            "vi": "LƯU Ý QUAN TRỌNG: Đây là kết quả sàng lọc sư phạm nhằm hỗ trợ luyện đọc sớm tại nhà và trên lớp, KHÔNG phải chẩn đoán y khoa hay kết luận chứng khó đọc.",
            "ko": "중요 안내: 본 리포트는 초기 읽기 지도를 돕기 위한 교육 스크리닝 결과이며, 의학적 난독증 진단이 아닙니다. 지역 방언 발음은 오류 점수에서 제외되었습니다.",
        },
    }


@router.get("/parent-reports/{token}")
def get_parent_report(token: str) -> Dict[str, Any]:
    with get_conn() as conn:
        return _build_parent_report_payload(conn, token, increment_view=True)


@router.get("/parent-reports/{token}/pdf")
def download_parent_report_pdf(token: str) -> Response:
    with get_conn() as conn:
        data = _build_parent_report_payload(conn, token, increment_view=False)
    pdf_bytes = generate_parent_report_pdf(data)
    code = data["student"]["student_code"].replace(" ", "_")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="DocRo_Report_{code}.pdf"'},
    )


@router.get("/audio/{filename}")
def serve_audio(filename: str) -> FileResponse:
    # Prevent path traversal
    safe_name = Path(filename).name
    target = AUDIO_DIR / safe_name
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Audio file not found")
    media_type = "audio/wav" if target.suffix.lower() == ".wav" else "audio/webm"
    return FileResponse(path=str(target), media_type=media_type, filename=safe_name)
