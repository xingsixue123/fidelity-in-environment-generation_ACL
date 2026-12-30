"""Self-contained validator for max_flow_min_cost."""
from ortools.graph.python import min_cost_flow
import numpy as np
from numbers import Real


def _real(value, shape=None, finite=True):
    a = np.asarray(value)
    if a.dtype.kind == 'O':
        if not all(isinstance(v, Real) for v in a.flat):
            raise ValueError('Non-numeric entry')
    elif a.dtype.kind not in 'biuf':
        raise ValueError('Expected real numbers')
    a = np.asarray(a, dtype=np.float64)
    if shape is not None and a.shape != shape:
        raise ValueError('Wrong shape')
    if finite and not np.isfinite(a).all():
        raise ValueError('Nonfinite entry')
    return a


def _indices(value, shape=None):
    raw = np.asarray(value)
    if raw.dtype.kind == 'b':
        raise ValueError('Boolean indices')
    a = _real(value, shape)
    if np.any(a != np.floor(a)) or np.any(np.abs(a) >= 2**53):
        raise ValueError('Nonintegral index')
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.all(np.abs(a - b) <= atol + rtol * np.abs(b)))


def _norm_close(a, b, rtol=1e-6, atol=1e-8):
    err = np.linalg.norm(a - b)
    return bool(np.isfinite(err) and err <= atol + rtol * np.linalg.norm(b))


def is_solution(problem, solution) -> bool:
    try:
        cap = _real(problem['capacity'])
        cost = _real(problem['cost'], cap.shape)
        F = _real(solution, cap.shape)
        s, t = int(problem['s']), int(problem['t'])
        if np.any(F < -1e-8) or np.any(F > cap + 1e-8) or np.any(np.abs(F[cap == 0]) > 1e-8):
            return False
        balance = F.sum(axis=1) - F.sum(axis=0)
        others = np.ones(len(cap), dtype=bool)
        others[[s, t]] = False
        if np.any(np.abs(balance[others]) > 1e-7) or abs(balance[s] + balance[t]) > 1e-7:
            return False
        model = min_cost_flow.SimpleMinCostFlow()
        i, j = np.nonzero(cap)
        if len(i) == 0:
            return bool(np.max(np.abs(F), initial=0) <= 1e-8)
        model.add_arcs_with_capacity_and_unit_cost(i.astype(np.int32), j.astype(np.int32),
                                                  cap[i, j].astype(np.int64), cost[i, j].astype(np.int64))
        supply = int(cap[s].sum())
        model.set_node_supply(s, supply)
        model.set_node_supply(t, -supply)
        status = model.solve_max_flow_with_min_cost()
        if status != model.OPTIMAL:
            return False
        actual_cost = np.sum(F * cost)
        return bool(abs(balance[s] - model.maximum_flow()) <= 1e-7
                    and np.isfinite(actual_cost) and abs(actual_cost - model.optimal_cost()) <= 1e-6)
    except Exception:
        return False
