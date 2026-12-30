"""Validator for max_flow_min_cost: flow matrix F (n x n) must be a feasible s-t flow (0 <= F <= capacity, flow
conservation at every node other than s and t) of maximum value, whose total cost sum(cost*F) equals the minimum cost
among maximum flows.  Integral and fractional optimal flows are both accepted (tolerance 1e-6)."""
import hashlib
import numpy as np

_CACHE = {}
EPS = 1e-6


def _real_array(x):
    try:
        a = np.asarray(x)
        if a.dtype.kind in 'US':
            return None
        if a.dtype.kind == 'O':
            a = np.array(x, dtype=np.float64)
        if a.dtype.kind == 'c':
            if np.any(a.imag != 0):
                return None
            a = a.real
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _lp_reference(cap, cost, s, t):
    """(max-flow value, min cost of a max flow) with HiGHS LPs (works for non-integral data too)."""
    from scipy.optimize import linprog
    from scipy.sparse import csr_matrix
    n = cap.shape[0]
    I, J = np.nonzero(cap > 0)
    E = len(I)
    if E == 0:
        return 0.0, 0.0
    # node-arc incidence (out - in)
    rows = np.concatenate([I, J])
    cols = np.concatenate([np.arange(E), np.arange(E)])
    vals = np.concatenate([np.ones(E), -np.ones(E)])
    B = csr_matrix((vals, (rows, cols)), shape=(n, E))
    keep = [v for v in range(n) if v != s and v != t]
    Bk = B[keep]
    bounds = [(0, float(c)) for c in cap[I, J]]
    c1 = -np.asarray(B[s].todense()).ravel()               # maximise net outflow of s
    r1 = linprog(c1, A_eq=Bk, b_eq=np.zeros(len(keep)), bounds=bounds, method='highs')
    if r1.status != 0:
        return None
    F = -r1.fun
    from scipy.sparse import vstack
    Aeq = vstack([Bk, B[[s]]]).tocsr()
    beq = np.concatenate([np.zeros(len(keep)), [F]])
    r2 = linprog(cost[I, J], A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
    if r2.status != 0:
        return None
    return float(F), float(r2.fun)


def _reference(cap, cost, s, t):
    n = cap.shape[0]
    integral = bool(np.all(cap == np.round(cap)) and np.all(cost == np.round(cost)) and np.max(cap, initial=0) < 2 ** 30)
    if integral:
        try:
            from scipy.sparse import csr_matrix
            from scipy.sparse.csgraph import maximum_flow
            capi = np.round(cap).astype(np.int64)
            mf = int(maximum_flow(csr_matrix(capi.astype(np.int32)), int(s), int(t)).flow_value)
            if mf == 0:
                return 0.0, 0.0
            from ortools.graph.python import min_cost_flow
            smcf = min_cost_flow.SimpleMinCostFlow()
            I, J = np.nonzero(capi)
            smcf.add_arcs_with_capacity_and_unit_cost(I.astype(np.int32), J.astype(np.int32), capi[I, J],
                                                      np.round(cost[I, J]).astype(np.int64))
            smcf.set_node_supply(int(s), mf)
            smcf.set_node_supply(int(t), -mf)
            st = smcf.solve()
            if st == smcf.OPTIMAL:
                return float(mf), float(smcf.optimal_cost())
        except Exception:
            pass
    return _lp_reference(cap, cost, s, t)


def is_solution(problem, solution) -> bool:
    try:
        cap = _real_array(problem['capacity'])
        cost = _real_array(problem['cost'])
        s = int(problem['s'])
        t = int(problem['t'])
        if cap is None or cost is None or cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
            return False
        n = cap.shape[0]
        if not (0 <= s < n and 0 <= t < n) or s == t:
            return False
        F = _real_array(solution)
        if F is None or F.shape != (n, n):
            return False
        # capacity constraints
        if np.min(F) < -EPS or np.any(F > cap + EPS * np.maximum(1.0, cap)):
            return False
        F = np.maximum(F, 0.0)
        # conservation at all nodes except s, t
        net = F.sum(axis=1) - F.sum(axis=0)           # outflow - inflow
        mask = np.ones(n, dtype=bool)
        mask[[s, t]] = False
        if np.any(np.abs(net[mask]) > EPS * max(1.0, float(np.max(cap)))):
            return False
        value = float(net[s])
        total_cost = float(np.sum(cost * F))
        key = hashlib.sha1(cap.tobytes() + cost.tobytes() + str((n, s, t)).encode()).hexdigest()
        if key not in _CACHE:
            if len(_CACHE) > 64:
                _CACHE.clear()
            _CACHE[key] = _reference(cap, cost, s, t)
        ref = _CACHE[key]
        if ref is None:
            return False
        mf, mc = ref
        if abs(value - mf) > EPS * max(1.0, mf):
            return False
        if abs(float(-net[t]) - mf) > EPS * max(1.0, mf):
            return False
        return bool(total_cost <= mc + EPS * max(1.0, abs(mc)))
    except Exception:
        return False
