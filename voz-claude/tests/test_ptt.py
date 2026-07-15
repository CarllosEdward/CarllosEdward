import numpy as np

from ptt import RecordingBuffer, is_combo_active, parse_hotkey


def test_parse_hotkey():
    assert parse_hotkey("ctrl+alt+space") == frozenset({"ctrl", "alt", "space"})
    assert parse_hotkey("  Ctrl + Alt + Space ") == frozenset({"ctrl", "alt", "space"})


def test_is_combo_active():
    combo = parse_hotkey("ctrl+alt+space")
    assert not is_combo_active(set(), combo)
    assert not is_combo_active({"ctrl", "alt"}, combo)
    assert is_combo_active({"ctrl", "alt", "space"}, combo)
    assert is_combo_active({"ctrl", "alt", "space", "shift"}, combo)


def test_is_combo_active_combo_vazio():
    assert not is_combo_active({"ctrl"}, frozenset())


def test_recording_buffer_concatena_chunks():
    buf = RecordingBuffer()
    buf.append(np.array([0.1, 0.2], dtype=np.float32))
    buf.append(np.array([0.3], dtype=np.float32))

    result = buf.as_array()
    assert result.dtype == np.float32
    np.testing.assert_allclose(result, [0.1, 0.2, 0.3], atol=1e-6)


def test_recording_buffer_vazio():
    buf = RecordingBuffer()
    assert buf.as_array().size == 0


def test_recording_buffer_clear():
    buf = RecordingBuffer()
    buf.append(np.array([0.1], dtype=np.float32))
    buf.clear()
    assert buf.as_array().size == 0
