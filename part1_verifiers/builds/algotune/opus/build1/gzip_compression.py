"""Validator for gzip_compression.

A solution is accepted iff
  * it is a dict with "compressed_data" of type bytes (bytearray/memoryview also accepted),
  * its length is <= the length of gzip.compress(plaintext, compresslevel=9, mtime=0) (the reference output),
  * it is a valid gzip stream (one or more gzip members, magic bytes present, CRC32 and ISIZE trailers verified,
    zero padding between/after members tolerated as by Python's gzip module, no other trailing garbage) whose
    decompressed content equals the plaintext byte-for-byte. Decompression is bounded so decompression bombs are
    rejected cheaply.
"""
import gzip
import math
import numbers
import warnings
import zlib

import numpy as np

# ----------------------------------------------------------------------------------------------
# Generic helpers (copied into every validator file so that each file is self-contained).
# ----------------------------------------------------------------------------------------------
_BAD_CONTAINER_TYPES = (str, bytes, bytearray, memoryview, dict, set, frozenset)


def _is_real_number(x):
    """True for int/float-like scalars (python or numpy), excluding bool and complex."""
    if isinstance(x, (bool, np.bool_)):
        return False
    if isinstance(x, (complex, np.complexfloating)):
        return False
    return isinstance(x, (numbers.Real, np.integer, np.floating))


def _as_real_array(x, shape=None, ndim=None, finite=True, allow_bool=False):
    """Convert x to a fresh float64 ndarray, or return None if x is not a purely real numeric array."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "b":
        if not allow_bool:
            return None
        a = np.array(a, dtype=np.float64, copy=True)
    elif kind == "O":
        flat = a.ravel().tolist()
        for e in flat:
            if not (_is_real_number(e) or (allow_bool and isinstance(e, (bool, np.bool_)))):
                return None
        a = np.array([float(e) for e in flat], dtype=np.float64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    if finite and a.size and not np.all(np.isfinite(a)):
        return None
    return a


def _as_int_array(x, shape=None, ndim=None):
    """Convert x to an int64 ndarray (ints, or floats with exactly integral values); None otherwise."""
    if x is None or isinstance(x, _BAD_CONTAINER_TYPES):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iu":
        if kind == "u" and a.size and int(a.max()) > 2 ** 62:
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "f":
        if a.size and (not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or np.max(np.abs(a)) > 2 ** 52):
            return None
        a = np.array(a, dtype=np.int64, copy=True)
    elif kind == "O":
        vals = []
        for e in a.ravel().tolist():
            if isinstance(e, (bool, np.bool_)):
                return None
            if isinstance(e, (numbers.Integral, np.integer)):
                v = int(e)
            elif isinstance(e, (float, np.floating)) and math.isfinite(float(e)) and float(e).is_integer():
                v = int(float(e))
            else:
                return None
            if abs(v) > 2 ** 62:
                return None
            vals.append(v)
        a = np.array(vals, dtype=np.int64).reshape(a.shape)
    else:
        return None
    if ndim is not None and a.ndim != ndim:
        return None
    if shape is not None and a.shape != tuple(shape):
        return None
    return a


def _as_real_scalar(x):
    """Return float(x) for a finite real scalar (python/numpy, or a 0-d / size-1 array); None otherwise."""
    if _is_real_number(x):
        v = float(x)
    else:
        a = _as_real_array(x, finite=False)
        if a is None or a.size != 1:
            return None
        v = float(a.reshape(-1)[0])
    return v if math.isfinite(v) else None


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                result = _check(problem, solution)
                return bool(result) if isinstance(result, (bool, np.bool_)) else False
    except KeyboardInterrupt:
        raise
    except BaseException:
        return False



def _gunzip_bounded(data, limit):
    """Decompress a (multi-member) gzip stream; None if invalid or if the output would exceed `limit` bytes."""
    parts = []
    total = 0
    rest = data
    members = 0
    while True:
        if members > 0:
            rest = rest.lstrip(b"\x00")
            if not rest:
                break
        if len(rest) < 18 or rest[:2] != b"\x1f\x8b":
            return None
        d = zlib.decompressobj(wbits=31)            # gzip container, CRC32/ISIZE checked by zlib
        buf = rest
        for _ in range(1 << 20):
            chunk = d.decompress(buf, limit - total + 1)
            total += len(chunk)
            if total > limit:
                return None
            parts.append(chunk)
            if d.eof:
                break
            buf = d.unconsumed_tail
            if not buf:
                return None                          # truncated stream
        else:
            return None
        members += 1
        rest = d.unused_data
    if members == 0:
        return None
    return b"".join(parts)


def _check(problem, solution):
    plaintext = problem["plaintext"]
    if not isinstance(plaintext, (bytes, bytearray)):
        return False
    plaintext = bytes(plaintext)
    if not isinstance(solution, dict) or "compressed_data" not in solution:
        return False
    cd = solution["compressed_data"]
    if not isinstance(cd, (bytes, bytearray, memoryview)):
        return False
    cd = bytes(cd)
    ref_len = len(gzip.compress(plaintext, compresslevel=9, mtime=0))
    if len(cd) > ref_len:
        return False
    out = _gunzip_bounded(cd, len(plaintext))
    return out is not None and out == plaintext
