"""The listener without its models: here a sound is known by its pitch."""

import numpy as np
import pytest

from boresight_hand.voice import CLIP, HOP, LISTEN_S, RATE, BamListener, OnsetDetector

BAM, OTHER, COUGH, *MORE = PITCHES = 400, 1500, 3000, 5000, 6500


def embed(clip):
    """One direction for each pitch the tests use."""
    spectrum = np.abs(np.fft.rfft(clip))
    hz = np.fft.rfftfreq(len(clip), 1 / RATE)
    power = [spectrum[np.abs(hz - p) < 100].sum() for p in PITCHES]
    return np.array(power) / np.linalg.norm(power)


class Room:
    """A quiet room with a clock, fed in blocks as a microphone does."""

    def __init__(self, target, block=HOP):
        self.target, self.block, self.t = target, block, 0.0
        self.rng = np.random.default_rng(0)
        self.quiet(1.0)

    def _play(self, samples):
        out = []
        samples = samples + self.rng.normal(0, 0.001, len(samples))
        for i in range(0, len(samples), self.block):
            part = samples[i : i + self.block]
            self.t += len(part) / RATE
            out += self.target.feed(part, self.t)
        return out

    def quiet(self, seconds):
        return self._play(np.zeros(round(seconds * RATE)))

    def sound(self, pitch=BAM, loud=0.5, seconds=0.2, gap=0.4):
        n = round(seconds * RATE)
        wave = loud * np.sin(2 * np.pi * pitch * np.arange(n) / RATE)
        wave *= np.minimum(1, np.arange(n)[::-1] / (0.05 * RATE))
        return self._play(wave) + self.quiet(gap)


def trained(**shout):
    listener = BamListener(embed)
    room = Room(listener)
    for _ in range(BamListener.SHOUTS):
        assert room.sound(**shout) == []
    assert listener.ready
    return listener, room


@pytest.mark.parametrize("block", [HOP, 100, 1024])
def test_an_onset_is_timed_and_cut_out_whatever_the_block_size(block):
    room = Room(OnsetDetector(), block)
    began = room.t
    (sound,) = room.sound()
    assert sound.onset == pytest.approx(began, abs=0.03)
    assert len(sound.clip) == CLIP
    loud = np.flatnonzero(np.abs(sound.clip) > 0.05)
    assert (CLIP - loud[0]) / RATE == pytest.approx(LISTEN_S, abs=0.03)


def test_a_long_noise_is_one_onset():
    room = Room(OnsetDetector())
    assert len(room.sound(seconds=1.5)) == 1


def test_a_steady_noise_becomes_the_room():
    room = Room(OnsetDetector())
    hum = 0.05 * np.sin(2 * np.pi * 300 * np.arange(12 * RATE) / RATE)
    assert len(room._play(hum)) == 1
    louder = hum[: RATE // 4] * 15
    assert len(room._play(np.concatenate([hum, louder, hum]))) == 1


def test_a_microphone_that_opens_with_digital_silence():
    detector = OnsetDetector()
    detector.feed(np.zeros(RATE // 4), 0.25)
    room = Room(detector)
    assert len(room.sound()) == 1


def test_a_click_just_before_a_shout_is_not_learned():
    listener = BamListener(embed)
    room = Room(listener)
    for _ in range(BamListener.SHOUTS):
        room.sound(COUGH, loud=0.1, seconds=0.05, gap=0.3)
        room.sound(BAM, gap=0.6)
    assert listener.ready
    assert len(room.sound(BAM)) == 1
    assert room.sound(COUGH) == []


def test_bam_bam_is_two_shots():
    _, room = trained()
    assert len(room.sound(gap=0.25) + room.sound()) == 2


def test_a_shot_says_when_the_shout_began():
    _, room = trained()
    began = room.t
    (shot,) = room.sound()
    assert shot == pytest.approx(began, abs=0.03)


def test_another_sound_does_not_shoot():
    _, room = trained()
    assert room.sound(OTHER) == []


def test_the_same_word_said_quietly_does_not_shoot():
    _, room = trained(loud=0.5)
    assert len(room.sound(loud=0.3)) == 1
    assert room.sound(loud=0.05) == []


def test_a_cough_while_learning_is_left_out():
    listener = BamListener(embed)
    room = Room(listener)
    for pitch in (BAM, BAM, COUGH, BAM, BAM):
        room.sound(pitch)
    assert listener.ready
    assert len(room.sound(BAM)) == 1
    assert room.sound(COUGH) == []


def test_shouts_that_differ_are_asked_for_again():
    listener = BamListener(embed)
    room = Room(listener)
    for pitch in PITCHES:
        room.sound(pitch)
    assert not listener.ready
    assert listener.learned == 0
    assert "alike" in listener.problem
    for _ in range(BamListener.SHOUTS):
        room.sound()
    assert listener.ready and listener.problem is None


def test_restart_forgets_the_player():
    listener, room = trained()
    listener.restart()
    assert not listener.ready
    assert room.sound() == []
    assert listener.learned == 1
