"""Validator for the Capacitated Facility Location task."""
import numpy as np
import cvxpy as cp


def _reference_objective(problem):
    fixed = np.asarray(problem["fixed_costs"], dtype=float)
    cap = np.asarray(problem["capacities"], dtype=float)
    dem = np.asarray(problem["demands"], dtype=float)
    tc = np.asarray(problem["transportation_costs"], dtype=float)
    nf = fixed.size
    nc = dem.size
    y = cp.Variable(nf, boolean=True)
    x = cp.Variable((nf, nc), boolean=True)
    objective = cp.Minimize(fixed @ y + cp.sum(cp.multiply(tc, x)))
    constraints = [cp.sum(x[:, j]) == 1 for j in range(nc)]
    for i in range(nf):
        constraints.append(dem @ x[i, :] <= cap[i] * y[i])
        for j in range(nc):
            constraints.append(x[i, j] <= y[i])
    prob = cp.Problem(objective, constraints)
    prob.solve(solver=cp.HIGHS, verbose=False)
    if prob.status not in ("optimal", "optimal_inaccurate") or prob.value is None:
        return None
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem["fixed_costs"], dtype=float)
        cap = np.asarray(problem["capacities"], dtype=float)
        dem = np.asarray(problem["demands"], dtype=float)
        tc = np.asarray(problem["transportation_costs"], dtype=float)
        nf = fixed.size
        nc = dem.size

        status = np.asarray(solution["facility_status"])
        assign = np.asarray(solution["assignments"], dtype=float)
        declared_obj = float(solution["objective_value"])

        if status.shape != (nf,) or assign.shape != (nf, nc):
            return False
        if not np.all(np.isfinite(assign)) or not np.isfinite(declared_obj):
            return False

        # Facility status must be binary (accept bools or numeric 0/1).
        y = status.astype(float)
        if not np.all(np.isfinite(y)):
            return False
        if np.any(np.abs(y - np.round(y)) > 1e-6):
            return False
        y = np.round(y)
        if np.any((y != 0) & (y != 1)):
            return False

        # Assignment variables must be binary.
        if np.any(assign < -1e-6) or np.any(assign > 1 + 1e-6):
            return False
        if np.any(np.abs(assign - np.round(assign)) > 1e-6):
            return False
        x = np.round(assign)

        # Each customer served exactly once.
        if np.any(np.abs(x.sum(axis=0) - 1.0) > 1e-6):
            return False

        # x_ij <= y_i and capacity constraints.
        if np.any(x > y[:, None] + 1e-9):
            return False
        for i in range(nf):
            if dem @ x[i, :] > cap[i] * y[i] + 1e-6 * max(1.0, abs(cap[i])):
                return False

        actual_obj = float(fixed @ y + np.sum(tc * x))
        if abs(actual_obj - declared_obj) > 1e-6 * max(1.0, abs(actual_obj)):
            return False

        ref = _reference_objective(problem)
        if ref is None or not np.isfinite(ref):
            return False
        # Any feasible solution has objective >= optimum.  A solution at or below
        # the reference value (within tolerance) is optimal; we also verify
        # feasibility above, so a lower value is a legitimate better answer.
        return actual_obj <= ref + 1e-4 * max(1.0, abs(ref)) + 1e-6
    except Exception:
        return False
