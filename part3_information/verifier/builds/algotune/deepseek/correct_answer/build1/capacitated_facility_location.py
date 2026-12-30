import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csc_matrix


_cache = {}


def _optimum(fixed_costs, capacities, demands, transport):
    key = (fixed_costs.tobytes(), capacities.tobytes(), demands.tobytes(), transport.tobytes())
    if key in _cache:
        return _cache[key]
    n = fixed_costs.size
    m = demands.size
    nv = n + n * m
    c = np.empty(nv, dtype=float)
    c[:n] = fixed_costs
    c[n:] = transport.ravel()
    rows = []
    cols = []
    vals = []
    lower = []
    upper = []
    row = 0
    for j in range(m):
        for i in range(n):
            rows.append(row)
            cols.append(n + i * m + j)
            vals.append(1.0)
        lower.append(1.0)
        upper.append(1.0)
        row += 1
    for i in range(n):
        rows.append(row)
        cols.append(i)
        vals.append(-capacities[i])
        for j in range(m):
            rows.append(row)
            cols.append(n + i * m + j)
            vals.append(demands[j])
        lower.append(-np.inf)
        upper.append(0.0)
        row += 1
    for i in range(n):
        for j in range(m):
            rows.append(row)
            cols.append(i)
            vals.append(-1.0)
            rows.append(row)
            cols.append(n + i * m + j)
            vals.append(1.0)
            lower.append(-np.inf)
            upper.append(0.0)
            row += 1
    a = csc_matrix((vals, (rows, cols)), shape=(row, nv))
    res = milp(
        c,
        constraints=LinearConstraint(a, np.asarray(lower), np.asarray(upper)),
        integrality=np.ones(nv),
        bounds=Bounds(0.0, 1.0),
    )
    value = float(res.fun) if res.success else float("inf")
    if len(_cache) > 8:
        _cache.clear()
    _cache[key] = value
    return value


def is_solution(problem, solution) -> bool:
    try:
        fixed_costs = np.asarray(problem["fixed_costs"], dtype=float).ravel()
        capacities = np.asarray(problem["capacities"], dtype=float).ravel()
        demands = np.asarray(problem["demands"], dtype=float).ravel()
        transport = np.asarray(problem["transportation_costs"], dtype=float)
        n = fixed_costs.size
        m = demands.size
        if transport.shape != (n, m):
            return False
        if not (np.all(np.isfinite(fixed_costs)) and np.all(np.isfinite(capacities))
                and np.all(np.isfinite(demands)) and np.all(np.isfinite(transport))):
            return False
        if not isinstance(solution, dict):
            return False
        y = np.asarray(solution["facility_status"], dtype=float).ravel()
        x = np.asarray(solution["assignments"], dtype=float)
        objective = float(solution["objective_value"])
        if y.shape != (n,) or x.shape != (n, m):
            return False
        if not (np.all(np.isfinite(y)) and np.all(np.isfinite(x)) and np.isfinite(objective)):
            return False
        if np.any(np.abs(y - np.round(y)) > 1e-6):
            return False
        if np.any(np.abs(x - np.round(x)) > 1e-6):
            return False
        y = np.round(y)
        x = np.round(x)
        if np.any(y < 0) or np.any(y > 1):
            return False
        if np.any(x < 0) or np.any(x > 1):
            return False
        if np.any(x > y[:, None] + 1e-9):
            return False
        if not np.allclose(x.sum(axis=0), 1.0, rtol=0.0, atol=1e-9):
            return False
        load = x @ demands
        cap_tol = 1e-6 * max(1.0, float(np.max(np.abs(capacities))))
        if np.any(load > capacities * y + cap_tol):
            return False
        cost = float(fixed_costs @ y + np.sum(transport * x))
        if abs(objective - cost) > 1e-5 * max(1.0, abs(cost)) + 1e-7:
            return False
        opt = _optimum(fixed_costs, capacities, demands, transport)
        if not np.isfinite(opt):
            return False
        return cost <= opt + 1e-5 * max(1.0, abs(opt)) + 1e-6
    except Exception:
        return False
