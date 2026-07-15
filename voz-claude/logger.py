from __future__ import annotations

import logging
from pathlib import Path


def setup_logger(log_path: str | Path, level: str = "INFO") -> logging.Logger:
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("voz_claude")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    return logger


def log_transcription(
    logger: logging.Logger,
    text: str,
    *,
    language: str,
    duration_s: float,
    latency_s: float,
) -> None:
    logger.info(
        "transcricao idioma=%s duracao=%.2fs latencia=%.2fs texto=%r",
        language,
        duration_s,
        latency_s,
        text,
    )
