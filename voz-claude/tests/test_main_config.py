from main import build_dispatcher_config, load_config
from pathlib import Path


CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.yaml"


def test_load_config_le_yaml_padrao():
    cfg = load_config(CONFIG_PATH)
    assert cfg["idioma"] == "pt"
    assert cfg["entrega"]["modo"] == "ui"
    assert cfg["hotkey"]["push_to_talk"] == "ctrl+alt+space"


def test_build_dispatcher_config_usa_defaults_quando_faltando():
    dispatcher_cfg = build_dispatcher_config({})
    assert dispatcher_cfg.modo == "ui"
    assert dispatcher_cfg.janela_titulo == "Claude"
    assert dispatcher_cfg.enviar_enter is True


def test_build_dispatcher_config_le_do_yaml():
    cfg = load_config(CONFIG_PATH)
    dispatcher_cfg = build_dispatcher_config(cfg)
    assert dispatcher_cfg.modo == "ui"
    assert dispatcher_cfg.api_modelo == "claude-sonnet-5"
