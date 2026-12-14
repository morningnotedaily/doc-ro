"""Provider-agnostic ASR Adapter with deterministic key-free Mock Vietnamese ASR."""

from __future__ import annotations

import abc
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from app.config import settings
from app.engine.alignment import HypothesisWord
from app.engine.vietnamese_phonology import tokenize_vietnamese


@dataclass
class ASRTranscriptionResult:
    provider: str
    transcript: str
    words: List[HypothesisWord]
    duration_sec: float


class ASRProvider(abc.ABC):
    @abc.abstractmethod
    def transcribe(
        self,
        audio_path: Optional[Path],
        passage_text: str,
        duration_sec: float = 48.0,
        demo_scenario: Optional[str] = None,
    ) -> ASRTranscriptionResult:
        raise NotImplementedError


# Predefined realistic Vietnamese primary reading scenarios for zero-key hackathon demos
# Each scenario injects realistic Southern dialect variants + specific reading errors!
MOCK_MUTATIONS: Dict[str, Dict[str, str]] = {
    # Balanced realistic Grade 2 child with Southern dialect variants + 2 tone errors + 1 rime + 1 onset
    "south_hcm_typical": {
        "về": "dề",          # Southern v <-> d variant (excluded in south_hcm, error in north_hanoi!)
        "gió": "dó",         # Southern gi <-> d variant (excluded in south_hcm)
        "nghỉ": "nghĩ",      # Southern hoi <-> nga variant (excluded in south_hcm, tone_error in north_hanoi!)
        "hỏi": "hõi",        # Southern hoi <-> nga variant (excluded in south_hcm, tone_error in north_hanoi!)
        "trăng": "chăng",    # Southern tr <-> ch variant
        "sữa": "xữa",        # Southern s <-> x variant
        "bán": "bàn",        # Genuine tone_error (sac -> huyen)
        "ngủ": "ngụ",        # Genuine tone_error (hoi -> nang)
        "sách": "sạch",      # Genuine tone_error (sac -> nang)
        "ngoan": "ngoan",    # Kept accurate
        "quên": "quăn",      # Genuine rime_reversal / rime error
        "bạn": "pạn",        # Genuine onset_confusion (b -> p)
        "đường": "dường",    # Genuine onset_confusion (đ -> d)
    },
    # Higher risk student needing support (more tone, rime reversal, omission)
    "at_risk_reader": {
        "về": "dề",          # Southern dialect variant
        "nghỉ": "nghĩ",      # Southern dialect variant
        "hỏi": "hõi",        # Southern dialect variant
        "nắng": "nằng",      # tone_error
        "sáng": "sàng",      # tone_error
        "mới": "mợi",        # tone_error
        "hoa": "hao",        # rime_reversal (oa -> ao metathesis!)
        "mưa": "mưi",        # rime_reversal
        "bên": "băn",        # rime_reversal
        "đẹp": "dẹp",        # onset_confusion (đ -> d)
        "lớp": "nớp",        # onset_confusion (l -> n)
        "học": "họp",        # rime_reversal
    },
    # Fluent reader with Southern dialect accent (shows dialect filter prevents false positives!)
    "fluent_southern": {
        "về": "dề",          # Southern dialect variant
        "gió": "dó",         # Southern dialect variant
        "vườn": "dườn",      # Southern dialect variant
        "nghỉ": "nghĩ",      # Southern dialect variant
        "hỏi": "hõi",        # Southern dialect variant
        "biển": "biễn",      # Southern hoi <-> nga variant
        "nhỏ": "nhõ",        # Southern hoi <-> nga variant
        "trường": "chường",  # Southern tr <-> ch variant
        "sáng": "xáng",      # Southern s <-> x variant
    },
}


