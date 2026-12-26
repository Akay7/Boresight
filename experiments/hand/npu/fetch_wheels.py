"""Downloads AMD's Ryzen AI wheels, from AMD only, and checks them.

    fetch_wheels.py VERSION DIR

AMD's own script asks its package index and PyPI together, and ignores the
index's refusals, which it answers to quick requests. Unrelated projects on
PyPI have some of the same names, so a refusal could install one of them.
"""

import concurrent.futures
import hashlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

INDEX = "https://pypi.amd.com/acas/ryzenai/{}/linux/simple/"
PACKAGES = """
    aianalyzer cardano flexml flexml-metadata flexmlrt hlsip llvm-aie
    mldebug-xdp mlprofilerengine onnxruntime-providers-ryzenai
    onnxruntime-vitisai ryzenai-dynamic-dispatch ryzenai-dynamic-dispatch-bins
    ryzenai-onnx-utils vaianalyze vaitrace vitis-aie-essentials vitis-mllib voe
""".split()
TRIES = 8


def patiently(fetch):
    """AMD's server refuses quick requests for a while, then answers."""
    for attempt in range(TRIES):
        try:
            return fetch()
        except urllib.error.URLError, OSError, EOFError:
            if attempt == TRIES - 1:
                raise
            time.sleep(5 * (attempt + 1))


def find(package: str, index: str) -> tuple[str, str]:
    """The newest wheel's address and SHA-256."""
    page_url = f"{index}{package}/"

    def fetch():
        with urllib.request.urlopen(page_url, timeout=60) as response:
            return response.read().decode()

    links = re.findall(r'href="([^"]+\.whl)#sha256=([0-9a-f]{64})"', patiently(fetch))
    if not links:
        raise SystemExit(f"no wheel for {package} at {page_url}")
    link, sha256 = links[-1]
    return urllib.parse.urljoin(page_url, link), sha256


def download(url: str, sha256: str, folder: Path) -> Path:
    path = folder / urllib.parse.unquote(url.rsplit("/", 1)[1])
    if path.exists():  # from an earlier run that did not finish
        with path.open("rb") as file:
            if hashlib.file_digest(file, "sha256").hexdigest() == sha256:
                return path

    def fetch():
        digest = hashlib.sha256()
        partial = path.with_suffix(".part")
        with (
            urllib.request.urlopen(url, timeout=60) as response,
            partial.open("wb") as out,
        ):
            while block := response.read(1 << 20):
                digest.update(block)
                out.write(block)
        if digest.hexdigest() != sha256:
            raise EOFError(f"{path.name} arrived damaged")
        partial.replace(path)

    patiently(fetch)
    return path


def main() -> None:
    index, folder = INDEX.format(sys.argv[1]), Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    found = [find(package, index) for package in PACKAGES]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for path in pool.map(lambda wheel: download(*wheel, folder), found):
            print(f"{path.name}  {path.stat().st_size / 1e6:.0f} MB", flush=True)


if __name__ == "__main__":
    main()
