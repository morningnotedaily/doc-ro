"""Needleman-Wunsch sequence alignment, Vietnamese error classification & WCPM risk scoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .dialect_profiles import DIALECT_PROFILES, check_dialect_variant
from .vietnamese_phonology import (
    SyllableStructure,
    decompose_syllable,
    is_rime_metathesis,
    phonetic_similarity,
    tokenize_vietnamese,
)

# Categories that count as correct (non-penalized) in WCPM and Accuracy
NON_PENALIZED_CATEGORIES = frozenset({"correct", "regional_variant", "self_correction"})

VALID_CATEGORIES = frozenset({
    "correct",
    "regional_variant",
    "self_correction",
    "tone_error",
    "rime_reversal",
    "onset_confusion",
    "omission",
    "insertion",
    "unreadable",
})

# Grade & semester benchmark norms (MOET GDPT 2018 primary oral reading fluency reference)
# Format: (grade, semester) -> (on_track_wcpm, watch_wcpm, on_track_acc, watch_acc)
RISK_NORMS: Dict[Tuple[int, int], Tuple[float, float, float, float]] = {
    (1, 1): (25.0, 15.0, 90.0, 82.0),
    (1, 2): (38.0, 24.0, 92.0, 85.0),
    (2, 1): (50.0, 35.0, 93.0, 86.0),
    (2, 2): (60.0, 42.0, 94.0, 88.0),
    (3, 1): (70.0, 52.0, 95.0, 89.0),
    (3, 2): (80.0, 60.0, 95.0, 90.0),
}


@dataclass
class HypothesisWord:
    word: str
    start_ms: int
    end_ms: int
    confidence: float = 0.92


@dataclass
class AlignedToken:
    seq_index: int
    ref_word: Optional[str]
    hyp_word: Optional[str]
    start_ms: Optional[int]
    end_ms: Optional[int]
    asr_confidence: Optional[float]
    auto_category: str
    dialect_rule_code: Optional[str] = None
    teacher_override_category: Optional[str] = None
    effective_category: str = "correct"
    teacher_note: Optional[str] = None
    ref_phonology: Optional[Dict[str, str]] = None
    hyp_phonology: Optional[Dict[str, str]] = None
    self_correction_attempt: Optional[str] = None


@dataclass
class ScoringResult:
    wcpm: float
    accuracy_pct: float
    risk_band: str
    total_ref_words: int
    effective_correct_count: int
    dialect_excluded_count: int
    self_correction_count: int
    error_counts: Dict[str, int] = field(default_factory=dict)
    norm_info: Dict[str, Any] = field(default_factory=dict)


def classify_pair(
    ref_struct: SyllableStructure,
    hyp_struct: SyllableStructure,
    dialect_profile: str,
) -> Tuple[str, Optional[str]]:
    """Classify an aligned (reference, hypothesis) syllable pair."""
    if ref_struct.normalized == hyp_struct.normalized:
        return "correct", None

    # Check regional dialect neutralization FIRST
    dialect_rule = check_dialect_variant(ref_struct, hyp_struct, dialect_profile)
    if dialect_rule is not None:
        return "regional_variant", dialect_rule.code

    same_onset = ref_struct.canonical_onset == hyp_struct.canonical_onset
    same_rime = ref_struct.rime == hyp_struct.rime
    same_tone = ref_struct.tone == hyp_struct.tone

    # 1. Tone-only error (onset + rime match, only tone differs)
    if same_onset and same_rime and not same_tone:
        return "tone_error", None

    # 2. Rime reversal / rime error (onset matches, rime differs)
    if same_onset and not same_rime:
        return "rime_reversal", None

    # 3. Onset confusion (rime matches, onset differs)
    if not same_onset and same_rime:
        return "onset_confusion", None

    # 4. If metathesis in rime even with slight tone drift
    if is_rime_metathesis(ref_struct.rime, hyp_struct.rime):
        return "rime_reversal", None

    # 5. Otherwise unreadable / complete substitution
    return "unreadable", None


def _collapse_self_corrections(
    ref_structs: List[SyllableStructure],
    hyp_words: List[HypothesisWord],
    dialect_profile: str,
) -> Tuple[List[HypothesisWord], Dict[int, str]]:
    """Detect immediate child self-corrections before alignment.

    Example: reference has 'mà'; child utters 'mã' (attempt) then immediately 'mà' (correction).
    We merge the pair into the corrected word (spanning attempt.start_ms -> final.end_ms)
    and record the index so it is classified as `self_correction` (non-penalized).
    """
    if len(hyp_words) < 2:
        return list(hyp_words), {}

    ref_set = {r.normalized for r in ref_structs}
    collapsed: List[HypothesisWord] = []
    sc_attempts: Dict[int, str] = {}

    i = 0
    while i < len(hyp_words):
        if i + 1 < len(hyp_words):
            curr_w = hyp_words[i]
            next_w = hyp_words[i + 1]
            curr_s = decompose_syllable(curr_w.word)
            next_s = decompose_syllable(next_w.word)

            # Check if curr is a stumble/misread closely resembling next, and next is in the passage
            sim = phonetic_similarity(curr_s, next_s)
            is_different = curr_s.normalized != next_s.normalized
            time_gap = max(0, next_w.start_ms - curr_w.end_ms)

            # Only collapse if next_w matches a reference syllable and curr_w is NOT an adjacent reference sequence
            adjacent_in_ref = False
            for r_idx in range(len(ref_structs) - 1):
                if (
                    ref_structs[r_idx].normalized == curr_s.normalized
                    and ref_structs[r_idx + 1].normalized == next_s.normalized
                ):
                    adjacent_in_ref = True
                    break

            if (
                is_different
                and not adjacent_in_ref
                and next_s.normalized in ref_set
                and sim >= 0.45
                and time_gap <= 900
            ):
                # Merge into self-corrected token!
                merged = HypothesisWord(
                    word=next_w.word,
                    start_ms=curr_w.start_ms,
                    end_ms=next_w.end_ms,
                    confidence=round((curr_w.confidence + next_w.confidence) / 2, 3),
                )
                sc_attempts[len(collapsed)] = curr_w.word
                collapsed.append(merged)
                i += 2
                continue

        collapsed.append(hyp_words[i])
        i += 1

    return collapsed, sc_attempts


def needleman_wunsch_align(
    ref_tokens: Sequence[str],
    hyp_words: Sequence[HypothesisWord],
    dialect_profile: str = "south_hcm",
) -> List[AlignedToken]:
    """Perform global Needleman-Wunsch alignment tailored to Vietnamese syllables."""
    ref_structs = [decompose_syllable(w) for w in ref_tokens]
    collapsed_hyps, sc_attempts = _collapse_self_corrections(
        ref_structs, list(hyp_words), dialect_profile
    )
    hyp_structs = [decompose_syllable(hw.word) for hw in collapsed_hyps]

    n = len(ref_structs)
    m = len(hyp_structs)

    GAP_PENALTY = -1.15

    # DP score table and traceback pointers ('D' diagonal, 'U' omission, 'L' insertion)
    dp = [[0.0] * (m + 1) for _ in range(n + 1)]
    trace = [[""] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        dp[i][0] = dp[i - 1][0] + GAP_PENALTY
        trace[i][0] = "U"
    for j in range(1, m + 1):
        dp[0][j] = dp[0][j - 1] + GAP_PENALTY
        trace[0][j] = "L"

    def pair_score(r: SyllableStructure, h: SyllableStructure) -> float:
        if r.normalized == h.normalized:
            return 2.5
        if check_dialect_variant(r, h, dialect_profile) is not None:
            return 2.3
        sim = phonetic_similarity(r, h)
        # Map similarity [0, 1] -> [-1.4, +1.8]
        return -1.4 + (sim * 3.2)

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            diag = dp[i - 1][j - 1] + pair_score(ref_structs[i - 1], hyp_structs[j - 1])
            up = dp[i - 1][j] + GAP_PENALTY
            left = dp[i][j - 1] + GAP_PENALTY

            best = diag
            direction = "D"
            if up > best:
                best = up
                direction = "U"
            if left > best:
                best = left
                direction = "L"

            dp[i][j] = best
            trace[i][j] = direction

    # Traceback
    raw_pairs: List[Tuple[Optional[int], Optional[int]]] = []
    i, j = n, m
    while i > 0 or j > 0:
        move = trace[i][j]
        if move == "D":
            raw_pairs.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif move == "U":
            raw_pairs.append((i - 1, None))
            i -= 1
        else:
            raw_pairs.append((None, j - 1))
            j -= 1
    raw_pairs.reverse()

    aligned: List[AlignedToken] = []
    last_end_ms = 0

    for seq_idx, (r_idx, h_idx) in enumerate(raw_pairs):
        if r_idx is not None and h_idx is not None:
            ref_w = ref_tokens[r_idx]
            hyp_w = collapsed_hyps[h_idx]
            ref_s = ref_structs[r_idx]
            hyp_s = hyp_structs[h_idx]
            cat, rule_code = classify_pair(ref_s, hyp_s, dialect_profile)
            sc_attempt = sc_attempts.get(h_idx)

            if sc_attempt is not None and cat in {"correct", "regional_variant"}:
                cat = "self_correction"
                rule_code = None

            last_end_ms = hyp_w.end_ms
            aligned.append(
                AlignedToken(
                    seq_index=seq_idx,
                    ref_word=ref_w,
                    hyp_word=hyp_w.word if sc_attempt is None else f"{sc_attempt} → {hyp_w.word}",
                    start_ms=hyp_w.start_ms,
                    end_ms=hyp_w.end_ms,
                    asr_confidence=hyp_w.confidence,
                    auto_category=cat,
                    dialect_rule_code=rule_code,
                    effective_category=cat,
                    ref_phonology=ref_s.to_dict(),
                    hyp_phonology=hyp_s.to_dict(),
                    self_correction_attempt=sc_attempt,
                )
            )
        elif r_idx is not None and h_idx is None:
            ref_w = ref_tokens[r_idx]
            ref_s = ref_structs[r_idx]
            aligned.append(
                AlignedToken(
                    seq_index=seq_idx,
                    ref_word=ref_w,
                    hyp_word=None,
                    start_ms=max(0, last_end_ms - 150),
                    end_ms=last_end_ms + 450,
                    asr_confidence=None,
                    auto_category="omission",
                    dialect_rule_code=None,
                    effective_category="omission",
                    ref_phonology=ref_s.to_dict(),
                    hyp_phonology=None,
                )
            )
        else:
            assert h_idx is not None
            hyp_w = collapsed_hyps[h_idx]
            hyp_s = hyp_structs[h_idx]
            last_end_ms = hyp_w.end_ms
            aligned.append(
                AlignedToken(
                    seq_index=seq_idx,
                    ref_word=None,
                    hyp_word=hyp_w.word,
                    start_ms=hyp_w.start_ms,
                    end_ms=hyp_w.end_ms,
                    asr_confidence=hyp_w.confidence,
                    auto_category="insertion",
                    dialect_rule_code=None,
                    effective_category="insertion",
                    ref_phonology=None,
                    hyp_phonology=hyp_s.to_dict(),
                )
            )

    return aligned


def reclassify_tokens_for_dialect(
    tokens: Sequence[Dict[str, Any]],
    new_dialect_profile: str,
) -> List[Dict[str, Any]]:
    """Re-evaluate auto_category & dialect_rule_code when switching dialect profile.

    Preserves explicit teacher_override_category if set; otherwise updates effective_category.
    """
    updated: List[Dict[str, Any]] = []
    for tok in tokens:
        item = dict(tok)
        ref_w = item.get("ref_word")
        hyp_w = item.get("hyp_word")

        if ref_w and hyp_w:
            # Handle self-correction display format "attempt → final"
            if "→" in hyp_w:
                final_hyp = hyp_w.split("→")[-1].strip()
                ref_s = decompose_syllable(ref_w)
                hyp_s = decompose_syllable(final_hyp)
                cat, rule_code = classify_pair(ref_s, hyp_s, new_dialect_profile)
                if cat in {"correct", "regional_variant"}:
                    cat = "self_correction"
                    rule_code = None
            else:
                ref_s = decompose_syllable(ref_w)
                hyp_s = decompose_syllable(hyp_w)
                cat, rule_code = classify_pair(ref_s, hyp_s, new_dialect_profile)

            item["auto_category"] = cat
            item["dialect_rule_code"] = rule_code
            if not item.get("teacher_override_category"):
                item["effective_category"] = cat

        updated.append(item)
    return updated


def compute_metrics(
    tokens: Sequence[Dict[str, Any] | AlignedToken],
    duration_sec: float,
    grade: int = 2,
    semester: int = 1,
) -> ScoringResult:
    """Compute WCPM, Accuracy %, Risk Band, and error summary from aligned tokens."""
    error_counts: Dict[str, int] = {
        "tone_error": 0,
        "rime_reversal": 0,
        "onset_confusion": 0,
        "omission": 0,
        "insertion": 0,
        "unreadable": 0,
    }
    total_ref = 0
    effective_correct = 0
    dialect_excluded = 0
    self_corrections = 0

    for tok in tokens:
        if isinstance(tok, AlignedToken):
            ref_w = tok.ref_word
            eff = tok.effective_category
        else:
            ref_w = tok.get("ref_word")
            eff = tok.get("effective_category") or tok.get("auto_category")

        if ref_w is not None:
            total_ref += 1

        if eff in NON_PENALIZED_CATEGORIES:
            if ref_w is not None:
                effective_correct += 1
            if eff == "regional_variant":
                dialect_excluded += 1
            elif eff == "self_correction":
                self_corrections += 1
        elif eff in error_counts:
            error_counts[eff] += 1

    safe_duration = max(duration_sec, 5.0)
    wcpm = round((effective_correct / safe_duration) * 60.0, 1)
    accuracy_pct = round((effective_correct / max(total_ref, 1)) * 100.0, 1)

    norm_key = (max(1, min(3, grade)), max(1, min(2, semester)))
    on_track_wcpm, watch_wcpm, on_track_acc, watch_acc = RISK_NORMS.get(
        norm_key, (50.0, 35.0, 93.0, 86.0)
    )

    if wcpm >= on_track_wcpm and accuracy_pct >= on_track_acc:
        risk_band = "on_track"
    elif wcpm >= watch_wcpm and accuracy_pct >= watch_acc:
        risk_band = "watch"
    else:
        risk_band = "at_risk"

    return ScoringResult(
        wcpm=wcpm,
        accuracy_pct=accuracy_pct,
        risk_band=risk_band,
        total_ref_words=total_ref,
        effective_correct_count=effective_correct,
        dialect_excluded_count=dialect_excluded,
        self_correction_count=self_corrections,
        error_counts=error_counts,
        norm_info={
            "grade": grade,
            "semester": semester,
            "on_track_wcpm": on_track_wcpm,
            "watch_wcpm": watch_wcpm,
            "on_track_accuracy": on_track_acc,
            "watch_accuracy": watch_acc,
        },
    )


def align_and_score(
    passage_text: str,
    hyp_words: Sequence[HypothesisWord],
    duration_sec: float,
    dialect_profile: str = "south_hcm",
    grade: int = 2,
    semester: int = 1,
) -> Tuple[List[AlignedToken], ScoringResult]:
    """End-to-end alignment + Vietnamese phonological classification + risk scoring."""
    if dialect_profile not in DIALECT_PROFILES:
        dialect_profile = "south_hcm"

    ref_tokens = tokenize_vietnamese(passage_text)
    aligned = needleman_wunsch_align(ref_tokens, hyp_words, dialect_profile=dialect_profile)
    result = compute_metrics(aligned, duration_sec=duration_sec, grade=grade, semester=semester)
    return aligned, result
