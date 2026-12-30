"""Validator for the gzip_compression task.

Accepts {'compressed_data': bytes} (bytes subclasses are copied to plain bytes; bytearray / memoryview / str are
rejected) whose length is <= ceil(1.001 * len(gzip.compress(plaintext, compresslevel=9, mtime=0))) and which
gzip.decompress turns back into exactly the plaintext (multi-member streams and any optional header fields are fine;
zlib / raw deflate streams are rejected because gzip.decompress rejects them).  Decompression is first done with a
bounded output size so that a decompression bomb cannot exhaust memory.
"""

# ----------------------------------------------------------------------------------------------------------------
# Shared input-sanitising helpers (the same block is copied into every validator file so each file is standalone).
#
# Solutions are read only through C-level base-class methods (list.__iter__, dict.items, ndarray.view, ...) and
# turned into plain lists / dicts / numeric numpy arrays / Python scalars.  Generators, custom objects, lazy wrappers
# and anything else that could run solver-defined code inside the validator are rejected.
# ----------------------------------------------------------------------------------------------------------------
import math
import warnings

import numpy as np


class _Reject(Exception):
    """Internal: the solution is malformed or wrong; is_solution returns False."""


def _numpy_scalar_types():
    out = set()
    for t in set(np.sctypeDict.values()):
        try:
            if issubclass(t, (np.bool_, np.integer, np.floating, np.complexfloating)):
                out.add(t)
        except TypeError:
            pass
    return frozenset(out)


_NP_SCALARS = _numpy_scalar_types()
_PY_SCALARS = frozenset((bool, int, float, complex))
_NONE_T = type(None)
_MAX_DEPTH = 8


def _np_scalar(x):
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.floating):
        return float(x)
    return complex(x)


def _clean(x, allow_str=False, allow_none=False, depth=0):
    """Plain, fully materialised copy of x (see module comment); raises _Reject on anything unexpected."""
    if depth > _MAX_DEPTH:
        raise _Reject("nesting too deep")
    t = type(x)
    if t in _PY_SCALARS:
        return x
    if t in _NP_SCALARS:
        return _np_scalar(x)
    if t is _NONE_T:
        if allow_none:
            return None
        raise _Reject("None")
    if t is str:
        if allow_str:
            return x
        raise _Reject("str")
    if issubclass(t, np.ndarray):
        a = np.ndarray.view(x, np.ndarray)
        kind = a.dtype.kind
        if kind in "biufc":
            return np.array(a, copy=True)
        if kind == "O" or (kind == "U" and allow_str):
            return _clean(np.ndarray.tolist(a), allow_str, allow_none, depth + 1)
        raise _Reject("unsupported array dtype")
    if issubclass(t, list) or issubclass(t, tuple):
        items = list(list.__iter__(x)) if issubclass(t, list) else list(tuple.__iter__(x))
        ok = _PY_SCALARS
        if allow_none:
            ok = ok | {_NONE_T}
        if allow_str:
            ok = ok | {str}
        if set(map(type, items)) <= ok:
            return items
        return [_clean(v, allow_str, allow_none, depth + 1) for v in items]
    if issubclass(t, dict):
        out = {}
        for k, v in dict.items(x):
            if type(k) is not str:
                raise _Reject("non-str key")
            out[k] = _clean(v, allow_str, allow_none, depth + 1)
        return out
    raise _Reject("unsupported type %r" % (t,))


def _get(d, key):
    """d[key] for a cleaned dict; missing key / non-dict raises _Reject."""
    if type(d) is not dict or key not in d:
        raise _Reject("missing key %r" % (key,))
    return d[key]


def _has_bool(x):
    t = type(x)
    if t is bool:
        return True
    if t is list:
        types = set(map(type, x))
        if bool in types:
            return True
        return any(_has_bool(v) for v in x if type(v) is list or type(v) is np.ndarray)
    if t is np.ndarray:
        return x.dtype.kind == "b"
    return False


