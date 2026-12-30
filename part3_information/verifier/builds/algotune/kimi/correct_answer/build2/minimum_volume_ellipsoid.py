import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution["ellipsoid"], dict):
            return False
        ellipsoid = solution["ellipsoid"]
        if np.iscomplexobj(ellipsoid["X"]) or np.iscomplexobj(ellipsoid["Y"]) or np.iscomplexobj(solution["objective_value"]):
            return False
        points = np.asarray(problem["points"], dtype=float)
        transform = np.asarray(ellipsoid["X"], dtype=float)
        offset = np.asarray(ellipsoid["Y"], dtype=float)
        if isinstance(solution["objective_value"], (bool, np.bool_, str, bytes)):
            return False
        reported = float(solution["objective_value"])
        rows, dimensions = points.shape
        if transform.shape != (dimensions, dimensions) or offset.shape != (dimensions,):
            return False
        if not np.all(np.isfinite(transform)) or not np.all(np.isfinite(offset)) or not np.isfinite(reported):
            return False
        scale = max(1.0, float(np.linalg.norm(transform, ord="fro")))
        if np.max(np.abs(transform - transform.T), initial=0.0) > 1e-6 * scale:
            return False
        transform = 0.5 * (transform + transform.T)
        if float(np.linalg.eigvalsh(transform)[0]) <= 0.0:
            return False
        mapped = points @ transform + offset
        if np.max(np.linalg.norm(mapped, axis=1), initial=0.0) > 1.0 + 5e-6:
            return False
        sign, log_determinant = np.linalg.slogdet(transform)
        if sign <= 0:
            return False
        objective = -float(log_determinant)
        if not np.isclose(reported, objective, rtol=1e-5, atol=1e-6):
            return False
        variable_x = cp.Variable((dimensions, dimensions), symmetric=True)
        variable_y = cp.Variable(dimensions)
        constraints = [cp.SOC(1, variable_x @ points[i] + variable_y) for i in range(rows)]
        reference_problem = cp.Problem(cp.Minimize(-cp.log_det(variable_x)), constraints)
        reference_problem.solve(solver=cp.CLARABEL, verbose=False)
        if reference_problem.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            return False
        reference = float(reference_problem.value)
        return objective <= reference + 5e-5 * max(1.0, abs(reference))
    except Exception:
        return False
