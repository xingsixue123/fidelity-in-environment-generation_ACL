"""Validator for minimum_volume_ellipsoid.

A solution is accepted iff it is {"objective_value": float, "ellipsoid": {"X": d x d, "Y": d}} with
  * X symmetric (asymmetry <= 1e-6 * max|X|; the symmetric part is used) and positive definite,
  * all points covered: r = max_i ||X a_i + Y|| <= 1 + 1e-6,
  * objective_value = -log det X (abs/rel tolerance 1e-6),
  * optimality: -log det X + d * log(max(r, 1)) (the objective of the feasible rescaled ellipsoid
    (X/r, Y/r), so the 1e-6 feasibility slack cannot be exploited) <= f* + 1e-6 * max(1, |f*|, d), where f* is the
    optimum computed exactly like the reference (CVXPY + CLARABEL).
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


_FEAS_TOL = 1e-6
_TOL = 1e-6


def _reference_objective(points):
    import cvxpy as cp
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    cons = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    for solver in ("CLARABEL", "SCS"):
        try:
            prob.solve(solver=solver, verbose=False)
        except Exception:
            continue
        if prob.status in ("optimal", "optimal_inaccurate") and X.value is not None:
            Xv = 0.5 * (X.value + X.value.T)
            Yv = np.asarray(Y.value, dtype=np.float64)
            sign, logdet = np.linalg.slogdet(Xv)
            if sign <= 0:
                continue
            r = float(np.max(np.linalg.norm(points @ Xv.T + Yv, axis=1)))
            return -logdet + d * math.log(max(r, 1.0))
    return None


def _check(problem, solution):
    pts = np.asarray(problem["points"], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[0] == 0:
        return False
    n, d = pts.shape
    if d == 0:
        return False
    if not isinstance(solution, dict) or not isinstance(solution.get("ellipsoid"), dict):
        return False
    if "objective_value" not in solution or "X" not in solution["ellipsoid"] or "Y" not in solution["ellipsoid"]:
        return False
    reported = _as_real_scalar(solution["objective_value"])
    X = _as_real_array(solution["ellipsoid"]["X"])
    Y = _as_real_array(solution["ellipsoid"]["Y"])
    if reported is None or X is None or Y is None:
        return False
    if X.shape != (d, d):
        if d == 1 and X.size == 1:
            X = X.reshape(1, 1)
        else:
            return False
    if Y.size != d or Y.ndim > 2:
        return False
    Y = Y.reshape(d)

    xscale = float(np.max(np.abs(X)))
    if np.max(np.abs(X - X.T)) > _TOL * max(xscale, 1e-300):
        return False
    Xs = 0.5 * (X + X.T)
    if float(np.linalg.eigvalsh(Xs).min()) <= 0.0:
        return False
    sign, logdet = np.linalg.slogdet(Xs)
    if sign <= 0 or not math.isfinite(logdet):
        return False
    r = float(np.max(np.linalg.norm(pts @ Xs.T + Y, axis=1)))
    if r > 1.0 + _FEAS_TOL:
        return False
    obj = -logdet
    if abs(reported - obj) > _TOL * max(1.0, abs(obj)):
        return False

    fstar = _reference_objective(pts)
    if fstar is None:
        return False
    repaired = obj + d * math.log(max(r, 1.0))
    return repaired <= fstar + _TOL * max(1.0, abs(fstar), float(d))
