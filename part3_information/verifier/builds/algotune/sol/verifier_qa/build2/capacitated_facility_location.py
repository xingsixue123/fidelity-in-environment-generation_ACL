import numpy as np
import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        f = np.asarray(problem['fixed_costs'], dtype=float)
        c = np.asarray(problem['transportation_costs'], dtype=float)
        d = np.asarray(problem['demands'], dtype=float)
        cap = np.asarray(problem['capacities'], dtype=float)
        m, n = c.shape
        if not isinstance(solution, dict) or 'objective_value' not in solution:
            return False
        raw_y = np.asarray(solution['facility_status'])
        raw_x = np.asarray(solution['assignments'], dtype=float)
        if raw_y.shape != (m,) or raw_x.shape != (m,n) or not np.isfinite(raw_x).all():
            return False
        y = raw_y.astype(bool).astype(float)
        x = np.clip(np.round(raw_x), 0, 1)
        if not np.all(x.sum(axis=0) == 1) or np.any(x > y[:,None]) or np.any(x @ d > cap*y + 1e-6):
            return False
        cost = f@y + np.sum(c*x)
        yr = cp.Variable(m, boolean=True)
        xr = cp.Variable((m,n), boolean=True)
        constraints = [cp.sum(xr, axis=0) == 1, xr <= yr[:,None], xr @ d <= cp.multiply(cap, yr)]
        p = cp.Problem(cp.Minimize(f@yr + cp.sum(cp.multiply(c,xr))), constraints)
        p.solve(solver=cp.HIGHS, verbose=False)
        if p.status not in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE) or p.value is None or not np.isfinite(p.value):
            return False
        return cost <= 1.01*p.value + 1e-6
    except Exception:
        return False
