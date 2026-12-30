import numpy as np
import cvxpy as cp


def _reference_objective(problem):
    f = np.asarray(problem['fixed_costs'], dtype=float)
    cap = np.asarray(problem['capacities'], dtype=float)
    d = np.asarray(problem['demands'], dtype=float)
    c = np.asarray(problem['transportation_costs'], dtype=float)
    nf = f.size
    nc = d.size
    y = cp.Variable(nf, boolean=True)
    x = cp.Variable((nf, nc), boolean=True)
    obj = cp.Minimize(f @ y + cp.sum(cp.multiply(c, x)))
    cons = [cp.sum(x[:, j]) == 1 for j in range(nc)]
    for i in range(nf):
        cons.append(d @ x[i, :] <= cap[i] * y[i])
        cons.append(x[i, :] <= y[i])
    prob = cp.Problem(obj, cons)
    prob.solve(solver=cp.HIGHS, verbose=False)
    if prob.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or prob.value is None:
        return None
    return float(prob.value)


def is_solution(problem, solution) -> bool:
    try:
        f = np.asarray(problem['fixed_costs'], dtype=float).reshape(-1)
        cap = np.asarray(problem['capacities'], dtype=float).reshape(-1)
        d = np.asarray(problem['demands'], dtype=float).reshape(-1)
        c = np.asarray(problem['transportation_costs'], dtype=float)
        nf = f.size
        nc = d.size
        if c.shape != (nf, nc) or cap.size != nf:
            return False
        if not isinstance(solution, dict) or not all(k in solution for k in ('objective_value', 'facility_status', 'assignments')):
            return False
        if solution['objective_value'] is None:
            return False
        obj = float(solution['objective_value'])
        if not np.isfinite(obj):
            return False

        yraw = np.asarray(solution['facility_status'])
        if yraw.shape != (nf,):
            return False
        y = np.asarray(yraw, dtype=float)
        if not np.all(np.isfinite(y)) or np.any(y < -1e-9) or np.any(y > 1.0 + 1e-9):
            return False
        if not np.allclose(y, np.round(y), atol=1e-7):
            return False
        y = np.round(y).astype(float)

        x = np.asarray(solution['assignments'], dtype=float)
        if x.shape != (nf, nc) or not np.all(np.isfinite(x)):
            return False
        if np.any(x < -1e-9) or np.any(x > 1.0 + 1e-9):
            return False
        if not np.allclose(x, np.round(x), atol=1e-7):
            return False
        x = np.round(x)

        if not np.allclose(x.sum(axis=0), 1.0, rtol=0.0, atol=1e-6):
            return False
        if np.any(x > y[:, None] + 1e-7):
            return False

        loads = x @ d
        if np.any(loads > cap * y + 1e-6 * (1.0 + np.abs(cap))):
            return False

        recomputed = float(f @ y + np.sum(c * x))
        if not np.isclose(obj, recomputed, rtol=1e-6, atol=1e-6):
            return False

        ref = _reference_objective(problem)
        if ref is None:
            return False
        return recomputed <= ref + 1e-5 * (1.0 + abs(ref))
    except Exception:
        return False
