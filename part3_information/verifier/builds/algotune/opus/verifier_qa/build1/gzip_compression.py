"""Validator for the gzip_compression task.

Accept iff `solution` is a dict with key 'compressed_data' holding bytes (bytes subclasses are copied to plain
bytes through the buffer protocol; bytearray / memoryview / str are rejected) that
  * is no longer than ceil(1.001 * len(gzip.compress(plaintext, compresslevel=9, mtime=0))), and
  * decompresses with Python's gzip format (multi-member streams and optional header fields allowed, exactly as
    gzip.decompress accepts them) to exactly the plaintext.
Decompression is first done with an output cap (len(plaintext) + 1 bytes) so a decompression bomb cannot
exhaust memory; the final equality is then confirmed with gzip.decompress itself.
"""
import gzip as _gzip
import io as _io
import struct as _struct
import zlib as _zlib

# ----------------------------------------------------------------------------------------------
# Shared input helpers (copied into every validator so each file is self-contained).
# Solutions are only accepted as builtin containers / scalars or plain numpy arrays: no ndarray
# subclasses, generators, lazy wrappers or custom objects, so no work can be deferred into the
# validator and no user code runs while the answer is inspected.
# ----------------------------------------------------------------------------------------------
import collections as _collections
import contextlib as _contextlib
import math as _math
import warnings as _warnings

import numpy as np

_INT_TYPES = frozenset([int, np.int8, np.int16, np.int32, np.int64, np.uint8, np.uint16, np.uint32,
                        np.uint64, np.longlong, np.ulonglong, np.intc, np.uintc])
_FLOAT_TYPES = frozenset([float, np.float16, np.float32, np.float64, np.longdouble])
_BOOL_TYPES = frozenset([bool, np.bool_])
_COMPLEX_TYPES = frozenset([complex, np.complex64, np.complex128, np.clongdouble])
_REAL_TYPES = _INT_TYPES | _FLOAT_TYPES
_DICT_TYPES = (dict, _collections.OrderedDict, _collections.defaultdict)
_SEQ_TYPES = (list, tuple)


def _is_dict(x):
    return type(x) in _DICT_TYPES


def _is_seq(x):
    """Builtin list/tuple or a plain (non-subclass) numpy array."""
    return type(x) in _SEQ_TYPES or type(x) is np.ndarray


def _kinds_for(allowed):
    kinds = set()
    if allowed & _INT_TYPES:
        kinds.update('iu')
    if allowed & _FLOAT_TYPES:
        kinds.add('f')
    if allowed & _BOOL_TYPES:
        kinds.add('b')
    if allowed & _COMPLEX_TYPES:
        kinds.add('c')
    if str in allowed:
        kinds.add('U')
    return kinds


def _walk_ok(x, depth, allowed, kinds):
    """True iff x is a depth-`depth` nest of list/tuple/plain ndarray whose leaves have allowed types."""
    t = type(x)
    if t is np.ndarray:
        if x.ndim != depth:
            return False
        k = x.dtype.kind
        if k == 'O':
            return set(map(type, x.ravel().tolist())) <= allowed
        return k in kinds
    if t is not list and t is not tuple:
        return False
    if depth == 1:
        return set(map(type, x)) <= allowed
    for e in x:
        if not _walk_ok(e, depth - 1, allowed, kinds):
            return False
    return True


def _as_array(x, ndim, allowed, dtype=np.float64, shape=None):
    """Convert x to a fresh ndarray of `dtype` with `ndim` dims (and `shape` if given); None if invalid."""
    try:
        if ndim == 0:
            if type(x) not in allowed:
                return None
            arr = np.array(x, dtype=dtype)
        else:
            if not _walk_ok(x, ndim, allowed, _kinds_for(allowed)):
                return None
            if type(x) is np.ndarray and x.dtype.kind == 'O':
                arr = np.array(x.tolist(), dtype=dtype)
            elif type(x) is np.ndarray and x.dtype.kind == 'c' and np.dtype(dtype).kind != 'c':
                return None
            else:
                arr = np.array(x, dtype=dtype)
        if arr.ndim != ndim:
            return None
        if shape is not None and tuple(arr.shape) != tuple(shape):
            return None
        return arr
    except Exception:
        return None


def _as_real(x, ndim, shape=None, allow_bool=False, finite=True):
    allowed = _REAL_TYPES | _BOOL_TYPES if allow_bool else _REAL_TYPES
    arr = _as_array(x, ndim, allowed, np.float64, shape)
    if arr is None:
        return None
    if finite and not np.all(np.isfinite(arr)):
        return None
    return arr


def _as_int(x, ndim, shape=None, allow_integral_float=False):
    """Integer array; with allow_integral_float, finite integral floats are accepted (cast to int)."""
    if not allow_integral_float:
        arr = _as_array(x, ndim, _INT_TYPES, np.int64, shape)
        return arr
    arr = _as_array(x, ndim, _REAL_TYPES, np.float64, shape)
    if arr is None or not np.all(np.isfinite(arr)) or np.any(arr != np.round(arr)):
        return None
    if arr.size and np.max(np.abs(arr)) > 2.0 ** 62:
        return None
    return arr.astype(np.int64)


