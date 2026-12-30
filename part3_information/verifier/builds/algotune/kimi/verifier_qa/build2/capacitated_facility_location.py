import cvxpy as cp
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or not all(key in solution for key in ("objective_value", "facility_status", "assignments")):
            return False
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transportation = np.asarray(problem["transportation_costs"], dtype=float)
        n = len(fixed)
        m = len(demands)
        raw_status = solution["facility_status"]
        raw_assignments = solution["assignments"]
        if not isinstance(raw_status, (list, tuple)) and type(raw_status) is not np.ndarray:
            return False
        if not isinstance(raw_assignments, (list, tuple)) and type(raw_assignments) is not np.ndarray:
            return False
        status_array = np.asarray(raw_status, dtype=object)
        assignment_array = np.asarray(raw_assignments)
        if status_array.shape != (n,) or assignment_array.shape != (n, m) or assignment_array.dtype.kind not in "biuf":
            return False
        try:
            opened = np.asarray([bool(value) for value in status_array], dtype=float)
        except Exception:
            return False
        assignments = np.asarray(assignment_array, dtype=float)
        if not np.all(np.isfinite(assignments)):
            return False
        assignments = np.clip(np.rint(assignments), 0.0, 1.0)
        if np.any(np.sum(assignments, axis=0) != 1.0) or np.any(assignments > opened[:, None]):
            return False
        if np.any(assignments @ demands > capacities * opened + 1e-8):
            return False
        candidate_cost = float(fixed @ opened + np.sum(transportation * assignments))
        y = cp.Variable(n, boolean=True)
        x = cp.Variable((n, m), boolean=True)
        constraints = [cp.sum(x[:, j]) == 1 for j in range(m)]
        for i in range(n):
            constraints.append(demands @ x[i, :] <= capacities[i] * y[i])
            constraints.extend([x[i, j] <= y[i] for j in range(m)])
        model = cp.Problem(cp.Minimize(fixed @ y + cp.sum(cp.multiply(transportation, x))), constraints)
        model.solve(solver=cp.HIGHS, verbose=False)
        if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or model.value is None or not np.isfinite(model.value):
            return False
        return candidate_cost <= 1.01 * float(model.value) + 1e-6
    except Exception:
        return False
