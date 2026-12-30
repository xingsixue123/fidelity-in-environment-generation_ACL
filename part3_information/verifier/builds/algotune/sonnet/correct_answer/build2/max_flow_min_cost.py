import numpy as np


def _flow_matrix(x, n):
    try:
        if x is None or isinstance(x, (str, bytes, dict)):
            return None
        a = np.asarray(x)
        if a.dtype.kind not in "iuf":
            return None
        a = a.astype(np.float64)
        if a.shape != (n, n) or not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _solve_lp(cap, cost, s, t):
    """Return (max flow value, min cost among maximum flows) via two linear programs (HiGHS)."""
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix
    n = cap.shape[0]
    I, J = np.nonzero(cap > 0)
    m = len(I)
    if m == 0:
        return 0.0, 0.0
    c_cost = cost[I, J].astype(np.float64)
    # node-arc incidence: out - in
    rows = np.concatenate([I, J])
    cols = np.concatenate([np.arange(m), np.arange(m)])
    vals = np.concatenate([np.ones(m), -np.ones(m)])
    N = coo_matrix((vals, (rows, cols)), shape=(n, m)).tocsr()
    inner = [i for i in range(n) if i != s and i != t]
    A_eq = N[inner]
    b_eq = np.zeros(len(inner))
    bounds = [(0.0, float(cap[i, j])) for i, j in zip(I, J)]
    # stage 1: maximise the net flow out of s
    c1 = -np.asarray(N[s].todense()).ravel()
    r1 = linprog(c1, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if r1.status != 0:
        return None
    F = -float(r1.fun)
    # stage 2: min cost subject to the flow value being F
    A2 = N[[s]]
    from scipy.sparse import vstack
    A_eq2 = vstack([A_eq, A2]).tocsr()
    b_eq2 = np.concatenate([b_eq, [F]])
    r2 = linprog(c_cost, A_eq=A_eq2, b_eq=b_eq2, bounds=bounds, method="highs")
    if r2.status != 0:
        # tiny numerical infeasibility of the equality: relax slightly
        from scipy.sparse import vstack as vs
        r2 = linprog(c_cost, A_ub=-A2, b_ub=[-(F - 1e-9 * max(1.0, F))], A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
        if r2.status != 0:
            return None
    return F, float(r2.fun)


def is_solution(problem, solution) -> bool:
    try:
        cap = np.asarray(problem["capacity"], dtype=np.float64)
        cost = np.asarray(problem["cost"], dtype=np.float64)
        s, t = int(problem["s"]), int(problem["t"])
        n = cap.shape[0]
        if cap.ndim != 2 or cap.shape != (n, n) or cost.shape != (n, n):
            return False
        f = _flow_matrix(solution, n)
        if f is None:
            return False
        scale = max(1.0, float(np.max(cap)))
        tol = 1e-6 * scale
        # 0 <= f <= capacity, nothing on non-edges
        if np.any(f < -tol) or np.any(f > cap + tol):
            return False
        if np.any(np.abs(f[cap <= 0]) > tol):
            return False
        # conservation at every node except s and t
        net = f.sum(axis=1) - f.sum(axis=0)  # out - in
        mask = np.ones(n, dtype=bool)
        mask[[s, t]] = False
        if np.any(np.abs(net[mask]) > tol):
            return False
        value = float(net[s])
        if abs(value + float(net[t])) > tol:
            return False
        res = _solve_lp(cap, cost, s, t)
        if res is None:
            return False
        F, c_opt = res
        # maximum flow
        if value < F - tol:
            return False
        # minimum cost among maximum flows
        c_sol = float(np.sum(f * cost))
        return bool(c_sol <= c_opt + 1e-6 * max(1.0, abs(c_opt)))
    except Exception:
        return False
