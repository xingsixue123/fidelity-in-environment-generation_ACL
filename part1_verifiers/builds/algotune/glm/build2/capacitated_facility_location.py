import pickle

import cvxpy as cp
import numpy as np


_CACHE = {}


def _array(value):
    try:
        result = np.asarray(value, dtype=float)
        return result if np.all(np.isfinite(result)) else None
    except Exception:
        return None


def _reference_objective(problem):
    key = None
    try:
        key = pickle.dumps(problem, protocol=4)
    except Exception:
        pass
    if key is not None and key in _CACHE:
        return _CACHE[key]
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        costs = np.asarray(problem["transportation_costs"], dtype=float)
        facilities = fixed.size
        customers = demands.size
        y = cp.Variable(facilities, boolean=True)
        x = cp.Variable((facilities, customers), boolean=True)
        constraints = [cp.sum(x, axis=0) == 1]
        for i in range(facilities):
            constraints.append(demands @ x[i, :] <= capacities[i] * y[i])
            constraints.append(x[i, :] <= y[i])
        objective = cp.Minimize(fixed @ y + cp.sum(cp.multiply(costs, x)))
        prob = cp.Problem(objective, constraints)
        prob.solve(solver=cp.HIGHS, verbose=False)
        value = float(prob.value)
        if not np.isfinite(value):
            raise ValueError("infeasible")
    except Exception:
        value = float("inf")
    if key is not None:
        _CACHE[key] = value
    return value


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        costs = _array(problem["transportation_costs"])
        facilities, customers = costs.shape
        if not np.all(np.isfinite(fixed)) or not np.all(np.isfinite(capacities)) or not np.all(np.isfinite(demands)):
            return False
        if fixed.shape != (facilities,) or capacities.shape != (facilities,) or demands.shape != (customers,):
            return False
        y = _array(solution["facility_status"])
        x = _array(solution["assignments"])
        if y is None or x is None or y.shape != (facilities,) or x.shape != (facilities, customers):
            return False
        y = np.rint(y)
        x = np.rint(x)
        if np.max(np.abs(np.asarray(solution["facility_status"], dtype=float) - y)) > 1e-6:
            return False
        if np.max(np.abs(np.asarray(solution["assignments"], dtype=float) - x)) > 1e-6:
            return False
        if np.any((y < 0) | (y > 1)) or np.any((x < 0) | (x > 1)):
            return False
        if np.any(x > y[:, None] + 1e-7) or np.max(np.abs(np.sum(x, axis=0) - 1)) > 1e-7:
            return False
        if np.any(x @ demands > capacities * y + 1e-6 * (1.0 + np.maximum(capacities, 0))):
            return False
        value = float(fixed @ y + np.sum(costs * x))
        reference = _reference_objective(problem)
        return value <= reference + 1e-5 * (1.0 + abs(reference))
    except Exception:
        return False
