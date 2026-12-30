"""Solution validator for the `kd_tree` task: is_solution(problem, solution) -> bool (never raises)."""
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
def _check(problem, solution):
    P = np.array(problem['points'], dtype=np.float64)
    Q = np.array(problem['queries'], dtype=np.float64)
    k = int(problem['k'])
    if P.ndim != 2 or Q.ndim != 2 or P.shape[1] != Q.shape[1] or P.shape[0] == 0 or Q.shape[0] == 0:
        return False
    if not (np.isfinite(P).all() and np.isfinite(Q).all()):
        return False
    npts, dim = P.shape
    nq = Q.shape[0]
    k = min(k, npts)
    if k < 1:
        return False
    sol = _dict(solution, 'indices', 'distances')
    idx = _iarr(sol['indices'], ndim=2, shape=(nq, k))        # exact integers, no floats
    dist = _farr(sol['distances'], ndim=2, shape=(nq, k))
    if idx.min() < 0 or idx.max() >= npts:
        return False
    if dist.min() < 0:
        return False
    # sorted ascending per query (a decrease of more than 1e-5 is rejected)
    if k > 1 and (dist[:, 1:] - dist[:, :-1] < -1e-5).any():
        return False
    # no duplicate neighbours inside a row
    srt = np.sort(idx, axis=1)
    if k > 1 and (srt[:, 1:] == srt[:, :-1]).any():
        return False
    # squared Euclidean distance from the query to the returned point
    CH = max(1, int(2_000_000 // max(1, dim * k)))
    p2 = np.einsum('ij,ij->i', P, P)
    for a in range(0, nq, CH):
        b = min(nq, a + CH)
        diff = P[idx[a:b]] - Q[a:b, None, :]
        true_sq = np.einsum('qkd,qkd->qk', diff, diff)
        if not np.allclose(dist[a:b], true_sq, rtol=1e-4, atol=1e-4):
            return False
    # exact brute-force top-k squared distances (any index among ties is fine)
    CQ = max(1, int(4_000_000 // max(1, npts)))
    for a in range(0, nq, CQ):
        b = min(nq, a + CQ)
        q = Q[a:b]
        d2 = np.einsum('ij,ij->i', q, q)[:, None] + p2[None, :] - 2.0 * (q @ P.T)
        np.maximum(d2, 0.0, out=d2)
        if k < npts:
            part = np.partition(d2, k - 1, axis=1)[:, :k]
        else:
            part = d2
        exact = np.sort(part, axis=1)
        if not np.allclose(dist[a:b], exact, rtol=1e-4, atol=1e-4):
            return False
    return True


def is_solution(problem, solution) -> bool:
    return _run(_check, problem, solution)
