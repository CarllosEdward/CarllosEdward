from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 16000


@dataclass
class TranscriptionResult:
    text: str
    language: str
    duration_s: float
    latency_s: float


class LocalTranscriber:
    """Transcricao local offline via faster-whisper. Motor principal do MVP (Fase 1)."""

    def __init__(self, model_size: str = "small", device: str = "cpu", compute_type: str = "int8"):
        from faster_whisper import WhisperModel

        self._model = WhisperModel(model_size, device=device, compute_type=compute_type)

    def transcribe(self, audio: np.ndarray, *, language: str, initial_prompt: str = "") -> TranscriptionResult:
        start = time.monotonic()
        segments, _info = self._model.transcribe(
            audio,
            language=language,
            initial_prompt=initial_prompt or None,
            vad_filter=True,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        latency_s = time.monotonic() - start
        duration_s = len(audio) / SAMPLE_RATE
        return TranscriptionResult(text=text, language=language, duration_s=duration_s, latency_s=latency_s)


class CloudTranscriberUnavailable(RuntimeError):
    pass


class CloudTranscriber:
    """Fallback de nuvem (Deepgram / Whisper API). Nao implementado no MVP - reservado para a Fase 3."""

    def transcribe(self, audio: np.ndarray, *, language: str, initial_prompt: str = "") -> TranscriptionResult:
        raise CloudTranscriberUnavailable(
            "Fallback de nuvem ainda nao implementado (Fase 3). "
            "Mantenha stt.fallback_nuvem: false no config.yaml."
        )
