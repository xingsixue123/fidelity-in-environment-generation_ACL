"""Validator for the kd_tree task.

Accepts {'indices', 'distances'}, both n_queries x k (k = min(problem k, n_points)).  Indices must be true integers
(no floats / bools) in range, without duplicates within a row.  Distances are SQUARED Euclidean distances: they must
be finite, >= 0, ascending per row (a decrease of more than 1e-5 rejects), and match both the squared distance to the
returned point and the exact brute-force top-k squared distances within rtol = atol = 1e-4.  Ties may be broken
arbitrarily.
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

_RTOL = 1e-4
_ATOL = 1e-4


def _close(a, ref):
    return bool(np.all(np.abs(a - ref) <= _ATOL + _RTOL * np.abs(ref)))


def _exact_topk(P, Q, k):
    """Exact k smallest squared distances per query (ascending), computed in float64 in chunks."""
    N = P.shape[0]
    out = np.empty((Q.shape[0], k))
    pn = np.einsum("ij,ij->i", P, P)
    m = min(N, k + 8)
    chunk = max(1, int(2_000_000 // max(1, N)))
    for s in range(0, Q.shape[0], chunk):
        q = Q[s:s + chunk]
        qn = np.einsum("ij,ij->i", q, q)
        D = qn[:, None] + pn[None, :] - 2.0 * (q @ P.T)
        if m < N:
            cand = np.argpartition(D, m - 1, axis=1)[:, :m]
        else:
            cand = np.broadcast_to(np.arange(N), (q.shape[0], N))
        diff = P[cand] - q[:, None, :]
        exact = np.einsum("ijk,ijk->ij", diff, diff)
        exact.sort(axis=1)
        out[s:s + chunk] = exact[:, :k]
    return out


def _check(problem, solution):
    P = np.array(problem["points"], dtype=np.float64)
    Q = np.array(problem["queries"], dtype=np.float64)
    if P.ndim != 2 or Q.ndim != 2 or (Q.shape[0] and P.shape[1] != Q.shape[1]):
        return False
    N = P.shape[0]
    nq = Q.shape[0]
    k = min(int(problem["k"]), N)
    if k < 0:
        return False

    sol = _clean(solution)
    idx = _int_array(_get(sol, "indices"), shape=(nq, k))
    dist = _real_array(_get(sol, "distances"), shape=(nq, k))
    if nq == 0 or k == 0:
        return True
    if np.any(idx < 0) or np.any(idx >= N):
        return False
    srt = np.sort(idx, axis=1)
    if np.any(srt[:, 1:] == srt[:, :-1]):
        return False
    if np.any(dist < 0):
        return False
    if k > 1 and np.any(np.diff(dist, axis=1) < -1e-5):
        return False

    # Returned distance must be the squared distance to the returned point.
    chunk = max(1, int(4_000_000 // max(1, k * P.shape[1])))
    for s in range(0, nq, chunk):
        diff = P[idx[s:s + chunk]] - Q[s:s + chunk, None, :]
        true_d = np.einsum("ijk,ijk->ij", diff, diff)
        if not _close(dist[s:s + chunk], true_d):
            return False
    # ... and the exact top-k squared distances (exact search).
    return _close(dist, _exact_topk(P, Q, k))


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with np.errstate(all="ignore"):
                return bool(_check(problem, solution))
    except Exception:
        return False
