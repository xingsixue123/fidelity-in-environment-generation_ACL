"""Validator for the gzip_compression task.

{"compressed_data": bytes}: bytes subclasses are converted to plain bytes
(through the buffer protocol); bytearray, memoryview, str etc. are rejected.
Accept iff the data is a gzip stream that gzip.decompress turns back into
exactly the plaintext (multi-member streams and any optional header fields
allowed; zlib-wrapped or raw deflate data are rejected because they are not
gzip) and len(data) <= ceil(1.001 * len(gzip.compress(plaintext, 9, mtime=0))).
Decompression mirrors gzip.decompress but is bounded by len(plaintext), so a
decompression bomb cannot exhaust memory.
"""
import gzip
import io
import math
import struct
import zlib
import numpy as np

# ---------------------------------------------------------------------------
# Shared defensive helpers (copied verbatim into every validator so that each
# file stays self-contained).
#
# Accepted containers: builtin list / tuple (exact types), plain numpy.ndarray
# (exact type, not subclasses), dict (read through dict.get so that overridden
# __getitem__ in subclasses is never executed).  Accepted scalars: builtin
# int / float / complex / str / None and numpy's own scalar types.  bool and
# numpy.bool_ are never accepted as numbers.  Anything else (generators, lazy
# wrappers, ndarray subclasses, custom number classes, ...) is rejected, so a
# solver cannot defer work into the untimed validator.
# ---------------------------------------------------------------------------
import math as _math
import numpy as _np

_MISSING = object()
_NONE_T = type(None)
_DTYPE_CAT = {"i": "i", "u": "i", "f": "f", "c": "c", "U": "s"}


def _cat(t):
    """Category of a scalar type: i(nt) f(loat) c(omplex) s(tr) n(one) or None."""
    if t is float:
        return "f"
    if t is int:
        return "i"
    if t is complex:
        return "c"
    if t is str:
        return "s"
    if t is _NONE_T:
        return "n"
    try:
        if issubclass(t, _np.generic) and t.__module__ == "numpy":
            if issubclass(t, _np.bool_):
                return None
            if issubclass(t, _np.integer):
                return "i"
            if issubclass(t, _np.floating):
                return "f"
            if issubclass(t, _np.complexfloating):
                return "c"
    except Exception:
        return None
    return None


def _tree_ok(x, depth, kinds, found):
    """True if x is a depth-`depth` nested structure of allowed scalars."""
    t = type(x)
    if t is _np.ndarray:
        if x.ndim != depth:
            return False
        if x.dtype.kind == "O":
            return _tree_ok(x.tolist(), depth, kinds, found)
        c = _DTYPE_CAT.get(x.dtype.kind)
        if c is None or c not in kinds:
            return False
        if x.size:
            found.add(c)
        return True
    if depth == 0:
        c = _cat(t)
        if c is None or c not in kinds:
            return False
        found.add(c)
        return True
    if t is not list and t is not tuple:
        return False
    if depth == 1:
        for tt in set(map(type, x)):
            if tt is _np.ndarray:
                for e in x:
                    if type(e) is _np.ndarray and not _tree_ok(e, 0, kinds, found):
                        return False
                continue
            c = _cat(tt)
            if c is None or c not in kinds:
                return False
            found.add(c)
        return True
    for e in x:
        if not _tree_ok(e, depth - 1, kinds, found):
            return False
    return True


