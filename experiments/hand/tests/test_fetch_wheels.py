"""The wheel downloader, against a server on this machine."""

import hashlib
import importlib.util
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "fetch_wheels", Path(__file__).parents[1] / "npu/fetch_wheels.py"
)
fetch_wheels = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch_wheels)

WHEEL = b"a wheel" * 1000
NAME = "voe-1.9.0-py3-none-linux_x86_64.whl"
PAGE = f'<a href="{NAME}#sha256={hashlib.sha256(WHEEL).hexdigest()}">{NAME}</a>'


@pytest.fixture
def server(monkeypatch):
    """Serves `answers[path]`, one after another, the last one for ever."""
    monkeypatch.setattr(fetch_wheels.time, "sleep", lambda s: None)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            left = http.answers.get(self.path, [(404, b"")])
            status, body = left.pop(0) if len(left) > 1 else left[0]
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args): ...

    http = HTTPServer(("127.0.0.1", 0), Handler)
    http.index = f"http://127.0.0.1:{http.server_port}/"
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield http
    http.shutdown()
    http.server_close()


def test_a_refusal_is_tried_again(server, tmp_path):
    server.answers = {
        "/voe/": [(403, b"denied"), (200, PAGE.encode())],
        f"/voe/{NAME}": [(403, b"denied"), (200, WHEEL)],
    }
    path = fetch_wheels.download(*fetch_wheels.find("voe", server.index), tmp_path)
    assert path.name == NAME
    assert path.read_bytes() == WHEEL


def test_a_damaged_wheel_is_not_kept(server, tmp_path):
    server.answers = {
        "/voe/": [(200, PAGE.encode())],
        f"/voe/{NAME}": [(200, WHEEL[:-1])],
    }
    with pytest.raises(EOFError, match="damaged"):
        fetch_wheels.download(*fetch_wheels.find("voe", server.index), tmp_path)
    assert not list(tmp_path.glob("*.whl"))


def test_a_lasting_refusal_stops_the_install(server):
    server.answers = {"/voe/": [(403, b"denied")]}
    with pytest.raises(OSError):
        fetch_wheels.find("voe", server.index)


def test_a_wheel_already_there_is_checked_and_kept(server, tmp_path):
    server.answers = {"/voe/": [(200, PAGE.encode())]}  # the wheel itself: 404
    found = fetch_wheels.find("voe", server.index)
    (tmp_path / NAME).write_bytes(WHEEL)
    assert fetch_wheels.download(*found, tmp_path).read_bytes() == WHEEL
    (tmp_path / NAME).write_bytes(b"cut short")
    with pytest.raises(OSError):
        fetch_wheels.download(*found, tmp_path)
