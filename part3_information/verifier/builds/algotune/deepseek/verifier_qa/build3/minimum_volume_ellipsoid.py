import cvxpy as cp
import numpy as np


def _reference_objective(points):
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    constraints = []
    for i in range(n):
        constraints += [cp.SOC(1, X @ points[i] + Y)]
    problem = cp.Problem(cp.Minimize(-cp.log_det(X)), constraints)
    try:
        problem.solve(solver=cp.CLARABEL, verbose=False)
    except Exception:
        return None
    if problem.status not in ('optimal', 'optimal_inaccurate'):
        return None
    try:
        value = float(problem.value)
    except Exception:
        return None
    if not np.isfinite(value):
        return None
    return value


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem['points'], dtype=float)
        if points.ndim != 2 or points.shape[0] == 0:
            return False
        n, d = points.shape
        if not np.all(np.isfinite(points)):
            return False

        if not isinstance(solution, dict):
            return False
        if 'objective_value' not in solution or 'ellipsoid' not in solution:
            return False
        ellipsoid = solution['ellipsoid']
        if not isinstance(ellipsoid, dict) or 'X' not in ellipsoid or 'Y' not in ellipsoid:
            return False

        X = np.asarray(ellipsoid['X'], dtype=float)
        Y = np.asarray(ellipsoid['Y'], dtype=float)
        if X.shape != (d, d) or Y.shape != (d,):
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y))):
            return False

        if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
            return False
        sym = 0.5 * (X + X.T)
        try:
            eigvals = np.linalg.eigvalsh(sym)
        except Exception:
            return False
        if np.min(eigvals) < -1e-8:
            return False

        sign, logdet = np.linalg.slogdet(sym)
        if sign <= 0 or not np.isfinite(logdet):
            return False

        # Cover all points.
        transformed = points @ X.T + Y.reshape(1, d)
        norms = np.sqrt(np.sum(transformed * transformed, axis=1))
        if np.any(norms > 1.0 + 1e-8):
            return False

        try:
            reported = float(solution['objective_value'])
        except Exception:
            return False
        if not np.isfinite(reported):
            return False

        computed = -float(logdet)
        if abs(reported - computed) > 1e-8 + 1e-5 * abs(computed):
            return False

        ref = _reference_objective(points)
        if ref is None:
            return False
        if abs(reported - ref) > 0.01 * abs(ref) + 1e-8:
            return False
        return True
    except Exception:
        return False
