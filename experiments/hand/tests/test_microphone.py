import sys
import threading

import numpy as np
import pytest

from boresight_hand.microphone import Microphone, MicrophoneError, recorder_command
from boresight_hand.voice import HOP


def recorder(code):
    return [sys.executable, "-c", code]


def test_samples_arrive_in_blocks_and_scaled():
    blocks, over = [], threading.Event()
    code = (
        "import sys, array; "
        "sys.stdout.buffer.write(array.array('h', [16384] * 320).tobytes())"
    )
    mic = Microphone(
        lambda s, t: blocks.append(s), lambda _: over.set(), recorder(code)
    )
    mic.start()
    assert over.wait(5)
    assert [len(b) for b in blocks] == [HOP, HOP]
    np.testing.assert_allclose(blocks[0], 0.5)


def test_a_recorder_that_fails_says_why():
    said, over = [], threading.Event()

    def ended(reason):
        said.append(reason)
        over.set()

    mic = Microphone(lambda s, t: None, ended, recorder("raise SystemExit('no mic')"))
    mic.start()
    assert over.wait(5)
    assert said == ["no mic"]


def test_stopping_is_not_a_failure():
    said = []
    mic = Microphone(
        lambda s, t: None, said.append, recorder("import time; time.sleep(60)")
    )
    mic.start()
    mic.stop()
    assert said == []


def test_which_recorder():
    assert recorder_command(None, lambda name: name)[0] == "parec"
    only_pipewire = {"pw-record": "x"}.get
    assert recorder_command("mic", only_pipewire)[:1] == ["pw-record"]
    assert "--target=mic" in recorder_command("mic", only_pipewire)
    with pytest.raises(MicrophoneError):
        recorder_command(None, lambda name: None)
