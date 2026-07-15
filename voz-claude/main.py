from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from dispatcher import Dispatcher, DispatcherConfig
from logger import log_transcription, setup_logger
from ptt import PushToTalk
from stt import LocalTranscriber
from vocab import build_initial_prompt, load_vocab_terms

BASE_DIR = Path(__file__).resolve().parent


def load_config(path: str | Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def build_dispatcher_config(cfg: dict) -> DispatcherConfig:
    entrega = cfg.get("entrega", {})
    api = entrega.get("api", {})
    return DispatcherConfig(
        modo=entrega.get("modo", "ui"),
        janela_titulo=entrega.get("janela_titulo", "Claude"),
        delay_foco_s=entrega.get("delay_foco_s", 0.3),
        delay_colar_s=entrega.get("delay_colar_s", 0.2),
        enviar_enter=entrega.get("enviar_enter", True),
        api_modelo=api.get("modelo", "claude-sonnet-5"),
        api_max_tokens=api.get("max_tokens", 1024),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Agente de voz standalone para o Claude Desktop (Windows)")
    parser.add_argument("--config", default=str(BASE_DIR / "config.yaml"))
    args = parser.parse_args(argv)

    cfg = load_config(args.config)

    log_cfg = cfg.get("log", {})
    logger = setup_logger(
        BASE_DIR / log_cfg.get("arquivo", "logs/transcricoes.log"),
        level=log_cfg.get("nivel", "INFO"),
    )

    idioma = cfg.get("idioma", "pt")

    vocab_path = BASE_DIR / cfg.get("vocabulario", {}).get("arquivo", "vocab_termos.txt")
    terms = load_vocab_terms(vocab_path)
    initial_prompt = build_initial_prompt(terms)
    logger.info("vocabulario carregado: %d termos", len(terms))

    stt_cfg = cfg.get("stt", {})
    transcriber = LocalTranscriber(
        model_size=stt_cfg.get("modelo", "small"),
        device=stt_cfg.get("device", "cpu"),
        compute_type=stt_cfg.get("compute_type", "int8"),
    )

    dispatcher = Dispatcher(build_dispatcher_config(cfg), logger=logger)

    def on_utterance(audio) -> None:
        try:
            result = transcriber.transcribe(audio, language=idioma, initial_prompt=initial_prompt)
        except Exception:
            logger.exception("falha na transcricao")
            return

        if not result.text:
            logger.info("transcricao vazia, ignorando")
            return

        log_transcription(
            logger, result.text, language=result.language,
            duration_s=result.duration_s, latency_s=result.latency_s,
        )

        try:
            dispatcher.send(result.text)
        except Exception:
            logger.exception("falha ao entregar transcricao ao Claude")

    hotkey = cfg.get("hotkey", {}).get("push_to_talk", "ctrl+alt+space")
    logger.info("push-to-talk pronto. Segure '%s' para falar, solte para enviar. Ctrl+C para sair.", hotkey)

    ptt = PushToTalk(hotkey, on_utterance)
    try:
        ptt.run_forever()
    except KeyboardInterrupt:
        logger.info("encerrando por Ctrl+C")

    return 0


if __name__ == "__main__":
    sys.exit(main())
