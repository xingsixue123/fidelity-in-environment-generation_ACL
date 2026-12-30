import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix


def is_solution(problem, solution) -> bool:
    try:
        f = np.asarray(problem["fixed_costs"], dtype=float)
        s = np.asarray(problem["capacities"], dtype=float)
        d = np.asarray(problem["demands"], dtype=float)
        c = np.asarray(problem["transportation_costs"], dtype=float)
        if f.ndim != 1 or s.ndim != 1 or d.ndim != 1 or c.ndim != 2:
            return False
        nf = f.size
        nc = d.size
        if s.size != nf or c.shape != (nf, nc):
            return False
        if not (np.all(np.isfinite(f)) and np.all(np.isfinite(s)) and np.all(np.isfinite(d)) and np.all(np.isfinite(c))):
            return False
        if not isinstance(solution, dict):
            return False
        for key in ("objective_value", "facility_status", "assignments"):
            if key not in solution:
                return False

        y_raw = solution["facility_status"]
        if not isinstance(y_raw, (list, tuple, np.ndarray)):
            return False
        y = np.asarray(y_raw)
        if y.shape != (nf,):
            return False
        # Booleans or 0/1 values.
        yf = y.astype(float)
        if not np.all(np.isfinite(yf)) or np.max(np.abs(yf - np.round(yf))) > 1e-9:
            return False
        yb = np.round(yf).astype(np.int64)
        if np.any((yb != 0) & (yb != 1)):
            return False

        x_raw = solution["assignments"]
        if not isinstance(x_raw, (list, tuple, np.ndarray)):
            return False
        X = np.asarray(x_raw, dtype=float)
        if X.shape != (nf, nc) or not np.all(np.isfinite(X)):
            return False
        if np.any(X < -1e-9):
            return False
        # Binary assignment variables.
        if np.max(np.abs(X - np.round(X))) > 1e-6:
            return False
        X = np.round(X)

        # Feasibility of the integer assignment.
        if np.max(np.abs(X.sum(axis=0) - 1.0)) > 1e-6:
            return False
        if np.max(X - yb[:, None]) > 1e-6:
            return False
        load = X @ d
        if np.any(load > s * yb + 1e-6 * np.maximum(1.0, np.abs(s))):
            return False

        obj = float(f @ yb + np.sum(c * X))
        rep = float(solution["objective_value"])
        if not np.isfinite(rep):
            return False
        if abs(rep - obj) > 1e-6 * max(1.0, abs(obj)):
            return False

        # Solve the integer program to obtain the true optimum.
        nv = nf + nf * nc
        cost = np.concatenate([f, c.reshape(-1)])
        integrality = np.ones(nv)
        lb = np.zeros(nv)
        ub = np.ones(nv)
        # Constraints: column sums = 1, capacity, x_ij <= y_i.
        n_rows = nc + nf + nf * nc
        A = lil_matrix((n_rows, nv))
        lo = np.full(n_rows, -np.inf)
        hi = np.full(n_rows, np.inf)
        r = 0
        for j in range(nc):
            for i in range(nf):
                A[r, nf + i * nc + j] = 1.0
            lo[r] = hi[r] = 1.0
            r += 1
        for i in range(nf):
            for j in range(nc):
                A[r, nf + i * nc + j] = d[j]
            A[r, i] = -s[i]
            hi[r] = 0.0
            r += 1
        for i in range(nf):
            for j in range(nc):
                A[r, nf + i * nc + j] = 1.0
                A[r, i] = -1.0
                hi[r] = 0.0
                r += 1
        res = milp(cost, integrality=integrality, bounds=Bounds(lb, ub),
                   constraints=LinearConstraint(A.tocsr(), lo, hi))
        if not res.success or res.fun is None or not np.isfinite(res.fun):
            return False
        opt = float(res.fun)
        return bool(abs(obj - opt) <= 1e-6 * max(1.0, abs(opt)))
    except Exception:
        return False
