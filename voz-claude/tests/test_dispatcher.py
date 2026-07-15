import pytest

from dispatcher import Dispatcher, DispatcherConfig, DispatchError, prepare_text_for_clipboard


def test_prepare_text_for_clipboard_remove_controle():
    assert prepare_text_for_clipboard("  ola\tmundo \n") == "ola\tmundo"


def test_prepare_text_for_clipboard_preserva_quebras_de_linha():
    texto = "linha um\nlinha dois"
    assert prepare_text_for_clipboard(texto) == texto


def test_dispatcher_modo_desconhecido_levanta_erro():
    dispatcher = Dispatcher(DispatcherConfig(modo="xyz"))
    with pytest.raises(DispatchError):
        dispatcher.send("teste")


def test_dispatcher_texto_vazio_nao_faz_nada():
    dispatcher = Dispatcher(DispatcherConfig(modo="ui"))
    dispatcher.send("   ")
