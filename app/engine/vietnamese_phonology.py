"""Vietnamese orthography & syllable phonology decomposition engine.

Decomposes any Vietnamese syllable into:
  - onset (Phụ âm đầu / 초성)
  - rime  (Vần / 운: medial + nucleus + coda, stripped of tone mark)
  - tone  (Thanh điệu / 성조: ngang, huyen, sac, hoi, nga, nang)
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, asdict
from typing import Dict, List, Tuple

# Complete mapping of precomposed Vietnamese vowels -> (base_vowel_without_tone, tone_name)
VOWEL_TONE_MAP: Dict[str, Tuple[str, str]] = {
    # a
    "a": ("a", "ngang"), "à": ("a", "huyen"), "á": ("a", "sac"),
    "ả": ("a", "hoi"), "ã": ("a", "nga"), "ạ": ("a", "nang"),
    # ă
    "ă": ("ă", "ngang"), "ằ": ("ă", "huyen"), "ắ": ("ă", "sac"),
    "ẳ": ("ă", "hoi"), "ẵ": ("ă", "nga"), "ặ": ("ă", "nang"),
    # â
    "â": ("â", "ngang"), "ầ": ("â", "huyen"), "ấ": ("â", "sac"),
    "ẩ": ("â", "hoi"), "ẫ": ("â", "nga"), "ậ": ("â", "nang"),
    # e
    "e": ("e", "ngang"), "è": ("e", "huyen"), "é": ("e", "sac"),
    "ẻ": ("e", "hoi"), "ẽ": ("e", "nga"), "ẹ": ("e", "nang"),
    # ê
    "ê": ("ê", "ngang"), "ề": ("ê", "huyen"), "ế": ("ê", "sac"),
    "ể": ("ê", "hoi"), "ễ": ("ê", "nga"), "ệ": ("ê", "nang"),
    # i
    "i": ("i", "ngang"), "ì": ("i", "huyen"), "í": ("i", "sac"),
    "ỉ": ("i", "hoi"), "ĩ": ("i", "nga"), "ị": ("i", "nang"),
    # o
    "o": ("o", "ngang"), "ò": ("o", "huyen"), "ó": ("o", "sac"),
    "ỏ": ("o", "hoi"), "õ": ("o", "nga"), "ọ": ("o", "nang"),
    # ô
    "ô": ("ô", "ngang"), "ồ": ("ô", "huyen"), "ố": ("ô", "sac"),
    "ổ": ("ô", "hoi"), "ỗ": ("ô", "nga"), "ộ": ("ô", "nang"),
    # ơ
    "ơ": ("ơ", "ngang"), "ờ": ("ơ", "huyen"), "ớ": ("ơ", "sac"),
    "ở": ("ơ", "hoi"), "ỡ": ("ơ", "nga"), "ợ": ("ơ", "nang"),
    # u
    "u": ("u", "ngang"), "ù": ("u", "huyen"), "ú": ("u", "sac"),
    "ủ": ("u", "hoi"), "ũ": ("u", "nga"), "ụ": ("u", "nang"),
    # ư
    "ư": ("ư", "ngang"), "ừ": ("ư", "huyen"), "ứ": ("ư", "sac"),
    "ử": ("ư", "hoi"), "ữ": ("ư", "nga"), "ự": ("ư", "nang"),
    # y
    "y": ("y", "ngang"), "ỳ": ("y", "huyen"), "ý": ("y", "sac"),
    "ỷ": ("y", "hoi"), "ỹ": ("y", "nga"), "ỵ": ("y", "nang"),
}

TONE_LABELS: Dict[str, Dict[str, str]] = {
    "ngang": {"vi": "Thanh ngang", "ko": "응앙(평성)"},
    "huyen": {"vi": "Thanh huyền", "ko": "후옌(하강)"},
    "sac": {"vi": "Thanh sắc", "ko": "삭(상승)"},
    "hoi": {"vi": "Thanh hỏi", "ko": "호이(꺾임)"},
    "nga": {"vi": "Thanh ngã", "ko": "응아(성문상승)"},
    "nang": {"vi": "Thanh nặng", "ko": "낭(낮은끊김)"},
}

BASE_VOWELS = set("aăâeêioôơuưy")

# Ordered longest-first for greedy orthographic onset matching
ONSETS: Tuple[str, ...] = (
    "ngh",
    "ch", "gh", "gi", "kh", "ng", "nh", "ph", "qu", "th", "tr",
    "b", "c", "d", "đ", "g", "h", "k", "l", "m", "n", "p", "r", "s", "t", "v", "x",
)

# Canonical phonemic equivalence for Vietnamese spelling rules (allographs)
ONSET_CANONICAL_MAP: Dict[str, str] = {
    "k": "c",
    "gh": "g",
    "ngh": "ng",
}

TOKEN_CLEAN_RE = re.compile(r"[^\wÀ-ỹĐđ]+", re.UNICODE)


@dataclass(frozen=True)
class SyllableStructure:
    raw: str
    normalized: str
    toneless: str
    onset: str
    canonical_onset: str
    rime: str
    tone: str

    def to_dict(self) -> Dict[str, str]:
        return asdict(self)


def normalize_word(word: str) -> str:
    """Normalize a Vietnamese token to lowercase NFC without outer punctuation."""
    nfc = unicodedata.normalize("NFC", word.strip().lower())
    cleaned = TOKEN_CLEAN_RE.sub("", nfc)
    return cleaned


def tokenize_vietnamese(text: str) -> List[str]:
    """Split Vietnamese passage text into clean syllable tokens preserving display form."""
    nfc = unicodedata.normalize("NFC", text.strip())
    raw_tokens = re.findall(r"[A-Za-zÀ-ỹĐđ]+", nfc)
    return [tok for tok in raw_tokens if tok]


def extract_tone_and_strip(normalized: str) -> Tuple[str, str]:
    """Extract the Vietnamese tone and return (toneless_string, tone_name)."""
    tone = "ngang"
    chars: List[str] = []
    for ch in normalized:
        if ch in VOWEL_TONE_MAP:
            base_v, ch_tone = VOWEL_TONE_MAP[ch]
            if ch_tone != "ngang":
                tone = ch_tone
            chars.append(base_v)
        else:
            chars.append(ch)
    return "".join(chars), tone


def decompose_syllable(word: str) -> SyllableStructure:
    """Decompose a Vietnamese word/syllable into onset, rime, and tone."""
    norm = normalize_word(word)
    if not norm:
        return SyllableStructure(
            raw=word,
            normalized="",
            toneless="",
            onset="",
            canonical_onset="",
            rime="",
            tone="ngang",
        )

    toneless, tone = extract_tone_and_strip(norm)

    onset = ""
    rime = toneless

    for cand in ONSETS:
        if toneless.startswith(cand):
            rest = toneless[len(cand):]
            if cand == "gi":
                # Special rule for 'gi':
                # 'gì' -> rest='' -> onset='gi', rime='i'
                # 'gìn' -> rest='n' (consonant) -> onset='gi', rime='in'
                # 'gió' -> rest='o' (vowel) -> onset='gi', rime='o'
                # 'giếng' -> rest='êng' (vowel) -> onset='gi', rime='iêng' (canonicalized to 'êng')
                if not rest or rest[0] not in BASE_VOWELS:
                    onset = "gi"
                    rime = "i" + rest
                else:
                    onset = "gi"
                    rime = rest
                break
            elif cand == "qu":
                if rest:
                    onset = "qu"
                    rime = rest
                else:
                    onset = "qu"
                    rime = ""
                break
            else:
                onset = cand
                rime = rest
                break

    canonical_onset = ONSET_CANONICAL_MAP.get(onset, onset)

    return SyllableStructure(
        raw=word,
        normalized=norm,
        toneless=toneless,
        onset=onset,
        canonical_onset=canonical_onset,
        rime=rime,
        tone=tone,
    )


def is_rime_metathesis(rime_a: str, rime_b: str) -> bool:
    """Detect whether two rimes are a reversal/transposition (e.g., 'ai' <-> 'ia', 'an' <-> 'na')."""
    if not rime_a or not rime_b or rime_a == rime_b:
        return False
    if rime_a == rime_b[::-1]:
        return True
    if len(rime_a) >= 2 and sorted(rime_a) == sorted(rime_b):
        return True
    return False


def phonetic_similarity(ref: SyllableStructure, hyp: SyllableStructure) -> float:
    """Compute [0.0, 1.0] Vietnamese phonological similarity between two syllables."""
    if not ref.normalized and not hyp.normalized:
        return 1.0
    if not ref.normalized or not hyp.normalized:
        return 0.0
    if ref.normalized == hyp.normalized:
        return 1.0

    score = 0.0
    # Onset match weight: 0.35
    if ref.canonical_onset == hyp.canonical_onset:
        score += 0.35
    elif (ref.onset, hyp.onset) in {
        ("v", "d"), ("d", "v"), ("v", "gi"), ("gi", "v"), ("d", "gi"), ("gi", "d"),
        ("tr", "ch"), ("ch", "tr"), ("s", "x"), ("x", "s"), ("r", "d"), ("d", "r"),
        ("r", "gi"), ("gi", "r"), ("l", "n"), ("n", "l"), ("b", "p"), ("p", "b"),
        ("d", "đ"), ("đ", "d"), ("t", "th"), ("th", "t"),
    }:
        score += 0.22

    # Rime match weight: 0.45
    if ref.rime == hyp.rime:
        score += 0.45
    elif is_rime_metathesis(ref.rime, hyp.rime):
        score += 0.25
    elif ref.rime and hyp.rime:
        # Character overlap (Jaccard) for partial rime similarity
        set_a, set_b = set(ref.rime), set(hyp.rime)
        overlap = len(set_a & set_b) / max(len(set_a | set_b), 1)
        score += 0.30 * overlap

    # Tone match weight: 0.20
    if ref.tone == hyp.tone:
        score += 0.20
    elif {ref.tone, hyp.tone} == {"hoi", "nga"}:
        score += 0.14

    return round(min(score, 0.99), 4)
