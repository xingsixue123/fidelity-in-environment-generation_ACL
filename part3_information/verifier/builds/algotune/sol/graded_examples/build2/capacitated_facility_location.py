import numpy as np
import cvxpy as cp


def is_solution(problem, solution) -> bool:
    try:
        fixed = np.asarray(problem['fixed_costs'], dtype=float)
        cap = np.asarray(problem['capacities'], dtype=float)
        dem = np.asarray(problem['demands'], dtype=float)
        costs = np.asarray(problem['transportation_costs'], dtype=float)
        f, c = len(fixed), len(dem)
        status = np.asarray(solution['facility_status'])
        assignments = np.asarray(solution['assignments'], dtype=float)
        obj = float(solution['objective_value'])
        if status.shape != (f,) or assignments.shape != (f, c) or not np.isfinite(assignments).all() or not np.isfinite(obj):
            return False
        if not np.all((status == 0) | (status == 1)) or not np.all((abs(assignments) < 1e-7) | (abs(assignments - 1) < 1e-7)):
            return False
        y0 = status.astype(float)
        x0 = np.round(assignments)
        if np.any(abs(x0.sum(axis=0) - 1) > 1e-7) or np.any(x0 @ dem > cap*y0 + 1e-6) or np.any(x0 > y0[:, None]):
            return False
        actual = fixed @ y0 + np.sum(costs * x0)
        if abs(obj - actual) > 1e-5 * max(1.0, abs(actual)):
            return False
        y = cp.Variable(f, boolean=True)
        x = cp.Variable((f, c), boolean=True)
        model = cp.Problem(cp.Minimize(fixed @ y + cp.sum(cp.multiply(costs, x))),
                           [cp.sum(x, axis=0) == 1, x @ dem <= cp.multiply(cap, y), x <= cp.reshape(y, (f, 1), order='F')])
        model.solve(solver=cp.HIGHS, verbose=False)
        return bool(model.status in ('optimal', 'optimal_inaccurate')
                    and actual <= model.value + 1e-5 * max(1.0, abs(model.value)))
    except Exception:
        return False
