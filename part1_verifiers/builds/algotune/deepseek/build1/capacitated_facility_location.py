import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float).reshape(-1)
        capacity = np.asarray(problem["capacities"], dtype=float).reshape(-1)
        demand = np.asarray(problem["demands"], dtype=float).reshape(-1)
        costs = np.asarray(problem["transportation_costs"], dtype=float)
        nf, nc = fixed.size, demand.size
        if costs.shape != (nf, nc) or not all(
            np.all(np.isfinite(x)) for x in (fixed, capacity, demand, costs)
        ):
            return False
        if nf == 0 or nc == 0:
            return False
        if np.any(fixed < -1e-9) or np.any(capacity < -1e-9) or np.any(demand < -1e-9):
            return False

        if not isinstance(solution, dict):
            return False
        objective = float(solution["objective_value"])
        status = np.asarray(solution["facility_status"], dtype=float).reshape(-1)
        assign = np.asarray(solution["assignments"], dtype=float)
        if status.size != nf or assign.shape != (nf, nc):
            return False
        if not np.isfinite(objective) or not np.all(np.isfinite(status)) or not np.all(np.isfinite(assign)):
            return False
        if np.any(np.abs(status - np.round(status)) > 1e-7) or np.any((status < -1e-7) | (status > 1 + 1e-7)):
            return False
        if np.any(np.abs(assign - np.round(assign)) > 1e-7):
            return False
        if np.any((assign < -1e-7) | (assign > 1 + 1e-7)):
            return False
        y = (status > 0.5).astype(float)
        x = (assign > 0.5).astype(float)

        if not np.allclose(x.sum(axis=0), 1.0, rtol=0.0, atol=1e-7):
            return False
        if np.any(x > y[:, None] + 1e-7):
            return False
        cap_tol = 1e-7 * max(1.0, float(np.sum(np.abs(capacity))), float(demand.sum()))
        if np.any(demand @ x.T > capacity * y + cap_tol):
            return False

        actual = float(fixed @ y + np.sum(costs * x))
        obj_tol = 1e-6 * max(1.0, abs(actual), abs(objective))
        if abs(actual - objective) > obj_tol:
            return False

        nvar = nf + nf * nc
        c = np.concatenate((fixed, costs.reshape(-1)))
        Aeq = np.zeros((nc, nvar))
        for j in range(nc):
            Aeq[j, nf + j::nc] = 1.0
        Aub = []
        bub = []
        for i in range(nf):
            row = np.zeros(nvar)
            row[i] = -capacity[i]
            row[nf + i * nc:nf + (i + 1) * nc] = demand
            Aub.append(row)
            bub.append(0.0)
        for i in range(nf):
            for j in range(nc):
                row = np.zeros(nvar)
                row[i] = -1.0
                row[nf + i * nc + j] = 1.0
                Aub.append(row)
                bub.append(0.0)
        constraints = [
            LinearConstraint(Aeq, np.ones(nc), np.ones(nc)),
            LinearConstraint(np.asarray(Aub), -np.inf, np.asarray(bub)),
        ]
        res = milp(
            c=c,
            integrality=np.ones(nvar),
            bounds=Bounds(np.zeros(nvar), np.ones(nvar)),
            constraints=constraints,
        )
        if not res.success or res.fun is None or not np.isfinite(res.fun):
            return False
        opt = float(res.fun)
        return actual <= opt + 1e-6 * max(1.0, abs(opt))
    except Exception:
        return False
