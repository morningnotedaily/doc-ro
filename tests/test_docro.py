"""Comprehensive unit & integration test suite for Đọc Rõ."""

from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db.database import get_conn
from app.engine.alignment import HypothesisWord, align_and_score
from app.engine.dialect_profiles import check_dialect_variant
from app.engine.vietnamese_phonology import decompose_syllable


# ==================== 1. VIETNAMESE PHONOLOGY ENGINE TESTS ====================
def test_vietnamese_syllable_decomposition():
    s1 = decompose_syllable("nghỉ")
    assert s1.onset == "ngh"
    assert s1.canonical_onset == "ng"
    assert s1.rime == "i"
    assert s1.tone == "hoi"

    s2 = decompose_syllable("gió")
    assert s2.onset == "gi"
    assert s2.rime == "o"
    assert s2.tone == "sac"

    s3 = decompose_syllable("gì")
    assert s3.onset == "gi"
    assert s3.rime == "i"
    assert s3.tone == "huyen"

    s4 = decompose_syllable("quên")
    assert s4.onset == "qu"
    assert s4.rime == "ên"
    assert s4.tone == "ngang"

    s5 = decompose_syllable("bưởi")
    assert s5.onset == "b"
    assert s5.rime == "ươi"
    assert s5.tone == "hoi"


def test_dialect_neutralization_differs_by_region():
    # Southern HCM: hỏi <-> ngã and v <-> d are regional_variant (not penalized)
    ref_hoi = decompose_syllable("nghỉ")
    hyp_nga = decompose_syllable("nghĩ")
    assert check_dialect_variant(ref_hoi, hyp_nga, "south_hcm") is not None
    assert check_dialect_variant(ref_hoi, hyp_nga, "north_hanoi") is None
    assert check_dialect_variant(ref_hoi, hyp_nga, "strict_standard") is None

    ref_v = decompose_syllable("về")
    hyp_d = decompose_syllable("dề")
    assert check_dialect_variant(ref_v, hyp_d, "south_hcm") is not None
    assert check_dialect_variant(ref_v, hyp_d, "north_hanoi") is None


def test_alignment_error_classification_and_self_correction():
    passage = "Minh về nhà nghỉ học bán hoa"
    # về->dề (regional_variant in south_hcm), nghỉ->nghĩ (regional_variant),
    # học->họp then học (self_correction), bán->bàn (tone_error), hoa->hao (rime_reversal)
    hyps = [
        HypothesisWord("Minh", 0, 300),
        HypothesisWord("dề", 350, 650),
        HypothesisWord("nhà", 700, 1000),
        HypothesisWord("nghĩ", 1050, 1350),
        HypothesisWord("họp", 1400, 1650),
        HypothesisWord("học", 1750, 2100),
        HypothesisWord("bàn", 2150, 2450),
        HypothesisWord("hao", 2500, 2850),
    ]

    aligned_south, score_south = align_and_score(
        passage, hyps, duration_sec=10.0, dialect_profile="south_hcm", grade=2, semester=1
    )
    cats_south = {t.ref_word: t.effective_category for t in aligned_south}
    assert cats_south["Minh"] == "correct"
    assert cats_south["về"] == "regional_variant"
    assert cats_south["nghỉ"] == "regional_variant"
    assert cats_south["học"] == "self_correction"
    assert cats_south["bán"] == "tone_error"
    assert cats_south["hoa"] == "rime_reversal"
    assert score_south.dialect_excluded_count == 2
    assert score_south.self_correction_count == 1

    # Same exact utterance evaluated under north_hanoi must penalize về->dề and nghỉ->nghĩ!
    aligned_north, score_north = align_and_score(
        passage, hyps, duration_sec=10.0, dialect_profile="north_hanoi", grade=2, semester=1
    )
    cats_north = {t.ref_word: t.effective_category for t in aligned_north}
    assert cats_north["về"] == "onset_confusion"
    assert cats_north["nghỉ"] == "tone_error"
    assert score_north.wcpm < score_south.wcpm
    assert score_north.accuracy_pct < score_south.accuracy_pct


