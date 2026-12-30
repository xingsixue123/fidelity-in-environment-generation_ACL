import numpy as np
import cvxpy as cp
from numbers import Real


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem['fixed_costs'], dtype=float)
        cap = np.asarray(problem['capacities'], dtype=float)
        dem = np.asarray(problem['demands'], dtype=float)
        costs = np.asarray(problem['transportation_costs'], dtype=float)
        n, m = len(fixed), len(dem)
        raw_y = np.asarray(solution['facility_status'])
        raw_x = np.asarray(solution['assignments'])
        if not isinstance(solution['objective_value'], Real) or isinstance(solution['objective_value'], bool):
            return False
        if raw_y.shape != (n,) or raw_x.shape != (n, m):
            return False
        if raw_y.dtype.kind not in 'biu' or raw_x.dtype.kind not in 'biuf' or not np.isfinite(raw_x).all():
            return False
        y = raw_y.astype(float)
        x = raw_x.astype(float)
        if not (np.all(np.abs(y - np.round(y)) < 1e-7) and np.all(np.abs(x - np.round(x)) < 1e-7)):
            return False
        if np.any(y < 0) or np.any(y > 1) or np.any(x < -1e-7) or np.any(x > 1+1e-7):
            return False
        if not np.allclose(x.sum(axis=0), 1, atol=1e-7) or np.any(x @ dem > cap*y + 1e-6) or np.any(x > y[:, None] + 1e-7):
            return False
        actual = fixed @ y + np.sum(costs*x)
        claimed = float(solution['objective_value'])
        if not np.isfinite(claimed) or abs(actual-claimed) > 1e-5 * max(1, abs(actual)):
            return False
        yy = cp.Variable(n, boolean=True)
        xx = cp.Variable((n, m), boolean=True)
        constraints = [cp.sum(xx, axis=0) == 1, cp.multiply(xx, dem[None, :]) @ np.ones(m) <= cp.multiply(cap, yy), xx <= yy[:, None]]
        opt = cp.Problem(cp.Minimize(fixed @ yy + cp.sum(cp.multiply(costs, xx))), constraints)
        opt.solve(solver=cp.HIGHS)
        return bool(opt.status == cp.OPTIMAL and actual <= opt.value + 1e-5 * max(1, abs(opt.value)))
    except Exception:
        return False
