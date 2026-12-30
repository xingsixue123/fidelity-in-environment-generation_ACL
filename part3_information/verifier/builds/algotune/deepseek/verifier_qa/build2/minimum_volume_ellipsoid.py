"""Validator for the minimum-volume covering ellipsoid task."""
import numpy as np
import cvxpy as cp


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def _reference(problem):
    points = np.asarray(problem['points'], dtype=float)
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    constraints = []
    for i in range(n):
        constraints.append(cp.SOC(1, X @ points[i] + Y))
    pb = cp.Problem(cp.Minimize(-cp.log_det(X)), constraints)
    try:
        pb.solve(solver=cp.CLARABEL, verbose=False)
    except Exception:
        return None
    if pb.status not in ('optimal', 'optimal_inaccurate'):
        return None
    try:
        value = float(pb.value)
    except Exception:
        return None
    if not np.isfinite(value):
        return None
    return value


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or 'points' not in problem:
            return False
        points = np.asarray(problem['points'], dtype=float)
        if points.ndim != 2 or points.shape[0] == 0:
            return False
        if not np.all(np.isfinite(points)):
            return False
        d = points.shape[1]
        if not isinstance(solution, dict):
            return False
        if 'objective_value' not in solution or 'ellipsoid' not in solution:
            return False
        ell = solution['ellipsoid']
        if not isinstance(ell, dict) or 'X' not in ell or 'Y' not in ell:
            return False
        try:
            X = _numeric_array(ell['X'])
            Y = _numeric_array(ell['Y'])
            obj_raw = solution['objective_value']
            if not isinstance(obj_raw, (int, float, np.integer, np.floating)) or isinstance(obj_raw, (bool, np.bool_)):
                return False
            obj = float(obj_raw)
        except Exception:
            return False
        if X is None or Y is None or X.ndim != 2 or X.shape != (d, d) or Y.ndim != 1 or Y.shape[0] != d:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y)) and np.isfinite(obj)):
            return False

        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
            return False
        Xs = 0.5 * (X + X.T)
        try:
            eig = np.linalg.eigvalsh(Xs)
            sign, logdet = np.linalg.slogdet(Xs)
        except Exception:
            return False
        if not np.all(np.isfinite(eig)) or np.min(eig) < -1e-8:
            return False
        if sign <= 0 or not np.isfinite(logdet):
            return False
        real_obj = float(-logdet)
        if not np.isfinite(real_obj):
            return False
        if not (abs(obj - real_obj) <= 1e-8 + 1e-5 * abs(real_obj)):
            return False

        # Containment: || X a_i + Y || <= 1 + 1e-8.
        vals = points @ Xs.T + Y[None, :]
        norms = np.linalg.norm(vals, axis=1)
        if not np.all(np.isfinite(norms)) or np.any(norms > 1.0 + 1e-8):
            return False

        ref = _reference(problem)
        if ref is None:
            return False
        if not (abs(obj - ref) <= 0.01 * abs(ref) + 1e-8):
            return False
        return True
    except Exception:
        return False
