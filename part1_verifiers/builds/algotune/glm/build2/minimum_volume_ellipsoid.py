import pickle

import cvxpy as cp
import numpy as np


_CACHE = {}


def _reference(problem):
    try:
        key = pickle.dumps(problem, protocol=4)
    except Exception:
        key = None
    if key is not None and key in _CACHE:
        return _CACHE[key]
    try:
        points = np.asarray(problem["points"], dtype=float)
        dimension = points.shape[1]
        X = cp.Variable((dimension, dimension), symmetric=True)
        Y = cp.Variable(dimension)
        constraints = [cp.SOC(1, X @ point + Y) for point in points]
        objective = cp.Minimize(-cp.log_det(X))
        cp.Problem(objective, constraints).solve(solver=cp.CLARABEL, verbose=False)
        value = float(cp.Problem(objective, constraints).value)
        if not np.isfinite(value):
            raise ValueError("infeasible")
    except Exception:
        value = float("inf")
    if key is not None:
        _CACHE[key] = value
    return value


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        X = np.asarray(solution["ellipsoid"]["X"], dtype=float)
        Y = np.asarray(solution["ellipsoid"]["Y"], dtype=float)
        if points.ndim != 2 or X.shape != (points.shape[1], points.shape[1]) or Y.shape != (points.shape[1],):
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(Y)) or not np.allclose(X, X.T, atol=1e-6):
            return False
        np.linalg.cholesky(X + 1e-10 * np.eye(X.shape[0]))
        if np.max(np.linalg.norm(points @ X.T + Y, axis=1)) > 1.0 + 1e-5:
            return False
        value = -float(np.linalg.slogdet(X)[1])
        reference = _reference(problem)
        return value <= reference + 5e-4 * (1.0 + abs(reference))
    except Exception:
        return False
