import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        fixed_costs = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        costs = np.asarray(problem["transportation_costs"], dtype=float)
        n = fixed_costs.size
        m = demands.size
        if fixed_costs.ndim != 1 or capacities.ndim != 1 or demands.ndim != 1 or costs.shape != (n, m):
            return False
        if not (np.all(np.isfinite(fixed_costs)) and np.all(np.isfinite(capacities))
                and np.all(np.isfinite(demands)) and np.all(np.isfinite(costs))):
            return False

        assignments = np.asarray(solution["assignments"], dtype=float)
        status = np.asarray(solution["facility_status"])
        declared = float(solution["objective_value"])
        if assignments.shape != (n, m) or status.shape != (n,):
            return False
        if not np.all(np.isfinite(assignments)) or not np.all(np.isfinite(declared)):
            return False
        if np.any(np.abs(assignments - np.round(assignments)) > 1e-7):
            return False
        assignments = np.rint(assignments)
        if np.any(assignments < -1e-9) or np.any(assignments > 1 + 1e-9):
            return False
        if np.any(np.abs(status.astype(float) - np.round(status.astype(float))) > 1e-9):
            return False
        status = np.rint(status.astype(float)).astype(int)
        if not np.all((status == 0) | (status == 1)):
            return False
        if np.any(assignments > status[:, None] + 1e-9):
            return False
        if np.any(np.abs(assignments.sum(axis=0) - 1.0) > 1e-7):
            return False
        if np.any(demands @ assignments.T > capacities * status + 1e-7):
            return False

        computed = float(fixed_costs @ status + np.sum(costs * assignments))
        if abs(computed - declared) > 1e-6 * max(1.0, abs(computed)):
            return False

        num_vars = n + n * m
        rows = []
        cols = []
        vals = []
        row = 0
        for j in range(m):
            for i in range(n):
                rows.append(row)
                cols.append(n + i * m + j)
                vals.append(1.0)
            row += 1
        for i in range(n):
            rows.extend([row] * (m + 1))
            cols.append(i)
            vals.append(-capacities[i])
            for j in range(m):
                cols.append(n + i * m + j)
                vals.append(demands[j])
            row += 1
        for i in range(n):
            for j in range(m):
                rows.extend([row, row])
                cols.extend([n + i * m + j, i])
                vals.extend([1.0, -1.0])
                row += 1
        lower = np.full(row, -np.inf)
        upper = np.full(row, np.inf)
        lower[:m] = upper[:m] = 1.0
        upper[m:] = 0.0
        matrix = coo_matrix((vals, (rows, cols)), shape=(row, num_vars)).tocsr()
        result = milp(
            np.concatenate([fixed_costs, costs.ravel()]),
            integrality=np.ones(num_vars),
            bounds=Bounds(0.0, 1.0),
            constraints=LinearConstraint(matrix, lower, upper),
        )
        if not result.success:
            return False
        tolerance = 1e-6 * max(1.0, abs(float(result.fun)))
        return computed <= float(result.fun) + tolerance
    except Exception:
        return False
