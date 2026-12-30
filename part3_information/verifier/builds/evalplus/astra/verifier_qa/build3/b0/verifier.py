"""Fixed-input function grader. Public API: verify(task_id, code)."""

import fractions
import json
import math
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import tempfile
import time


_LIMIT = 4.0
_MAX_MESSAGE = 1 << 20
_FUNCTIONS = {
    "P001": "separate_paren_groups", "P003": "below_zero",
    "P021": "rescale_to_unit", "P044": "change_base",
    "P045": "triangle_area", "P049": "modp", "P051": "remove_vowels",
    "P068": "pluck", "P079": "decimal_to_binary", "P087": "get_row",
    "P091": "is_bored", "P097": "multiply", "P108": "count_nums",
    "P117": "select_words", "P122": "add_elements", "P129": "minPath",
    "P140": "fix_spaces", "P142": "sum_squares", "P148": "bf",
    "P150": "x_or_y",
}

# This worker receives source and arguments only: expected answers stay in the
# parent. Its result channel is separate from the submission's standard streams.
_WORKER = r'''
import json
import math
import numbers
import os
import resource
import sys
import types

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
reader = os.fdopen(int(sys.argv[1]), "r", encoding="utf-8")
writer = os.fdopen(int(sys.argv[2]), "w", encoding="utf-8", buffering=1)

def emit(message):
    data = json.dumps(message, ensure_ascii=True, allow_nan=False)
    if len(data) > 1048576:
        raise ValueError("result too large")
    writer.write(data + "\n")
    writer.flush()

def encode(value):
    numpy = sys.modules.get("numpy")
    if numpy is not None and isinstance(value, numpy.generic):
        value = value.item()
    if value is None or isinstance(value, (bool, str)):
        return ["atom", value]
    if isinstance(value, numbers.Integral):
        return ["atom", int(value)]
    if isinstance(value, float):
        if math.isfinite(value):
            return ["atom", float(value)]
        return ["float", repr(float(value))]
    if isinstance(value, list):
        return ["list", [encode(item) for item in value]]
    if isinstance(value, tuple):
        return ["tuple", [encode(item) for item in value]]
    if isinstance(value, numbers.Number):
        # Fractions, Decimals and numpy scalar numbers retain their numeric
        # equality without allowing pickle or executing code in the parent.
        if isinstance(value, numbers.Complex) and value.imag != 0:
            return ["complex", [encode(value.real), encode(value.imag)]]
        if isinstance(value, numbers.Complex):
            value = value.real
        try:
            numerator, denominator = value.as_integer_ratio()
        except AttributeError:
            numerator, denominator = value.numerator, value.denominator
        return ["ratio", [int(numerator), int(denominator)]]
    raise TypeError("unsupported result")

try:
    request = json.loads(reader.readline())
    module = types.ModuleType("submission")
    module.__file__ = "<submission>"
    sys.modules["submission"] = module
    exec(compile(request["code"], "<submission>", "exec"), module.__dict__)
    function = module.__dict__[request["function"]]
    if not callable(function):
        raise TypeError("entry point is not callable")
    emit(["ready"])
    for line in reader:
        message = json.loads(line)
        if message == ["stop"]:
            emit(["done"])
            break
        result = function(*message)
        emit(["result", encode(result)])
    else:
        raise EOFError("missing stop")
except BaseException:
    os._exit(1)
'''


def _decode(data):
    kind, value = data
    if kind == "atom":
        if value is None or type(value) in (bool, int, float, str):
            return value
    elif kind in ("list", "tuple"):
        items = [_decode(item) for item in value]
        return items if kind == "list" else tuple(items)
    elif kind == "float" and value in ("nan", "inf", "-inf"):
        return float(value)
    elif kind == "ratio":
        return fractions.Fraction(*value)
    elif kind == "complex":
        return complex(*(_decode(item) for item in value))
    raise ValueError("invalid result encoding")


def _close(actual, expected):
    # No relative tolerance, and in particular no acceptance of NaN/infinity.
    try:
        return math.isfinite(actual) and abs(actual - expected) <= 1e-6
    except (TypeError, ValueError, OverflowError):
        return False