def _real_array(x, depth, shape=None, finite=True, allow_none=False):
    """Convert a nested list/tuple/ndarray of real numbers to float64.

    Returns None when the structure, types or shape are wrong.  With
    allow_none=True, None entries are returned as NaN (callers must separate
    them from genuine NaN themselves)."""
    try:
        kinds = "if" + ("n" if allow_none else "")
        found = set()
        if not _tree_ok(x, depth, kinds, found):
            return None
        a = _np.array(x, dtype=_np.float64)
        if a.ndim != depth:
            return None
        if shape is not None and tuple(a.shape) != tuple(shape):
            return None
        if finite and not _np.all(_np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _int_array(x, depth, shape=None, allow_integral_float=False):
    """Convert a nested structure of integers to int64 (None on failure).

    Integral floats (3.0) are accepted only if allow_integral_float."""
    try:
        kinds = "if" if allow_integral_float else "i"
        found = set()
        if not _tree_ok(x, depth, kinds, found):
            return None
        if "f" in found:
            a = _np.array(x, dtype=_np.float64)
            if not _np.all(_np.isfinite(a)) or not _np.all(a == _np.round(a)):
                return None
            if a.size and (a.max() > 2.0 ** 62 or a.min() < -(2.0 ** 62)):
                return None
            a = a.astype(_np.int64)
        else:
            a = _np.array(x)
            if a.size == 0:
                a = a.astype(_np.int64)
            if a.dtype.kind not in "iu":
                return None
            if a.dtype.kind == "u" and a.size and a.max() > _np.iinfo(_np.int64).max:
                return None
            a = a.astype(_np.int64)
        if a.ndim != depth:
            return None
        if shape is not None and tuple(a.shape) != tuple(shape):
            return None
        return a
    except Exception:
        return None


def _complex_array(x, depth, shape=None, allow_str=False):
    """Convert a nested structure of real/complex numbers (and, if allowed,
    numpy-parsable strings such as '1+2j') to complex128, finite only."""
    try:
        kinds = "ifc" + ("s" if allow_str else "")
        found = set()
        if not _tree_ok(x, depth, kinds, found):
            return None
        a = _np.array(x, dtype=_np.complex128)
        if a.ndim != depth:
            return None
        if shape is not None and tuple(a.shape) != tuple(shape):
            return None
        if not _np.all(_np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _get(d, key):
    """dict lookup that never runs code of dict subclasses; _MISSING if absent."""
    if not isinstance(d, dict):
        return _MISSING
    try:
        return dict.get(d, key, _MISSING)
    except Exception:
        return _MISSING


def _real_scalar(x):
    """A real finite number (int/float, numpy or builtin, not bool) or None."""
    c = _cat(type(x))
    if c not in ("i", "f"):
        if type(x) is _np.ndarray and x.ndim == 0 and _DTYPE_CAT.get(x.dtype.kind) in ("i", "f"):
            x = x.item()
        else:
            return None
    try:
        v = float(x)
    except Exception:
        return None
    if not _math.isfinite(v):
        return None
    return v
# ---------------------------------------------------------------------------


import hashlib as _hashlib
from collections import OrderedDict as _OrderedDict


def _problem_key(*parts):
    """Content hash of the arrays defining a problem (for result caching)."""
    h = _hashlib.sha256()
    for p in parts:
        a = _np.ascontiguousarray(p)
        h.update(str(a.dtype).encode())
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    return h.hexdigest()


class _LRU:
    """Tiny LRU cache for deterministic, expensive reference results."""

    def __init__(self, size):
        self.size = size
        self.d = _OrderedDict()

    def get(self, key):
        if key in self.d:
            self.d.move_to_end(key)
            return self.d[key]
        return None

    def put(self, key, value):
        self.d[key] = value
        self.d.move_to_end(key)
        while len(self.d) > self.size:
            self.d.popitem(last=False)
# ---------------------------------------------------------------------------



def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _read_header(fp):
    """Same logic as gzip._read_gzip_header (CPython 3.11)."""
    magic = fp.read(2)
    if magic == b"":
        return None
    if magic != b"\037\213":
        raise gzip.BadGzipFile("Not a gzipped file")
    hdr = fp.read(8)
    if len(hdr) != 8:
        raise EOFError("truncated header")
    method, flag, _mtime = struct.unpack("<BBIxx", hdr)
    if method != 8:
        raise gzip.BadGzipFile("Unknown compression method")
    if flag & 4:  # FEXTRA
        raw = fp.read(2)
        if len(raw) != 2:
            raise EOFError("truncated header")
        (extra_len,) = struct.unpack("<H", raw)
        if len(fp.read(extra_len)) != extra_len:
            raise EOFError("truncated header")
    if flag & 8:  # FNAME
        while True:
            s = fp.read(1)
            if not s or s == b"\000":
                break
    if flag & 16:  # FCOMMENT
        while True:
            s = fp.read(1)
            if not s or s == b"\000":
                break
    if flag & 2:  # FHCRC
        if len(fp.read(2)) != 2:
            raise EOFError("truncated header")
    return True


def _bounded_gunzip(data, limit):
    """gzip.decompress semantics; returns None if output would exceed limit."""
    members = []
    total = 0
    while True:
        fp = io.BytesIO(data)
        if _read_header(fp) is None:
            return b"".join(members)
        do = zlib.decompressobj(wbits=-zlib.MAX_WBITS)
        budget = limit - total
        out = do.decompress(data[fp.tell():], budget + 1)
        if len(out) > budget:
            return None
        chunks = [out]
        size = len(out)
        while not do.eof and do.unconsumed_tail:
            out = do.decompress(do.unconsumed_tail, budget - size + 1)
            size += len(out)
            if size > budget:
                return None
            chunks.append(out)
            if not out and do.unconsumed_tail and not do.eof:
                # no progress possible with remaining input
                break
        dec = b"".join(chunks)
        if not do.eof or len(do.unused_data) < 8:
            raise EOFError("Compressed file ended before the end-of-stream marker was reached")
        crc, length = struct.unpack("<II", do.unused_data[:8])
        if crc != zlib.crc32(dec):
            raise gzip.BadGzipFile("CRC check failed")
        if length != (len(dec) & 0xFFFFFFFF):
            raise gzip.BadGzipFile("Incorrect length of data produced")
        members.append(dec)
        total += len(dec)
        data = do.unused_data[8:].lstrip(b"\x00")


def _check(problem, solution):
    plaintext = _get(problem, "plaintext")
    if not isinstance(plaintext, (bytes, bytearray)):
        return False
    plaintext = bytes(memoryview(plaintext))
    data = _get(solution, "compressed_data")
    if not isinstance(data, bytes):
        return False
    data = bytes(memoryview(data))
    ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
    if len(data) > math.ceil(1.001 * ref_len):
        return False
    out = _bounded_gunzip(data, len(plaintext))
    if out is None or out != plaintext:
        return False
    # final confirmation with the standard library (output is now known to be bounded)
    return gzip.decompress(data) == plaintext
