import cvxpy as cp
import numpy as np


def _as_real(value):
    array = np.asarray(value)
    if array.dtype.kind == "c":
        if np.any(array.imag != 0.0):
            raise ValueError
        array = array.real
    if array.dtype.kind not in "iuf":
        raise ValueError
    return array.astype(float, copy=False)


def is_solution(problem, solution) -> bool:
    try:
        points = np.asarray(problem["points"], dtype=float)
        ellipsoid = solution["ellipsoid"]
        transform = _as_real(ellipsoid["X"])
        offset = _as_real(ellipsoid["Y"])
        reported = _as_real(solution["objective_value"])
        if points.ndim != 2 or transform.shape != (points.shape[1], points.shape[1]) or offset.shape != (points.shape[1],) or reported.shape != ():
            return False
        if not all(np.all(np.isfinite(array)) for array in (points, transform, offset, reported)):
            return False
        if np.linalg.norm(transform - transform.T, ord="fro") > 1e-7 * max(1.0, float(np.linalg.norm(transform, ord="fro"))):
            return False
        eigenvalues = np.linalg.eigvalsh((transform + transform.T) / 2.0)
        if np.min(eigenvalues, initial=1.0) <= 0.0:
            return False
        norms = np.linalg.norm(points @ transform + offset, axis=1)
        if np.any(norms > 1.0 + 2e-5):
            return False
        sign, log_determinant = np.linalg.slogdet((transform + transform.T) / 2.0)
        if sign <= 0:
            return False
        objective = float(-log_determinant)
        if abs(float(reported) - objective) > 2e-5 * max(1.0, abs(objective)):
            return False
        variable = cp.Variable(transform.shape, symmetric=True)
        center = cp.Variable(points.shape[1])
        constraints = [cp.SOC(1, variable @ point + center) for point in points]
        model = cp.Problem(cp.Minimize(-cp.log_det(variable)), constraints)
        model.solve(solver=cp.CLARABEL, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            return False
        return bool(objective <= float(model.value) + 2e-5 * max(1.0, abs(float(model.value))))
    except Exception:
        return False
