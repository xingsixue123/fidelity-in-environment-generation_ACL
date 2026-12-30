import cvxpy as cp
import numpy as np


def _reference_objective(points):
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable(d)
    constraints = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
    model = cp.Problem(cp.Minimize(-cp.log_det(X)), constraints)
    model.solve(solver=cp.CLARABEL, verbose=False)
    if model.status not in ('optimal', 'optimal_inaccurate') or model.value is None or not np.isfinite(model.value):
        raise RuntimeError('MVEE reference failed')
    return float(model.value)


def _check(problem, solution):
    if not isinstance(solution, dict) or 'objective_value' not in solution or not isinstance(solution.get('ellipsoid'), dict):
        return False
    ellipsoid = solution['ellipsoid']
    if 'X' not in ellipsoid or 'Y' not in ellipsoid:
        return False
    points = np.asarray(problem['points'], dtype=float)
    X = np.asarray(ellipsoid['X'], dtype=float)
    Y = np.asarray(ellipsoid['Y'], dtype=float)
    objective = float(solution['objective_value'])
    if points.ndim != 2 or X.shape != (points.shape[1], points.shape[1]) or Y.shape != (points.shape[1],):
        return False
    if not all(np.all(np.isfinite(x)) for x in (points, X, Y)) or not np.isfinite(objective):
        return False
    if not np.allclose(X, X.T, rtol=1e-5, atol=1e-8):
        return False
    symmetric_X = (X + X.T) / 2
    if np.min(np.linalg.eigvalsh(symmetric_X), initial=0) < -1e-8:
        return False
    transformed = points @ X.T + Y
    if np.any(np.linalg.norm(transformed, axis=1) > 1 + 1e-8):
        return False
    sign, log_determinant = np.linalg.slogdet(symmetric_X)
    if sign <= 0 or not np.isfinite(log_determinant):
        return False
    calculated_objective = float(-log_determinant)
    if not np.isclose(objective, calculated_objective, rtol=1e-5, atol=1e-8):
        return False
    reference = _reference_objective(points)
    return bool(abs(objective - reference) <= 0.01 * abs(reference) + 1e-8)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
