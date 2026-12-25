import errno

import pytest

from boresight_balls import camera
from boresight_balls.camera import SteadyPicture


class Webcam:
    """Behaves as a UVC webcam: a value cannot be set while its automatic is
    on."""

    AUTOMATIC = {
        camera.EXPOSURE: (camera.AUTO_EXPOSURE, 3),
        camera.WHITE_BALANCE: (camera.AUTO_WHITE_BALANCE, 1),
    }

    def __init__(self, without=()):
        self.values = {
            camera.AUTO_EXPOSURE: 3,
            camera.EXPOSURE: 166,
            camera.AUTO_FRAME_RATE: 1,
            camera.AUTO_WHITE_BALANCE: 1,
            camera.WHITE_BALANCE: 4600,
            camera.GAIN: 64,
        }
        for control in without:
            del self.values[control]
        self.closed = False

    def get(self, control):
        if control not in self.values:
            raise OSError(errno.EINVAL, "no such control")
        return self.values[control]

    def set(self, control, value):
        self.get(control)
        automatic, on = self.AUTOMATIC.get(control, (None, None))
        if automatic is not None and self.values.get(automatic) == on:
            raise OSError(errno.EACCES, "inactive")
        self.values[control] = value

    def limits(self, control):
        return (50, 10000) if control == camera.EXPOSURE else (0, 10000)

    def close(self):
        self.closed = True


def test_the_picture_is_fixed_and_put_back():
    webcam, said = Webcam(), []
    before = dict(webcam.values)
    with SteadyPicture(webcam, 10, said.append):
        assert webcam.values == {
            camera.AUTO_EXPOSURE: camera.MANUAL,
            camera.EXPOSURE: 100,
            camera.AUTO_FRAME_RATE: 0,
            camera.AUTO_WHITE_BALANCE: 0,
            camera.WHITE_BALANCE: 4600,
            camera.GAIN: 64,
        }
    assert webcam.values == before
    assert webcam.closed and not said


def test_it_is_put_back_after_an_error():
    webcam = Webcam()
    before = dict(webcam.values)
    with pytest.raises(RuntimeError), SteadyPicture(webcam, 10):
        raise RuntimeError
    assert webcam.values == before


def test_a_missing_setting_is_reported_and_skipped():
    webcam, said = Webcam(without=[camera.AUTO_FRAME_RATE]), []
    with SteadyPicture(webcam, 10, said.append):
        assert webcam.values[camera.GAIN] == 64
        assert webcam.values[camera.AUTO_WHITE_BALANCE] == 0
    assert said == ["This webcam cannot fix the frame rate."]


def test_an_exposure_shorter_than_the_webcam_can_do_is_its_shortest():
    webcam = Webcam()
    with SteadyPicture(webcam, 0.1):
        assert webcam.values[camera.EXPOSURE] == 50
