"""Validator for kmeans.

The answer is a labelling (list of n ints in [0, k)). Its cost is the within-cluster sum of squares with every
cluster represented by the mean of its points. Deterministic anchor costs are computed with sklearn
KMeans(n_clusters=k, random_state=0): C1 with n_init=1 (the reference's own algorithm) and, only when needed,
C* = min(C1, best of n_init=3).
A labelling is accepted iff it is well-formed (n ints in [0, k)) and
  (a) cost <= 1.02 * C*  (as good as a near-best k-means solution), or
  (b) it is a converged k-means (Lloyd) solution: exactly k non-empty clusters, re-assigning every point to its
      nearest cluster mean would lower the cost by at most 1e-6 relative, and cost <= 3 * C1.
(b) accepts the poor local optima the reference itself (a single k-means++ run) sometimes returns (observed up to
2.2 x C*), while unconverged / random / degenerate labellings are rejected.
"""
import math
import numbers
import warnings

import numpy as np
from sklearn.cluster import KMeans as _SkKMeans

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


_NEAR_BEST = 1.02
_LOCAL_OPT_CAP = 3.0
_LLOYD_RTOL = 1e-6
_ANCHOR_INITS = 3


def _centers(X, labels, k):
    counts = np.bincount(labels, minlength=k).astype(np.float64)
    sums = np.zeros((k, X.shape[1]))
    np.add.at(sums, labels, X)
    used = counts > 0
    C = np.zeros_like(sums)
    C[used] = sums[used] / counts[used, None]
    return C, used


def _sqdist(X, C):
    return np.maximum((X * X).sum(1)[:, None] + (C * C).sum(1)[None, :] - 2.0 * X @ C.T, 0.0)


def _cost(X, labels, k):
    C, _ = _centers(X, labels, k)
    diff = X - C[labels]
    return float(np.einsum("ij,ij->", diff, diff))


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    k = int(problem["k"])
    if X.ndim != 2 or k < 1:
        return False
    n = X.shape[0]
    labels = _as_int_array(solution, shape=(n,))
    if labels is None or isinstance(solution, (dict,)):
        return False
    if n == 0:
        return True
    if np.any(labels < 0) or np.any(labels >= k):
        return False

    cost = _cost(X, labels, k)
    eps = 1e-12 * max(1.0, float(np.sum((X - X.mean(0)) ** 2)))

    def anchor_cost(n_init):
        km = _SkKMeans(n_clusters=min(k, n), n_init=n_init, random_state=0).fit(X)
        return _cost(X, np.asarray(km.labels_, dtype=np.int64), k)

    anchor1 = anchor_cost(1)

    # (b) converged local optimum of Lloyd's algorithm with exactly k clusters
    C, used = _centers(X, labels, k)
    if int(used.sum()) == min(k, n) and cost <= _LOCAL_OPT_CAP * anchor1 + eps:
        D = _sqdist(X, C[used])
        remap = np.cumsum(used) - 1
        own = D[np.arange(n), remap[labels]]
        gain = float(np.sum(own - D.min(axis=1)))
        if gain <= _LLOYD_RTOL * max(cost, eps):
            return True

    # (a) near-best clustering (need not be a Lloyd fixed point)
    anchor = min(anchor1, anchor_cost(_ANCHOR_INITS))
    return cost <= _NEAR_BEST * anchor + eps
