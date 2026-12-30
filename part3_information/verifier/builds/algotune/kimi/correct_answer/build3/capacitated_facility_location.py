import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix


def _as_real(value, allow_bool=False):
    array = np.asarray(value)
    if array.dtype.kind == "c":
        if np.any(array.imag != 0.0):
            raise ValueError
        array = array.real
    valid_kinds = "biuf" if allow_bool else "iuf"
    if array.dtype.kind not in valid_kinds:
        raise ValueError
    return array.astype(float, copy=False)


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transportation = np.asarray(problem["transportation_costs"], dtype=float)
        n, m = len(fixed), len(demands)
        status = _as_real(solution["facility_status"], allow_bool=True)
        assignments = _as_real(solution["assignments"], allow_bool=True)
        reported = _as_real(solution["objective_value"])
        if capacities.shape != (n,) or transportation.shape != (n, m) or status.shape != (n,) or assignments.shape != (n, m) or reported.shape != ():
            return False
        if not all(np.all(np.isfinite(array)) for array in (fixed, capacities, demands, transportation, status, assignments, reported)):
            return False
        binary_status = (np.abs(status) <= 1e-7) | (np.abs(status - 1.0) <= 1e-7)
        binary_assignments = (np.abs(assignments) <= 1e-7) | (np.abs(assignments - 1.0) <= 1e-7)
        if not np.all(binary_status) or not np.all(binary_assignments):
            return False
        opened = np.rint(status)
        if np.any(np.abs(np.sum(assignments, axis=0) - 1.0) > 1e-6) or np.any(assignments > opened[:, None] + 1e-6):
            return False
        used = assignments @ demands
        if np.any(used > capacities * opened + 1e-6 * np.maximum(1.0, capacities)):
            return False
        objective = float(fixed @ opened + np.sum(transportation * assignments))
        if abs(float(reported) - objective) > 1e-6 * max(1.0, abs(objective)):
            return False
        variable_count = n + n * m
        costs = np.concatenate((fixed, transportation.ravel()))
        rows, columns, values = [], [], []
        for facility in range(n):
            for customer in range(m):
                variable = n + facility * m + customer
                rows.extend((customer, m + facility))
                columns.extend((variable, variable))
                values.extend((1.0, demands[customer]))
            rows.append(m + facility)
            columns.append(facility)
            values.append(-capacities[facility])
        matrix = coo_matrix((values, (rows, columns)), shape=(m + n, variable_count)).tocsc()
        lower = np.concatenate((np.ones(m), np.full(n, -np.inf)))
        upper = np.concatenate((np.ones(m), np.zeros(n)))
        result = milp(costs, integrality=np.ones(variable_count), bounds=Bounds(0.0, 1.0), constraints=LinearConstraint(matrix, lower, upper))
        if not result.success:
            return False
        return bool(objective <= float(result.fun) + 1e-6 * max(1.0, abs(float(result.fun))))
    except Exception:
        return False
