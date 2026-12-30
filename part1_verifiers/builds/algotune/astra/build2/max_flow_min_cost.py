"""Check flow feasibility and both levels of the lexicographic objective."""
import numpy as np
from ortools.graph.python import min_cost_flow



def _numeric(value, complex_ok=False, allow_bool=False):
    """Normalize numeric containers without coercing strings or discarding masks."""
    if np.ma.isMaskedArray(value) and np.any(np.ma.getmaskarray(value)):
        raise ValueError('Masked values are not complete output')
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if allow_bool:
            types += (bool, np.bool_)
        if not all(isinstance(v, types) and (allow_bool or not isinstance(v, (bool, np.bool_))) for v in a.flat):
            raise ValueError('Expected numeric entries')
        with np.errstate(over='raise', invalid='raise'):
            a = a.astype(complex if complex_ok else float)
    return a

def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem['capacity'], dtype=float)
        cost = np.asarray(problem['cost'], dtype=float)
        flow = _numeric(solution)
        if flow.shape != capacity.shape or flow.dtype.kind not in 'iuf' or not np.isfinite(flow).all():
            return False
        flow = flow.astype(float)
        n = len(capacity)
        s, t = problem['s'], problem['t']
        if np.any(flow < -1e-8) or np.any(flow > capacity + 1e-8):
            return False
        balance = flow.sum(axis=1) - flow.sum(axis=0)
        internal = np.ones(n, dtype=bool)
        internal[[s, t]] = False
        if np.any(np.abs(balance[internal]) > 1e-7) or abs(balance[s] + balance[t]) > 1e-7:
            return False
        rows, cols = np.nonzero(capacity)
        optimizer = min_cost_flow.SimpleMinCostFlow()
        optimizer.add_arcs_with_capacity_and_unit_cost(
            rows.astype(np.int32), cols.astype(np.int32),
            capacity[rows, cols].astype(np.int64), cost[rows, cols].astype(np.int64))
        supply = int(capacity[s].sum())
        optimizer.set_node_supply(s, supply)
        optimizer.set_node_supply(t, -supply)
        if optimizer.solve_max_flow_with_min_cost() != optimizer.OPTIMAL:
            return False
        value = optimizer.maximum_flow()
        optimum = optimizer.optimal_cost()
        achieved_cost = np.sum(flow * cost)
        return bool(abs(balance[s] - value) <= 1e-7 and np.isfinite(achieved_cost)
                    and abs(achieved_cost - optimum) <= 1e-7 + 1e-9 * abs(optimum))
    except Exception:
        return False
