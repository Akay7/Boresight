"""Runs models for another process, over stdin and stdout.

AMD's NPU runtime needs its own Python and its own Linux, so this file runs
inside the container, where nothing of this package is installed: it may
import only the standard library, NumPy and ONNX Runtime. `backend.py`
starts it and talks to it. The tests run it too, on the CPU.

    npu_worker.py '{"palm": {"path": "palm.onnx", "providers": [...]}, ...}'

Each message is a line of JSON, then the arrays it describes, as raw
float32. A request is {"model", "shape"}; the answer is {"shapes"} or
{"error"}. The first message out is {"ready": {model: [providers]}}.
"""

import json
import math
import os
import sys

import numpy as np


def main() -> None:
    # Runtimes print to stdout as they please, which would corrupt the
    # protocol: keep the real one, and send everything else to stderr.
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    source = sys.stdin.buffer

    def send(message, arrays=()):
        out.write(json.dumps(message).encode() + b"\n")
        for array in arrays:
            out.write(np.ascontiguousarray(array, np.float32).tobytes())
        out.flush()

    import onnxruntime as ort

    sessions = {}
    try:
        for name, model in json.loads(sys.argv[1]).items():
            options = ort.SessionOptions()
            options.intra_op_num_threads = model.get("threads", 4)
            sessions[name] = ort.InferenceSession(
                model["path"],
                options,
                providers=[
                    tuple(p) if isinstance(p, list) else p for p in model["providers"]
                ],
            )
    except Exception as error:
        send({"error": f"{type(error).__name__}: {error}"})
        return
    send({"ready": {name: s.get_providers() for name, s in sessions.items()}})

    while line := source.readline():
        request = json.loads(line)
        shape = request["shape"]
        data = source.read(4 * math.prod(shape))
        try:
            session = sessions[request["model"]]
            blob = np.frombuffer(data, np.float32).reshape(shape)
            outputs = session.run(None, {session.get_inputs()[0].name: blob})
        except Exception as error:
            send({"error": f"{type(error).__name__}: {error}"})
            continue
        send({"shapes": [list(o.shape) for o in outputs]}, outputs)


if __name__ == "__main__":
    main()