def _matches(task_id, actual, expected):
    if task_id == "P021":
        return (isinstance(actual, list) and len(actual) == len(expected)
                and all(_close(a, b) for a, b in zip(actual, expected)))
    if task_id == "P045":
        return _close(actual, expected)
    return bool(actual == expected)


class _Channel:
    def __init__(self, write_fd, read_fd):
        self.write_fd = write_fd
        self.read_fd = read_fd
        self.buffer = bytearray()
        os.set_blocking(write_fd, False)
        os.set_blocking(read_fd, False)

    @staticmethod
    def _wait(fd, event, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        with selectors.DefaultSelector() as selector:
            selector.register(fd, event)
            if not selector.select(remaining):
                raise TimeoutError

    def send(self, message, deadline):
        data = memoryview((json.dumps(message, ensure_ascii=True,
                                      allow_nan=False) + "\n").encode("ascii"))
        while data:
            self._wait(self.write_fd, selectors.EVENT_WRITE, deadline)
            try:
                count = os.write(self.write_fd, data)
            except BlockingIOError:
                continue
            data = data[count:]

    def receive(self, deadline):
        while b"\n" not in self.buffer:
            self._wait(self.read_fd, selectors.EVENT_READ, deadline)
            try:
                block = os.read(self.read_fd, 65536)
            except BlockingIOError:
                continue
            if not block:
                raise EOFError
            self.buffer.extend(block)
            if len(self.buffer) > _MAX_MESSAGE:
                raise ValueError("result too large")
        line, _, rest = self.buffer.partition(b"\n")
        self.buffer = bytearray(rest)
        return json.loads(line)


def _run(task_id, code, cases):
    process = None
    descriptors = []
    with tempfile.TemporaryDirectory(prefix="function-grader-") as directory:
        try:
            child_read, parent_write = os.pipe()
            descriptors.extend((child_read, parent_write))
            parent_read, child_write = os.pipe()
            descriptors.extend((parent_read, child_write))
            deadline = time.monotonic() + _LIMIT
            environment = {
                "PATH": os.defpath, "LANG": "C.UTF-8",
                "HOME": directory, "TMPDIR": directory,
                "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
            }
            process = subprocess.Popen(
                [sys.executable, "-I", "-u", "-c", _WORKER,
                 str(child_read), str(child_write)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, cwd=directory, env=environment,
                pass_fds=(child_read, child_write), start_new_session=True,
            )
            for descriptor in (child_read, child_write):
                os.close(descriptor)
                descriptors.remove(descriptor)
            channel = _Channel(parent_write, parent_read)
            channel.send({"code": code, "function": _FUNCTIONS[task_id]}, deadline)
            if channel.receive(deadline) != ["ready"]:
                return "FAIL"
            for case in cases:
                deadline = time.monotonic() + _LIMIT
                # JSON creates fresh arguments on each call; mutation is fine.
                channel.send(case["args"], deadline)
                message = channel.receive(deadline)
                if (not isinstance(message, list) or len(message) != 2
                        or message[0] != "result"):
                    return "FAIL"
                actual = _decode(message[1])
                if not _matches(task_id, actual, _decode(case["expected"])):
                    return "FAIL"
            deadline = time.monotonic() + _LIMIT
            channel.send(["stop"], deadline)
            if channel.receive(deadline) != ["done"]:
                return "FAIL"
            if process.wait(timeout=max(0.001, deadline - time.monotonic())) != 0:
                return "FAIL"
            return "PASS"
        finally:
            if process is not None:
                # Kill descendants too, including when the main process exited.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=1)
            for descriptor in descriptors:
                try:
                    os.close(descriptor)
                except OSError:
                    pass


def verify(task_id: str, code: str) -> str:
    """Return PASS or FAIL; never execute submitted source in this process."""
    try:
        if (type(task_id) is not str or task_id not in _FUNCTIONS
                or type(code) is not str or len(code.encode("utf-8")) > _MAX_MESSAGE):
            return "FAIL"
        with (Path(__file__).resolve().parent / "cases.json").open(encoding="utf-8") as source:
            cases = json.load(source)[task_id]
        if not cases:
            return "FAIL"
        return _run(task_id, code, cases)
    except BaseException:
        return "FAIL"
