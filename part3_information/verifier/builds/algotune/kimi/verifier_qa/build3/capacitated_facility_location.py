import cvxpy as cp
import numpy as np


def _reference_objective(fixed_costs, capacities, demands, transportation_costs):
    n = len(fixed_costs)
    m = len(demands)
    y = cp.Variable(n, boolean=True)
    x = cp.Variable((n, m), boolean=True)
    objective = cp.Minimize(fixed_costs @ y + cp.sum(cp.multiply(transportation_costs, x)))
    constraints = [cp.sum(x[:, j]) == 1 for j in range(m)]
    for i in range(n):
        constraints.append(demands @ x[i, :] <= capacities[i] * y[i])
        constraints.extend(x[i, j] <= y[i] for j in range(m))
    model = cp.Problem(objective, constraints)
    model.solve(solver=cp.HIGHS, verbose=False)
    if model.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or model.value is None or not np.isfinite(model.value):
        raise RuntimeError('CFLP reference failed')
    return float(model.value)


def _check(problem, solution):
    if not isinstance(solution, dict) or any(key not in solution for key in ('objective_value', 'facility_status', 'assignments')):
        return False
    fixed_costs = np.asarray(problem['fixed_costs'], dtype=float)
    capacities = np.asarray(problem['capacities'], dtype=float)
    demands = np.asarray(problem['demands'], dtype=float)
    transportation_costs = np.asarray(problem['transportation_costs'], dtype=float)
    n, m = len(fixed_costs), len(demands)
    if fixed_costs.shape != (n,) or capacities.shape != (n,) or transportation_costs.shape != (n, m):
        return False
    if not all(np.all(np.isfinite(x)) for x in (fixed_costs, capacities, demands, transportation_costs)):
        return False
    status = np.asarray(solution['facility_status'], dtype=float)
    assignments = np.asarray(solution['assignments'], dtype=float)
    if status.shape != (n,) or assignments.shape != (n, m) or not np.all(np.isfinite(status)) or not np.all(np.isfinite(assignments)):
        return False
    opened = status != 0
    x = np.clip(np.round(assignments), 0, 1)
    if not np.all(np.sum(x, axis=0) == 1):
        return False
    if np.any(x > opened[:, None]):
        return False
    loads = x @ demands
    if np.any(loads > capacities * opened + 1e-7):
        return False
    cost = float(fixed_costs @ opened + np.sum(transportation_costs * x))
    reference = _reference_objective(fixed_costs, capacities, demands, transportation_costs)
    return bool(cost <= 1.01 * reference + 1e-6)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
