import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        needed_problem = ("fixed_costs", "capacities", "demands", "transportation_costs")
        needed_solution = ("objective_value", "facility_status", "assignments")
        if any(k not in problem for k in needed_problem):
            return False
        if any(k not in solution for k in needed_solution):
            return False

        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        capacities = np.asarray(problem["capacities"], dtype=float)
        demands = np.asarray(problem["demands"], dtype=float)
        transport = np.asarray(problem["transportation_costs"], dtype=float)
        nf = fixed.size
        nc = demands.size
        if fixed.ndim != 1 or capacities.shape != (nf,) or demands.ndim != 1:
            return False
        if transport.shape != (nf, nc) or nf == 0 or nc == 0:
            return False
        if not (np.all(np.isfinite(fixed)) and np.all(np.isfinite(capacities)) and
                np.all(np.isfinite(demands)) and np.all(np.isfinite(transport))):
            return False

        status = solution["facility_status"]
        if not isinstance(status, (list, tuple, np.ndarray)) or len(status) != nf:
            return False
        try:
            opened = np.array([1 if bool(v) else 0 for v in status], dtype=int)
        except Exception:
            return False

        raw_x = solution["assignments"]
        if not isinstance(raw_x, (list, tuple, np.ndarray)):
            return False
        x = np.asarray(raw_x, dtype=float)
        if x.shape != (nf, nc) or not np.all(np.isfinite(x)):
            return False
        x = np.clip(np.rint(x), 0.0, 1.0)

        if not np.all(np.sum(x, axis=0) == 1.0):
            return False
        if np.any(x > opened[:, None]):
            return False
        if np.any(demands @ x.T > capacities * opened + 1e-7 * np.maximum(1.0, np.abs(capacities))):
            return False

        cost = float(fixed @ opened + np.sum(transport * x))

        import cvxpy as cp

        yv = cp.Variable(nf, boolean=True)
        xv = cp.Variable((nf, nc), boolean=True)
        objective = cp.Minimize(fixed @ yv + cp.sum(cp.multiply(transport, xv)))
        constraints = [cp.sum(xv[:, j]) == 1 for j in range(nc)]
        for i in range(nf):
            constraints.append(demands @ xv[i, :] <= capacities[i] * yv[i])
        ref_problem = cp.Problem(objective, constraints)
        ref_problem.solve(solver=cp.HIGHS, verbose=False)
        if ref_problem.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            return False
        ref_obj = float(ref_problem.value)
        if not np.isfinite(ref_obj):
            return False
        return bool(cost <= 1.01 * ref_obj + 1e-6)
    except Exception:
        return False