def _as_scalar(x, allow_bool=False):
    """A finite real number as a Python float, or None."""
    allowed = _REAL_TYPES | _BOOL_TYPES if allow_bool else _REAL_TYPES
    if type(x) is np.ndarray and x.ndim == 0 and x.dtype.kind in _kinds_for(allowed):
        x = x[()]
    if type(x) not in allowed:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return v if _math.isfinite(v) else None


_MISSING = object()


def _get(d, key):
    """dict lookup that never triggers __missing__ / default factories; _MISSING if absent."""
    return dict.get(d, key, _MISSING)


try:  # threadpoolctl ships with scikit-learn; used only to cap BLAS threads (see _blas_limits)
    from threadpoolctl import threadpool_limits as _tp_limits
except Exception:  # pragma: no cover
    _tp_limits = None

_BLAS_THREADS = 4


def _blas_limits():
    """Cap BLAS/OpenMP threads: two OpenBLAS copies (numpy's and scipy's) with many spinning threads can slow
    LAPACK calls down by orders of magnitude; results do not depend on this."""
    if _tp_limits is None:
        return _contextlib.nullcontext()
    try:
        return _tp_limits(limits=_BLAS_THREADS)
    except Exception:
        return _contextlib.nullcontext()


def _run_guarded(check, problem, solution):
    """Run check(problem, solution) with warnings silenced; never raise, always return a bool."""
    try:
        with _warnings.catch_warnings():
            _warnings.simplefilter('ignore')
            with np.errstate(all='ignore'), _blas_limits():
                r = check(problem, solution)
        return bool(r) if type(r) in (bool, np.bool_) else False
    except Exception:
        return False
# ----------------------------------------------------------------------------------------------

_FTEXT, _FHCRC, _FEXTRA, _FNAME, _FCOMMENT = 1, 2, 4, 8, 16


class _Bad(Exception):
    pass


def _read_exact(fp, n):
    data = fp.read(n)
    if len(data) < n:
        raise _Bad('truncated header')
    return data


def _read_gzip_header(fp):
    """Mirror of gzip._read_gzip_header (CPython 3.11): None at end of data, raise on a bad header."""
    magic = fp.read(2)
    if magic == b'':
        return None
    if magic != b'\037\213':
        raise _Bad('not gzip')
    method, flag, _mtime = _struct.unpack('<BBIxx', _read_exact(fp, 8))
    if method != 8:
        raise _Bad('unknown method')
    if flag & _FEXTRA:
        extra_len, = _struct.unpack('<H', _read_exact(fp, 2))
        _read_exact(fp, extra_len)
    if flag & _FNAME:
        while True:
            s = fp.read(1)
            if not s or s == b'\000':
                break
    if flag & _FCOMMENT:
        while True:
            s = fp.read(1)
            if not s or s == b'\000':
                break
    if flag & _FHCRC:
        _read_exact(fp, 2)
    return True


def _capped_gunzip(data, cap):
    """Same acceptance rules as gzip.decompress, but give up (None) once more than `cap` bytes would be produced."""
    out = []
    total = 0
    while True:
        fp = _io.BytesIO(data)
        if _read_gzip_header(fp) is None:
            return b''.join(out)
        do = _zlib.decompressobj(wbits=-_zlib.MAX_WBITS)
        chunk = do.decompress(data[fp.tell():], cap - total + 1)
        total += len(chunk)
        if total > cap or do.unconsumed_tail:
            return None
        if not do.eof or len(do.unused_data) < 8:
            raise _Bad('truncated stream')
        crc, length = _struct.unpack('<II', do.unused_data[:8])
        if crc != _zlib.crc32(chunk):
            raise _Bad('crc')
        if length != (len(chunk) & 0xffffffff):
            raise _Bad('length')
        out.append(chunk)
        data = do.unused_data[8:].lstrip(b'\x00')


def _check(problem, solution):
    plaintext = problem['plaintext']
    if type(plaintext) is not bytes:
        plaintext = bytes(memoryview(plaintext))
    if not _is_dict(solution):
        return False
    data = _get(solution, 'compressed_data')
    if not isinstance(data, bytes):            # bytes or a bytes subclass; bytearray/memoryview/str rejected
        return False
    data = bytes(memoryview(data))             # plain copy through the buffer protocol (no user __bytes__)
    ref_len = len(_gzip.compress(plaintext, compresslevel=9, mtime=0))
    limit = (1001 * ref_len + 999) // 1000     # ceil(1.001 * ref_len) in exact integer arithmetic
    if len(data) > limit:
        return False
    try:
        out = _capped_gunzip(data, len(plaintext))
    except Exception:
        return False
    if out is None or out != plaintext:
        return False
    return _gzip.decompress(data) == plaintext


def is_solution(problem, solution) -> bool:
    """True iff solution['compressed_data'] is gzip data of the plaintext, at most 0.1% above gzip -9 size."""
    return _run_guarded(_check, problem, solution)
