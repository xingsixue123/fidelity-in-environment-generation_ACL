import cvxpy as cp
import numpy as np

from _validator_utils import finite_array, numeric_array, valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("objective_value", "ellipsoid")):
            return False
        if not valid_mapping_keys(solution["ellipsoid"], ("X", "Y")):
            return False
        points = finite_array(problem["points"])
        if points is None or points.ndim != 2 or points.shape[0] < 2:
            return False
        X = finite_array(solution["ellipsoid"]["X"])
        Y = finite_array(solution["ellipsoid"]["Y"])
        objective_value = numeric_array(solution["objective_value"])
        if X is None or Y is None or objective_value is None or X.shape != (points.shape[1], points.shape[1]) or Y.shape != (points.shape[1],):
            return False
        if not np.allclose(X, X.T, atol=1e-5, rtol=1e-5) or np.min(np.linalg.eigvalsh(X)) <= 1e-8:
            return False
        violations = np.linalg.norm(points @ X.T + Y, axis=1) - 1.0
        if np.max(violations) > 1e-5:
            return False
        _, logdet = np.linalg.slogdet(X)
        computed_objective = -float(logdet)
        if not np.isfinite(computed_objective):
            return False
        d = points.shape[1]
        variable_X = cp.Variable((d, d), symmetric=True)
        variable_Y = cp.Variable(d)
        constraints = [cp.SOC(1.0, variable_X @ point + variable_Y) for point in points]
        reference_problem = cp.Problem(cp.Minimize(-cp.log_det(variable_X)), constraints)
        reference_problem.solve(solver=cp.CLARABEL, verbose=False)
        if reference_problem.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or reference_problem.value is None:
            return False
        reference_objective = float(reference_problem.value)
        return abs(computed_objective - reference_objective) <= 1e-4 * max(1.0, abs(reference_objective)) and abs(float(objective_value) - computed_objective) <= 1e-4 * max(1.0, abs(computed_objective))
    except Exception:
        return False