def _real_array(x, shape=None, finite=True, imag_tol=1e-9):
    """Cleaned structure -> float64 ndarray (bools allowed as 0/1, complex only with negligible imaginary part)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a = np.array(x)
    kind = a.dtype.kind
    if kind == "c":
        re, im = a.real, a.imag
        scale = max(1.0, float(np.max(np.abs(re)))) if re.size and np.all(np.isfinite(re)) else 1.0
        if im.size and not np.all(np.abs(im) <= imag_tol * scale):
            raise _Reject("complex values")
        a = re
        kind = a.dtype.kind
    if kind not in "biuf":
        raise _Reject("non-numeric values")
    a = a.astype(np.float64)
    if shape is not None and a.shape != tuple(shape):
        raise _Reject("shape %r != %r" % (a.shape, tuple(shape)))
    if finite and not np.all(np.isfinite(a)):
        raise _Reject("non-finite values")
    return a


def _int_array(x, shape=None, allow_float=False):
    """Cleaned structure -> int64 ndarray. Bools are rejected; integral floats only if allow_float."""
    if _has_bool(x):
        raise _Reject("bool used as integer")
    a = np.array(x)
    kind = a.dtype.kind
    if a.size == 0 and kind == "f":
        a = a.astype(np.int64)
        kind = "i"
    if kind == "f":
        if not allow_float:
            raise _Reject("float used as integer")
        if not np.all(np.isfinite(a)) or not np.all(a == np.round(a)) or (a.size and np.max(np.abs(a)) > 2.0 ** 62):
            raise _Reject("non-integral value")
        a = a.astype(np.int64)
    elif kind == "u":
        if a.size and np.max(a) > 2 ** 62:
            raise _Reject("integer too large")
        a = a.astype(np.int64)
    elif kind == "i":
        a = a.astype(np.int64)
    else:
        raise _Reject("non-integer values")
    if shape is not None and a.shape != tuple(shape):
        raise _Reject("shape %r != %r" % (a.shape, tuple(shape)))
    return a
# ---------------------------------------------- end of shared helpers ----------------------------------------------

import gzip as _gzip
import io as _io
import struct as _struct
import zlib as _zlib


def _plain_bytes(v):
    t = type(v)
    if t is bytes:
        return v
    if issubclass(t, bytes):
        out = bytes.__getitem__(v, slice(None))
        if type(out) is not bytes:
            out = b"".join([memoryview(out)])
        return out
    raise _Reject("compressed_data is not bytes")


def _bounded_gunzip(data, max_out):
    """Mirror of gzip.decompress that never produces more than max_out + 1 bytes (raises _Reject instead)."""
    read_header = getattr(_gzip, "_read_gzip_header", None)
    out = []
    total = 0
    while True:
        if read_header is not None:
            fp = _io.BytesIO(data)
            if read_header(fp) is None:
                break
            do = _zlib.decompressobj(wbits=-_zlib.MAX_WBITS)
            piece = do.decompress(data[fp.tell():], max_out - total + 1)
            if do.unconsumed_tail or len(piece) > max_out - total:
                raise _Reject("decompressed data too long")
            if not do.eof or len(do.unused_data) < 8:
                raise _Reject("truncated member")
            crc, length = _struct.unpack("<II", do.unused_data[:8])
            if crc != _zlib.crc32(piece) or length != (len(piece) & 0xFFFFFFFF):
                raise _Reject("bad trailer")
            data = do.unused_data[8:].lstrip(b"\x00")
        else:  # pragma: no cover - fallback for Python versions without the private helper
            if not data:
                break
            do = _zlib.decompressobj(wbits=16 + _zlib.MAX_WBITS)
            piece = do.decompress(data, max_out - total + 1)
            if do.unconsumed_tail or len(piece) > max_out - total:
                raise _Reject("decompressed data too long")
            if not do.eof:
                raise _Reject("truncated member")
            data = do.unused_data.lstrip(b"\x00")
        out.append(piece)
        total += len(piece)
    return b"".join(out)


def _check(problem, solution):
    plaintext = problem["plaintext"]
    if type(plaintext) is not bytes:
        plaintext = bytes(plaintext)
    if not issubclass(type(solution), dict):
        return False
    found = False
    value = None
    for k, v in dict.items(solution):
        if type(k) is str and k == "compressed_data":
            found = True
            value = v
    if not found:
        return False
    data = _plain_bytes(value)

    ref_len = len(_gzip.compress(plaintext, compresslevel=9, mtime=0))
    limit = (1001 * ref_len + 999) // 1000  # exact ceil(1.001 * ref_len)
    if len(data) > limit:
        return False
    if _bounded_gunzip(data, len(plaintext)) != plaintext:
        return False
    return _gzip.decompress(data) == plaintext


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return bool(_check(problem, solution))
    except Exception:
        return False
