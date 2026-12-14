"""Vietnamese linguistic analysis, dialect filtering, and sequence alignment engine."""

from .vietnamese_phonology import SyllableStructure, decompose_syllable, tokenize_vietnamese
from .dialect_profiles import DIALECT_PROFILES, DialectProfile, check_dialect_variant
from .alignment import (
    AlignedToken,
    ScoringResult,
    align_and_score,
    compute_metrics,
    reclassify_tokens_for_dialect,
)

__all__ = [
    "SyllableStructure",
    "decompose_syllable",
    "tokenize_vietnamese",
    "DIALECT_PROFILES",
    "DialectProfile",
    "check_dialect_variant",
    "AlignedToken",
    "ScoringResult",
    "align_and_score",
    "compute_metrics",
    "reclassify_tokens_for_dialect",
]
