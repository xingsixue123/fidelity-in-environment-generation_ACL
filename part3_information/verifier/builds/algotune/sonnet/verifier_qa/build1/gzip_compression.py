"""Solution validator for the `gzip_compression` task: is_solution(problem, solution) -> bool (never raises)."""
# ======================================================================================================
# Common helpers (identical in every validator file; each file is self-contained).
#
# Policy for untrusted solver output: only plain builtin containers (dict, list, tuple), builtin
# scalars (int, float, bool, complex, str, bytes) and *exact* numpy ndarrays / numpy scalars are
# accepted.  ndarray subclasses, dict subclasses, lazy wrappers, generators, objects with
# __array__/__float__/__getitem__ tricks ... are rejected, so that no work can be deferred into the
# (untimed) validator and nothing can lie about its own contents.  Output of every helper is a fresh
# private numpy array, so the validator never mutates `problem` or `solution`.
# ======================================================================================================
import math
import warnings

import numpy as np

_KIND_CACHE = {}
_DTYPE_KINDS = {'b': 'b', 'i': 'iu', 'f': 'f', 'c': 'c'}


def _scalar_kind(t):
    """Kind of an allowed plain scalar *type*: b(ool) i(nt) f(loat) c(omplex) s(tr) n(one), else None."""
    r = _KIND_CACHE.get(t, 0)
    if r != 0:
        return r
    if t is bool:
        r = 'b'
    elif t is int:
        r = 'i'
    elif t is float:
        r = 'f'
    elif t is complex:
        r = 'c'
    elif t is str:
        r = 's'
    elif t is type(None):
        r = 'n'
    else:
        r = None
        try:
            if issubclass(t, np.generic) and t.__module__ == 'numpy':
                r = {'b': 'b', 'i': 'i', 'u': 'i', 'f': 'f', 'c': 'c'}.get(np.dtype(t).kind)
        except Exception:
            r = None
    _KIND_CACHE[t] = r
    return r


def _check_nested(x, kinds):
    """Raise ValueError unless x is a (nested) plain list/tuple/ndarray whose leaves have allowed kinds."""
    t = type(x)
    if t is np.ndarray:
        ok = ''.join(_DTYPE_KINDS[k] for k in kinds if k in _DTYPE_KINDS)
        if x.dtype.kind not in ok:
            raise ValueError('bad dtype')
        return
    if t is list or t is tuple:
        if len(x) == 0:
            return
        if all(_scalar_kind(u) in kinds for u in set(map(type, x))):
            return
        for e in x:
            te = type(e)
            if te is list or te is tuple or te is np.ndarray:
                _check_nested(e, kinds)
            elif _scalar_kind(te) not in kinds:
                raise ValueError('bad leaf')
        return
    if _scalar_kind(t) in kinds:
        return
    raise ValueError('bad type')


def _arr(x, kinds, dtype, ndim=None, shape=None):
    kinds = frozenset(kinds)
    _check_nested(x, kinds)
    a = np.array(x, dtype=dtype)
    if ndim is not None and a.ndim != ndim:
        raise ValueError('bad ndim')
    if shape is not None and a.shape != tuple(shape):
        raise ValueError('bad shape')
    return a


def _farr(x, ndim=None, shape=None, finite=True, bools=False):
    """Float64 copy of a nested numeric structure (ints/floats, optionally bools)."""
    a = _arr(x, 'ifb' if bools else 'if', np.float64, ndim, shape)
    if finite and not np.isfinite(a).all():
        raise ValueError('non-finite')
    return a


def _carr(x, ndim=None, shape=None, finite=True, strings=False):
    """Complex128 copy (numpy's complex conversion; optionally also strings such as '1+2j')."""
    a = _arr(x, 'ifbc' + ('s' if strings else ''), np.complex128, ndim, shape)
    if finite and not np.isfinite(a).all():
        raise ValueError('non-finite')
    return a


