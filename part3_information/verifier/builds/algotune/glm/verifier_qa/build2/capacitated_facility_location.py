import numpy as np
from _validator_common import is_matrix, is_vector


def is_solution(problem, solution):
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transport = np.asarray(problem["transportation_costs"], dtype=float)
        if fixed.ndim != 1 or capacities.shape != fixed.shape or demands.ndim != 1 or transport.shape != (fixed.size, demands.size):
            return False
        if not (np.all(np.isfinite(fixed)) and np.all(np.isfinite(capacities)) and np.all(np.isfinite(demands)) and np.all(np.isfinite(transport))):
            return False
        if any(key not in solution for key in ("objective_value", "facility_status", "assignments")):
            return False
        status = solution["facility_status"]
        if isinstance(status, np.ndarray):
            if type(status) is not np.ndarray or status.ndim != 1:
                return False
        elif not isinstance(status, list) or len(status) != fixed.size:
            return False
        status_bool = np.zeros(fixed.size, dtype=bool)
        for index, value in enumerate(status):
            if isinstance(value, (bool, np.bool_)):
                status_bool[index] = bool(value)
            elif isinstance(value, (int, float, np.integer, np.floating)) and np.isfinite(value):
                status_bool[index] = value != 0
            else:
                return False
        assignments = solution["assignments"]
        if not is_matrix(assignments, fixed.size, demands.size, "real", False) and not (fixed.size == 0 and is_vector(assignments, 0)):
            return False
        assignments = np.asarray(assignments, dtype=float)
        if not np.all(np.isfinite(assignments)):
            return False
        assignments = np.rint(assignments)
        if np.max(np.abs(assignments - np.asarray(solution["assignments"], dtype=float))) > 1e-5:
            return False
        if np.any((assignments != 0) & (assignments != 1)) or np.any(assignments < 0):
            return False
        if not np.all(np.isclose(assignments.sum(axis=0), 1.0, rtol=1e-5, atol=1e-5)):
            return False
        load = assignments @ demands
        if np.any(load > capacities * status_bool + 1e-5) or np.any(assignments > status_bool[:, None] + 1e-5):
            return False
        cost = float(fixed @ status_bool + np.sum(transport * assignments))
        import cvxpy as cp
        y = cp.Variable(fixed.size, boolean=True)
        x = cp.Variable((fixed.size, demands.size), boolean=True)
        constraints = [cp.sum(x[:, j]) == 1 for j in range(demands.size)]
        constraints += [demands @ x[i, :] <= capacities[i] * y[i] for i in range(fixed.size)]
        constraints += [x[i, j] <= y[i] for i in range(fixed.size) for j in range(demands.size)]
        reference = cp.Problem(cp.Minimize(fixed @ y + cp.sum(cp.multiply(transport, x))), constraints)
        reference.solve(solver=cp.HIGHS, verbose=False)
        if reference.status not in ("optimal", "optimal_inaccurate") or reference.value is None:
            return False
        return cost <= float(reference.value) + 1e-6
    except Exception:
        return False
