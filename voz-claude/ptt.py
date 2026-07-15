from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

SAMPLE_RATE = 16000


def parse_hotkey(spec: str) -> frozenset[str]:
    """Converte 'ctrl+alt+space' em {'ctrl', 'alt', 'space'}."""
    return frozenset(part.strip().lower() for part in spec.split("+") if part.strip())


def is_combo_active(pressed: set[str], combo: frozenset[str]) -> bool:
    return bool(combo) and combo.issubset(pressed)


@dataclass
class RecordingBuffer:
    chunks: list[np.ndarray] = field(default_factory=list)

    def append(self, chunk: np.ndarray) -> None:
        self.chunks.append(np.array(chunk, copy=True))

    def as_array(self) -> np.ndarray:
        if not self.chunks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(self.chunks).astype(np.float32)

    def clear(self) -> None:
        self.chunks.clear()


class PushToTalk:
    """Push-to-talk por hotkey global: segure a combinacao para gravar, solte para transcrever.

    E' o modo primario em areas ruidosas (85+ dB), onde wake word contínua tem
    falso-negativo alto. Nao depende de wake word nem de MCP.
    """

    def __init__(self, hotkey: str, on_utterance: Callable[[np.ndarray], None]):
        self._combo = parse_hotkey(hotkey)
        self._on_utterance = on_utterance
        self._pressed: set[str] = set()
        self._recording = False
        self._buffer = RecordingBuffer()
        self._lock = threading.Lock()
        self._stream = None

    def _start_recording(self) -> None:
        import sounddevice as sd

        with self._lock:
            if self._recording:
                return
            self._recording = True
            self._buffer.clear()

        def callback(indata, _frames, _time_info, _status):
            self._buffer.append(indata[:, 0])

        self._stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=callback)
        self._stream.start()

    def _stop_recording(self) -> None:
        with self._lock:
            if not self._recording:
                return
            self._recording = False

        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

        audio = self._buffer.as_array()
        self._buffer.clear()
        if audio.size > 0:
            self._on_utterance(audio)

    def _on_key_event(self, event) -> None:
        name = (event.name or "").lower()
        if event.event_type == "down":
            was_active = is_combo_active(self._pressed, self._combo)
            self._pressed.add(name)
            if not was_active and is_combo_active(self._pressed, self._combo):
                self._start_recording()
        elif event.event_type == "up":
            was_active = is_combo_active(self._pressed, self._combo)
            self._pressed.discard(name)
            if was_active and not is_combo_active(self._pressed, self._combo):
                self._stop_recording()

    def run_forever(self) -> None:
        import keyboard

        keyboard.hook(self._on_key_event)
        keyboard.wait()
