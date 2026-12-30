"""Validator for task `gzip_compression`: is_solution(problem, solution) -> bool (see DECISIONS.md)."""
# ----------------------------------------------------------------------------------------------
# Shared hardening helpers (duplicated in every validator file so each file is self-contained).
#   * the solution is first converted to plain python / numpy data by reading the *raw storage* of
#     list / tuple / dict / ndarray objects (subclasses with overridden __getitem__/__iter__/__array__
#     cannot defer work into the validator); any other exotic object is rejected;
#   * validators never mutate `problem` or `solution`, never raise (any exception -> False).
# ----------------------------------------------------------------------------------------------
import math
import types as _types
import warnings

import numpy as _np_real


def _snapshot(mod):
    """Copy of a module namespace taken at import time: later monkeypatching of numpy functions
    (np.allclose = ..., np.linalg.norm = ...) cannot influence the checks below."""
    ns = _types.SimpleNamespace()
    for _k, _v in list(vars(mod).items()):
        if not _k.startswith('__'):
            setattr(ns, _k, _v)
    return ns


np = _snapshot(_np_real)
np.linalg = _snapshot(_np_real.linalg)


class _Bad(Exception):
    pass


_MISSING = object()
_FASTTYPES = {float, int, np.float64, np.float32, np.int64, np.int32, np.int16, np.int8,
              np.uint64, np.uint32, np.uint16, np.uint8}


def _exact_int(x):
    return int.__add__(x, 0)


def _exact_float(x):
    return float.__add__(x, 0.0)


def _clean(x, allow_complex=False, allow_str=False, allow_none=False, _d=0, _budget=None):
    """Return a plain structure (lists / dicts / ndarrays / python scalars) or raise _Bad."""
    if _d > 6:
        raise _Bad("too deep")
    t = type(x)
    if t is float or t is int or t is bool:
        return x
    if isinstance(x, np.ndarray):
        a = np.asarray(x)                       # strips subclasses, reads the raw buffer
        k = a.dtype.kind
        if k in 'biuf' or (k == 'c' and allow_complex) or (k in 'SU' and allow_str):
            return a
        raise _Bad("bad dtype")
    if isinstance(x, np.generic):
        k = x.dtype.kind
        if k in 'biuf' or (k == 'c' and allow_complex):
            return x
        raise _Bad("bad numpy scalar")
    if isinstance(x, int):
        return _exact_int(x)
    if isinstance(x, float):
        return _exact_float(x)
    if isinstance(x, (list, tuple)):
        items = list(list.__iter__(x)) if isinstance(x, list) else list(tuple.__iter__(x))
        ts = set(map(type, items))
        if ts <= _FASTTYPES:
            return items
        return [_clean(e, allow_complex, allow_str, allow_none, _d + 1) for e in items]
    if allow_complex and isinstance(x, complex):
        return complex.__add__(x, 0j)
    if allow_str and isinstance(x, str):
        return str.__str__(x)
    if allow_none and x is None:
        return None
    raise _Bad("unsupported type %s" % t)


def _dget(d, key):
    """Raw dict access (bypasses overridden __getitem__ of dict subclasses)."""
    if not isinstance(d, dict):
        raise _Bad("not a dict")
    v = dict.get(d, key, _MISSING)
    if v is _MISSING:
        raise _Bad("missing key %r" % (key,))
    return v


def _has(d, key):
    return isinstance(d, dict) and dict.get(d, key, _MISSING) is not _MISSING


def _arr(x, kinds='biuf', shape=None, ndim=None, allow_complex=False):
    """Convert to ndarray with a checked dtype kind (strings / None / objects rejected)."""
    a = np.asarray(_clean(x, allow_complex=allow_complex))
    if a.dtype.kind not in kinds:
        raise _Bad("dtype kind %s" % a.dtype.kind)
    if ndim is not None and a.ndim != ndim:
        raise _Bad("ndim")
    if shape is not None and tuple(a.shape) != tuple(shape):
        raise _Bad("shape")
    return a


def _farr(x, shape=None, ndim=None, finite=True):
    a = _arr(x, 'biuf', shape=shape, ndim=ndim).astype(np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise _Bad("non finite")
    return a


def _parr(x, shape=None, ndim=None):
    """float64 array built from the (trusted) problem data."""
    a = np.array(x, dtype=np.float64)
    if shape is not None and tuple(a.shape) != tuple(shape):
        raise _Bad("problem shape")
    if ndim is not None and a.ndim != ndim:
        raise _Bad("problem ndim")
    return a


def _int_index_array(x, integral_floats=False):
    """1-d int64 array from list/ndarray of ints (optionally integral floats); bools rejected."""
    a = np.asarray(_clean(x))
    if a.ndim != 1:
        raise _Bad("ndim")
    k = a.dtype.kind
    if k in 'iu':
        return a.astype(np.int64)
    if k == 'f' and integral_floats:
        if not np.all(np.isfinite(a)) or np.any(a != np.floor(a)) or np.any(np.abs(a) > 2 ** 52):
            raise _Bad("non integral")
        return a.astype(np.int64)
    if a.size == 0:
        return np.zeros(0, dtype=np.int64)
    raise _Bad("not ints")


def _run(check, problem, solution):
    """Run `check` and map every failure to False."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(check(problem, solution))
    except Exception:                    # never raise
        return False
# ----------------------------------------------------------------------------------------------

# gzip_compression: bytes that gzip.decompress turns back into exactly the plaintext (multi-member and any header
# fields allowed), at most ceil(1.001 * len(gzip level 9, mtime 0)) bytes long.
import gzip
import io


def _bounded_ok(data, n):
    """Bomb-safe pre-pass: stream-decompress with GzipFile and stop as soon as more than n bytes appear."""
    f = gzip.GzipFile(fileobj=io.BytesIO(data), mode='rb')
    total = 0
    while True:
        chunk = f.read(1 << 20)
        if not chunk:
            break
        total += len(chunk)
        if total > n:
            return False
    return total == n


def _check(problem, solution):
    plain = _dget(problem, 'plaintext')
    if not isinstance(plain, (bytes, bytearray)):
        return False
    plain = bytes(plain)
    data = _dget(solution, 'compressed_data')
    if not isinstance(data, bytes):                      # bytearray / memoryview / str / ... rejected
        return False
    data = bytes.__getitem__(data, slice(None))          # plain bytes (raw content of any subclass)
    ref = gzip.compress(plain, compresslevel=9, mtime=0)
    limit = math.ceil(1.001 * len(ref))
    if len(data) > limit:
        return False
    if not _bounded_ok(data, len(plain)):
        return False
    return gzip.decompress(data) == plain


def is_solution(problem, solution):
    return _run(_check, problem, solution)
