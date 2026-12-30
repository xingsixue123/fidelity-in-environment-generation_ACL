import math

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix


def _reference_objective(problem):
    fixed = np.asarray(problem["fixed_costs"], dtype=float)
    capacities = np.asarray(problem["capacities"], dtype=float)
    demands = np.asarray(problem["demands"], dtype=float)
    transport = np.asarray(problem["transportation_costs"], dtype=float)
    nf, nc = transport.shape
    if fixed.shape != (nf,) or capacities.shape != (nf,) or demands.shape != (nc,):
        return None

    nvars = nf + nf * nc
    c = np.concatenate((fixed, transport.reshape(-1)))
    eq = lil_matrix((nc, nvars), dtype=float)
    for j in range(nc):
        for i in range(nf):
            eq[j, nf + i * nc + j] = 1.0

    cap = lil_matrix((nf, nvars), dtype=float)
    xy = lil_matrix((nf * nc, nvars), dtype=float)
    row = 0
    for i in range(nf):
        cap[i, i] = -capacities[i]
        for j in range(nc):
            cap[i, nf + i * nc + j] = demands[j]
            xy[row, nf + i * nc + j] = 1.0
            xy[row, i] = -1.0
            row += 1

    constraints = [
        LinearConstraint(eq.tocsr(), np.ones(nc), np.ones(nc)),
        LinearConstraint(cap.tocsr(), np.full(nf, -np.inf), np.zeros(nf)),
        LinearConstraint(xy.tocsr(), np.full(nf * nc, -np.inf), np.zeros(nf * nc)),
    ]
    result = milp(
        c,
        integrality=np.ones(nvars),
        bounds=Bounds(np.zeros(nvars), np.ones(nvars)),
        constraints=constraints,
    )
    if not result.success or result.fun is None or not math.isfinite(float(result.fun)):
        return None
    return float(result.fun)


def _status_vector(value, n):
    if not isinstance(value, (list, tuple, np.ndarray)):
        return None
    if len(value) != n:
        return None
    out = np.zeros(n, dtype=bool)
    for i, item in enumerate(value):
        if isinstance(item, (bool, np.bool_)):
            out[i] = bool(item)
        elif isinstance(item, (int, float, np.integer, np.floating)):
            item = float(item)
            if not math.isfinite(item) or (abs(item) > 1e-8 and abs(item - 1.0) > 1e-8):
                return None
            out[i] = item > 0.5
        else:
            return None
    return out


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transport = np.asarray(problem["transportation_costs"], dtype=float)
        nf = fixed.size
        if transport.shape != (nf, demands.size) or capacities.shape != (nf,):
            return False

        y = _status_vector(solution.get("facility_status"), nf)
        if y is None:
            return False
        x = np.asarray(solution.get("assignments"), dtype=float)
        if x.shape != transport.shape or not np.all(np.isfinite(x)):
            return False
        if np.any(np.minimum(np.abs(x), np.abs(x - 1.0)) > 1e-7):
            return False
        claimed = solution.get("objective_value")
        if not isinstance(claimed, (int, float, np.integer, np.floating)):
            return False
        claimed = float(claimed)
        if not math.isfinite(claimed):
            return False

        if np.any(x < -1e-7) or np.any(x > 1.0 + 1e-7):
            return False
        x = np.clip(x, 0.0, 1.0)
        scale = max(1.0, float(np.max(np.abs(transport))), float(np.max(np.abs(demands))),
                    float(np.max(np.abs(capacities))))
        tol = 1e-7 * scale
        if np.any(np.abs(x.sum(axis=0) - 1.0) > tol):
            return False
        if np.any(x > y[:, None] + tol):
            return False
        used = demands @ x.T
        if np.any(used > capacities * y + tol * max(1.0, float(np.sum(demands)))):
            return False

        objective = float(fixed @ y + np.sum(transport * x))
        if abs(claimed - objective) > 1e-6 * max(1.0, abs(objective)):
            return False

        optimum = _reference_objective(problem)
        if optimum is None:
            return False
        return objective <= optimum + 1e-6 * max(1.0, abs(optimum))
    except Exception:
        return False