class MockVietnameseASRProvider(ASRProvider):
    """Deterministic Vietnamese ASR mock producing realistic word timestamps & speech patterns."""

    name = "mock-vi-asr-v1"

    def transcribe(
        self,
        audio_path: Optional[Path],
        passage_text: str,
        duration_sec: float = 48.0,
        demo_scenario: Optional[str] = None,
    ) -> ASRTranscriptionResult:
        scenario = demo_scenario or "south_hcm_typical"
        mutations = MOCK_MUTATIONS.get(scenario, MOCK_MUTATIONS["south_hcm_typical"])
        ref_tokens = tokenize_vietnamese(passage_text)

        words: List[HypothesisWord] = []
        total_words = max(len(ref_tokens), 1)
        avg_slot_ms = int((max(duration_sec, 12.0) * 1000) / (total_words + 2))
        cursor_ms = 220

        # Track how many omissions / self-corrections we inject so it stays realistic
        omitted_once = False
        self_corrected_once = False

        for idx, tok in enumerate(ref_tokens):
            low = tok.lower()

            # Inject 1 realistic omission for at_risk or typical readers
            if scenario in {"south_hcm_typical", "at_risk_reader"} and not omitted_once and idx == max(4, total_words // 3):
                omitted_once = True
                cursor_ms += int(avg_slot_ms * 0.5)
                continue
            if scenario == "at_risk_reader" and idx == max(10, (total_words * 2) // 3):
                cursor_ms += int(avg_slot_ms * 0.6)
                continue

            # Inject 1 realistic self-correction (stumble then recover!)
            if not self_corrected_once and idx == max(6, total_words // 2) and len(low) >= 2:
                self_corrected_once = True
                # Create a minor stumble word with different tone or initial
                stumble = low[:-1] + ("a" if low[-1] != "a" else "o")
                stumble_dur = max(240, int(avg_slot_ms * 0.42))
                words.append(
                    HypothesisWord(
                        word=stumble,
                        start_ms=cursor_ms,
                        end_ms=cursor_ms + stumble_dur,
                        confidence=0.71,
                    )
                )
                cursor_ms += stumble_dur + 110
                corr_dur = max(320, int(avg_slot_ms * 0.65))
                words.append(
                    HypothesisWord(
                        word=tok,
                        start_ms=cursor_ms,
                        end_ms=cursor_ms + corr_dur,
                        confidence=0.94,
                    )
                )
                cursor_ms += corr_dur + 95
                continue

            # Apply scenario phonetic/dialect mutation if matched
            spoken = mutations.get(low, tok)
            if tok and tok[0].isupper() and spoken:
                spoken = spoken[0].upper() + spoken[1:]

            conf = 0.96 if spoken.lower() == low else 0.84
            # Slight natural cadence variation
            word_dur = max(280, int(avg_slot_ms * (0.78 + (idx % 3) * 0.08)))
            words.append(
                HypothesisWord(
                    word=spoken,
                    start_ms=cursor_ms,
                    end_ms=cursor_ms + word_dur,
                    confidence=conf,
                )
            )
            cursor_ms += word_dur + 90

        actual_duration = round(max(duration_sec, (cursor_ms + 300) / 1000.0), 1)
        transcript = " ".join(w.word for w in words)
        return ASRTranscriptionResult(
            provider=self.name,
            transcript=transcript,
            words=words,
            duration_sec=actual_duration,
        )


class OpenAIWhisperASRProvider(ASRProvider):
    """Adapter for OpenAI Whisper / gpt-4o-transcribe (falls back to mock if key missing)."""

    name = "openai-whisper"

    def transcribe(
        self,
        audio_path: Optional[Path],
        passage_text: str,
        duration_sec: float = 48.0,
        demo_scenario: Optional[str] = None,
    ) -> ASRTranscriptionResult:
        if not settings.openai_api_key or audio_path is None or not audio_path.exists():
            fallback = MockVietnameseASRProvider().transcribe(
                audio_path, passage_text, duration_sec, demo_scenario
            )
            fallback.provider = f"{self.name} (fallback:mock)"
            return fallback

        import httpx

        with audio_path.open("rb") as f:
            resp = httpx.post(
                "https://api.openai.com/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                data={
                    "model": "whisper-1",
                    "language": "vi",
                    "response_format": "verbose_json",
                    "timestamp_granularities[]": "word",
                },
                files={"file": (audio_path.name, f, "audio/wav")},
                timeout=60.0,
            )
            resp.raise_for_status()
            payload = resp.json()

        raw_words = payload.get("words") or []
        words = [
            HypothesisWord(
                word=w["word"].strip(),
                start_ms=int(float(w.get("start", 0)) * 1000),
                end_ms=int(float(w.get("end", 0.3)) * 1000),
                confidence=0.90,
            )
            for w in raw_words
            if w.get("word", "").strip()
        ]
        return ASRTranscriptionResult(
            provider=self.name,
            transcript=payload.get("text", " ".join(w.word for w in words)),
            words=words,
            duration_sec=float(payload.get("duration") or duration_sec),
        )


def get_asr_provider(provider_name: Optional[str] = None) -> ASRProvider:
    selected = (provider_name or settings.asr_provider or "mock").lower()
    if selected == "openai":
        return OpenAIWhisperASRProvider()
    return MockVietnameseASRProvider()
