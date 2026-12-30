"""Validator for kd_tree (exact k-nearest-neighbour search).

A solution is accepted iff
  * it is a dict with "indices" (n_queries x k ints) and "distances" (n_queries x k reals), k = min(k, n_points),
  * every row holds k distinct valid point indices, ordered by non-decreasing distance to the query,
  * the returned neighbours are the true k nearest neighbours: after sorting, the j-th returned squared distance
    exceeds the true j-th smallest squared distance by at most tol (ties may be broken arbitrarily),
  * the reported distances match the true distances of the returned indices, either all as Euclidean distances
    (description) or all as squared Euclidean distances (what the faiss reference returns).
tol = 5e-6 * (max ||p||^2 + max ||q||^2) in squared-distance units: the faiss reference computes in float32 and its
errors are ~3e-7 of this scale; approximate (non-exact) neighbour search is rejected. Distances of the returned
neighbours are recomputed exactly in float64; the true k smallest distances are screened in float32 (error ~1e-7 of
the scale, far below tol) to keep the check about as fast as the reference.
Extra keys (e.g. boundary_* of the reference) are ignored.
"""
import math
import numbers
import warnings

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


_TOL_REL = 5e-6


def _distances(P, Q, I, k, p2, q2):
    """(exact squared distances of the returned neighbours, sorted k smallest squared distances), chunked."""
    nq, npnt, dim = Q.shape[0], P.shape[0], P.shape[1]
    dret = np.empty((nq, k))
    best = np.empty((nq, k))
    Pf, Qf = P.astype(np.float32), Q.astype(np.float32)
    p2f = p2.astype(np.float32)
    step = max(1, int(4_000_000 // max(1, npnt, k * dim)))
    for a in range(0, nq, step):
        b = min(nq, a + step)
        diff = Q[a:b, None, :] - P[I[a:b]]
        dret[a:b] = np.einsum("ijk,ijk->ij", diff, diff)
        D = Qf[a:b] @ Pf.T                       # float32 screening (error ~1e-7 of the scale, << tol)
        D *= -2.0
        D += p2f[None, :]                        # ||p||^2 - 2 q.p ; ||q||^2 is added after selection
        if k < npnt:
            D = np.partition(D, k - 1, axis=1)[:, :k]
        best[a:b] = np.sort(D, axis=1).astype(np.float64) + q2[a:b, None]
    return dret, best


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    Q = np.asarray(problem["queries"], dtype=np.float64)
    if P.ndim != 2 or Q.ndim != 2 or (P.shape[0] and Q.shape[0] and P.shape[1] != Q.shape[1]):
        return False
    npnt, nq = P.shape[0], Q.shape[0]
    k = min(int(problem["k"]), npnt)
    if k < 0:
        return False
    if not isinstance(solution, dict) or "indices" not in solution or "distances" not in solution:
        return False

    if nq == 0 or k == 0:
        I = _as_int_array(solution["indices"])
        D = _as_real_array(solution["distances"])
        if I is None or D is None or I.size != 0 or D.size != 0:
            return False
        try:
            return len(solution["indices"]) == nq and len(solution["distances"]) == nq
        except Exception:
            return False

    I = _as_int_array(solution["indices"], shape=(nq, k))
    D = _as_real_array(solution["distances"], shape=(nq, k))
    if I is None or D is None:
        return False
    if np.any(I < 0) or np.any(I >= npnt):
        return False
    Is = np.sort(I, axis=1)
    if k > 1 and np.any(Is[:, 1:] == Is[:, :-1]):
        return False                                  # duplicate neighbour in a row

    p2 = np.einsum("ij,ij->i", P, P)
    q2 = np.einsum("ij,ij->i", Q, Q)
    tol = _TOL_REL * (float(p2.max()) + float(q2.max())) + 1e-12

    dret, best = _distances(P, Q, I, k, p2, q2)
    if k > 1 and np.any(dret[:, 1:] < dret[:, :-1] - tol):
        return False                                  # not ordered by distance

    if np.any(np.sort(dret, axis=1) > best + tol):
        return False                                  # a closer point was missed

    if np.any(D < -tol):
        return False
    squared_ok = bool(np.all(np.abs(D - dret) <= tol))
    euclid_ok = bool(np.all(D >= 0) and np.all(np.abs(D * D - dret) <= tol))
    return squared_ok or euclid_ok