def _iarr(x, ndim=None, shape=None, integral_floats=False):
    """int64 copy.  Exact integers only, unless integral_floats (then finite integral floats are cast)."""
    if integral_floats:
        a = _farr(x, ndim, shape)
        r = np.rint(a)
        if a.size and (not (r == a).all() or np.abs(r).max() > 2.0 ** 53):
            raise ValueError('not integral')
        return r.astype(np.int64)
    a = _arr(x, 'i', np.int64, ndim, shape)
    return a


def _dict(sol, *keys):
    """Return sol if it is an exact dict containing all keys, else raise."""
    if type(sol) is not dict:
        raise ValueError('not a dict')
    for k in keys:
        if k not in sol:
            raise ValueError('missing key ' + str(k))
    return sol


def _run(check, problem, solution):
    """Never raises; deterministic wrapper around check(problem, solution).  BLAS/OpenMP are limited to one thread
    (reproducible reductions, and no oversubscription slow-downs on busy machines) when threadpoolctl is present."""
    try:
        try:
            from threadpoolctl import threadpool_limits
            ctx = threadpool_limits(limits=1)
        except Exception:
            import contextlib
            ctx = contextlib.nullcontext()
        with ctx, warnings.catch_warnings(), np.errstate(all='ignore'):
            warnings.simplefilter('ignore')
            return bool(check(problem, solution))
    except Exception:
        return False


# ======================================================================================================
# Task specific validator
# ======================================================================================================
import gzip
import struct
import zlib


def _bounded_gunzip(data, limit):
    """Mirror of gzip.decompress (multi-member, any header fields, header CRC not verified, NUL padding between
    members) whose total output is bounded by `limit` bytes.  Returns (plaintext, n_members) or None."""
    out = []
    total = 0
    members = 0
    n = len(data)
    pos = 0
    while True:
        if pos >= n:
            return b''.join(out), members
        if data[pos:pos + 2] != b'\x1f\x8b':
            return None
        if n - pos < 10:
            return None
        method, flag = data[pos + 2], data[pos + 3]
        if method != 8:
            return None
        pos += 10
        if flag & 4:                                           # FEXTRA
            if n - pos < 2:
                return None
            (xlen,) = struct.unpack('<H', data[pos:pos + 2])
            pos += 2
            if n - pos < xlen:
                return None
            pos += xlen
        for bit in (8, 16):                                    # FNAME, FCOMMENT (zero terminated)
            if flag & bit:
                z = data.find(b'\x00', pos)
                pos = n if z < 0 else z + 1
        if flag & 2:                                           # FHCRC (read and discarded, like gzip.decompress)
            if n - pos < 2:
                return None
            pos += 2
        do = zlib.decompressobj(wbits=-zlib.MAX_WBITS)
        ml = limit - total + 1
        chunk = do.decompress(data[pos:], ml)
        if len(chunk) >= ml:                                   # more output than the plaintext allows
            return None
        if not do.eof or len(do.unused_data) < 8:
            return None
        crc, length = struct.unpack('<II', do.unused_data[:8])
        if crc != zlib.crc32(chunk) or length != (len(chunk) & 0xffffffff):
            return None
        out.append(chunk)
        total += len(chunk)
        members += 1
        rest = do.unused_data[8:].lstrip(b'\x00')
        data = rest
        n = len(data)
        pos = 0


def _check(problem, solution):
    pt = problem['plaintext']
    if not issubclass(type(pt), (bytes, bytearray)):
        return False
    pt = bytes(pt)
    cd = _dict(solution, 'compressed_data')['compressed_data']
    tc = type(cd)
    if tc is not bytes:
        if not (issubclass(tc, bytes) and not issubclass(tc, bytearray)):   # bytes subclass -> plain bytes
            return False                                                    # bytearray / memoryview / str ... rejected
        cd = memoryview(cd).tobytes()
    ref = gzip.compress(pt, compresslevel=9, mtime=0)
    cap = math.ceil(1.001 * len(ref))
    if len(cd) > cap:
        return False
    res = _bounded_gunzip(cd, len(pt))
    if res is None:
        return False
    plain, members = res
    if members < 1 or plain != pt:
        return False
    # final confirmation with the real thing (output size is already known to be len(pt))
    return gzip.decompress(cd) == pt


def is_solution(problem, solution) -> bool:
    return _run(_check, problem, solution)