# ==================== 2. FULL API & IMMUTABLE AUDIT LOG TESTS ====================
def test_end_to_end_api_and_append_only_audit():
    from app.main import app

    with TestClient(app) as client:
        # 1. Health & bootstrap
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        boot = client.get("/api/bootstrap")
        assert boot.status_code == 200
        bdata = boot.json()
        assert len(bdata["students"]) >= 8
        assert len(bdata["passages"]) >= 4
        assert len(bdata["recent_sessions"]) >= 10

        # 2. Simulate new reading session
        sim = client.post(
            "/api/sessions/simulate",
            json={
                "student_id": bdata["students"][0]["id"],
                "passage_id": bdata["passages"][1]["id"],
                "dialect_profile": "south_hcm",
                "duration_sec": 58.0,
                "demo_scenario": "south_hcm_typical",
            },
        )
        assert sim.status_code == 200
        sess = sim.json()
        sid = sess["id"]
        assert sess["dialect_excluded_count"] > 0
        assert sess["audit_integrity_valid"] is True

        # 3. Verify audio file is actually generated and servable
        audio_resp = client.get(sess["audio_url"])
        assert audio_resp.status_code == 200
        assert audio_resp.content[:4] == b"RIFF"

        # 4. Switch dialect south_hcm -> north_hanoi and confirm WCPM/accuracy drop
        sw = client.patch(
            f"/api/sessions/{sid}/dialect",
            json={"dialect_profile": "north_hanoi", "actor_name": "Test Teacher"},
        )
        assert sw.status_code == 200
        sw_data = sw.json()
        assert sw_data["dialect_profile"] == "north_hanoi"
        assert sw_data["wcpm"] < sess["wcpm"]
        assert sw_data["audit_integrity_valid"] is True

        # Switch back to south_hcm
        sw_back = client.patch(
            f"/api/sessions/{sid}/dialect",
            json={"dialect_profile": "south_hcm", "actor_name": "Test Teacher"},
        )
        assert sw_back.status_code == 200
        assert sw_back.json()["wcpm"] == sess["wcpm"]

        # 5. One-tap teacher override on an error token -> immediate WCPM increase + audit log
        err_token = next(t for t in sw_back.json()["tokens"] if t["effective_category"] == "tone_error")
        ovr = client.patch(
            f"/api/sessions/{sid}/tokens/{err_token['id']}",
            json={
                "override_category": "correct",
                "teacher_note": "학생 발음 정확, 배경 소음 보정",
                "actor_name": "Cô Nguyễn Thị Mai",
            },
        )
        assert ovr.status_code == 200
        ovr_data = ovr.json()
        assert ovr_data["wcpm"] > sw_back.json()["wcpm"]
        assert ovr_data["teacher_override_count"] == 1
        assert ovr_data["audit_integrity_valid"] is True

        # 6. Verify SQLite trigger strictly blocks UPDATE & DELETE on audit_logs
        with get_conn() as conn:
            with pytest.raises(sqlite3.IntegrityError, match="append-only"):
                conn.execute("UPDATE audit_logs SET reason = 'tampered' WHERE session_id = ?", (sid,))
            with pytest.raises(sqlite3.IntegrityError, match="append-only"):
                conn.execute("DELETE FROM audit_logs WHERE session_id = ?", (sid,))

        # 7. Classroom dashboard & CSV export
        dash = client.get("/api/classrooms/1/dashboard")
        assert dash.status_code == 200
        ddata = dash.json()
        assert ddata["summary"]["total_students"] >= 8
        assert len(ddata["teaching_recommendations"]) >= 1

        csv_resp = client.get("/api/classrooms/1/export.csv")
        assert csv_resp.status_code == 200
        assert "Student Code" in csv_resp.text

        # 8. Parent report token JSON + real Vietnamese PDF download
        pt = client.post(f"/api/students/{bdata['students'][0]['id']}/parent-report-token", json={})
        assert pt.status_code == 200
        token = pt.json()["token"]

        pr = client.get(f"/api/parent-reports/{token}")
        assert pr.status_code == 200
        assert len(pr.json()["home_practice_tips"]) == 3
        assert "KHÔNG phải chẩn đoán y khoa" in pr.json()["disclaimer"]["vi"]

        pdf = client.get(f"/api/parent-reports/{token}/pdf")
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content[:5] == b"%PDF-"
