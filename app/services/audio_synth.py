"""Synthesizes real playable WAV audio aligned to word timestamps for offline demos.

Each Vietnamese syllable is synthesized with a pitch contour reflecting its actual
Vietnamese tone (ngang=flat, huyen=falling, sac=rising, hoi=dip-rise, nga=broken-rise,
nang=short-low) so teachers clicking any word in the Error Map hear distinct, genuine
audio slices synchronized to [start_ms, end_ms].
"""

from __future__ import annotations

from array import array
import math
import wave
from pathlib import Path
from typing import Sequence

from app.engine.alignment import HypothesisWord
from app.engine.vietnamese_phonology import decompose_syllable

SAMPLE_RATE = 8000


def _tone_pitch_hz(tone: str, progress: float, base_hz: float = 240.0) -> float:
    """Return fundamental frequency (Hz) following Vietnamese 6-tone F0 contours."""
    if tone == "ngang":
        return base_hz
    if tone == "huyen":
        return base_hz * (0.96 - 0.24 * progress)
    if tone == "sac":
        return base_hz * (0.95 + 0.42 * (progress ** 1.2))
    if tone == "hoi":
        # Dipping then slight rise
        return base_hz * (0.92 - 0.28 * math.sin(math.pi * progress) + 0.12 * progress)
    if tone == "nga":
        # Rising with glottal dip mid-syllable
        return base_hz * (0.95 + 0.48 * progress)
    if tone == "nang":
        return base_hz * (0.82 - 0.30 * progress)
    return base_hz


def synthesize_reading_wav(
    output_path: Path,
    words: Sequence[HypothesisWord],
    total_duration_sec: float,
) -> Path:
    """Generate a clean 16kHz mono WAV file aligned to the exact word timestamps."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    max_ms = max(
        int(total_duration_sec * 1000),
        max((w.end_ms for w in words), default=2000) + 300,
    )
    num_samples = int((max_ms / 1000.0) * SAMPLE_RATE)
    pcm = array("h", [0]) * num_samples
    two_pi_sr = (2.0 * math.pi) / SAMPLE_RATE
    sin = math.sin

    for idx, hw in enumerate(words):
        syll = decompose_syllable(hw.word)
        start_idx = max(0, int((hw.start_ms / 1000.0) * SAMPLE_RATE))
        end_idx = min(num_samples, int((hw.end_ms / 1000.0) * SAMPLE_RATE))
        length = end_idx - start_idx
        if length <= 10:
            continue

        base_hz = 255.0 + ((idx * 17) % 28)
        phase = 0.0
        inv_len = 1.0 / length
        tone = syll.tone

        for s in range(length):
            t = s * inv_len
            freq = _tone_pitch_hz(tone, t, base_hz=base_hz)
            phase += freq * two_pi_sr

            env = 1.0
            if t < 0.12:
                env = t * 8.333
            elif t > 0.80:
                env = (1.0 - t) * 5.0

            if tone == "nga" and 0.38 < t < 0.52:
                env *= 0.25
            elif tone == "nang" and t > 0.65:
                env *= 0.15

            sample = (0.60 * sin(phase) + 0.30 * sin(2.0 * phase)) * env * 10500.0
            pos = start_idx + s
            mixed = pcm[pos] + int(sample)
            if mixed > 32000:
                mixed = 32000
            elif mixed < -32000:
                mixed = -32000
            pcm[pos] = mixed

    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())

    return output_path
