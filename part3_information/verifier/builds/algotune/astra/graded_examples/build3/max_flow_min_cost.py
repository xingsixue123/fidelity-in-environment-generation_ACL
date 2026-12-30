"""Standalone solution validator for max_flow_min_cost."""
import numpy as np
from numbers import Number


def _array(value, shape=None, *, complex_ok=False, finite=True, boolean=False, strings=False):
    a = np.asarray(value)
    if a.dtype.kind == "O" and any(isinstance(x, (list, tuple, np.ndarray)) for x in a.flat):
        a = np.asarray(a.tolist())
    if shape is not None and a.shape != shape:
        if a.shape == (0,) and 0 in shape:
            a = a.reshape(shape)
        else:
            raise ValueError("Wrong shape")
    kinds = "iuf" + ("b" if boolean else "") + ("c" if complex_ok else "")
    if a.dtype.kind == "O":
        if not all((strings and isinstance(x, (str, np.str_))) or
                   (isinstance(x, Number) and (boolean or not isinstance(x, (bool, np.bool_)))
                    and (complex_ok or not isinstance(x, (complex, np.complexfloating)))) for x in a.flat):
            raise ValueError("Non-numeric entry")
    elif a.dtype.kind not in kinds and not (strings and a.dtype.kind in "US"):
        raise ValueError("Non-numeric array")
    a = a.astype(np.complex128 if complex_ok else np.float64)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("Non-finite entry")
    return a


def _indices(value, shape, upper):
    a = _array(value, shape)
    if np.any(a != np.floor(a)) or np.any(a < 0) or np.any(a >= upper):
        raise ValueError("Invalid index")
    return a.astype(np.int64)


def _close(a, b, rtol=1e-6, atol=1e-8):
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))


def is_solution(problem, solution) -> bool:
    """Validate a candidate without propagating malformed-output exceptions."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False


import networkx as nx


def _validate(problem, solution):
    C, W = _array(problem['capacity']), _array(problem['cost'])
    F = _array(solution, C.shape)
    s, t = int(problem['s']), int(problem['t'])
    if np.any(F < -1e-8) or np.any(F > C + 1e-8) or np.any(abs(F[C == 0]) > 1e-8):
        return False
    balance = F.sum(axis=1) - F.sum(axis=0)
    other = np.ones(len(C), dtype=bool)
    other[[s, t]] = False
    if np.any(abs(balance[other]) > 1e-7) or abs(balance[s]+balance[t]) > 1e-7:
        return False
    G = nx.DiGraph()
    G.add_nodes_from(range(len(C)))
    for u, v in zip(*np.nonzero(C)):
        # Keep the packet's graph attributes: its reference uses default unit weights.
        G.add_edge(int(u), int(v), capacity=int(C[u, v]), cost=int(W[u, v]))
    ref = nx.max_flow_min_cost(G, s, t)
    flow = sum(ref[s].values()) - sum(row.get(s, 0) for row in ref.values())
    if abs(balance[s]-flow) > 1e-7:
        return False
    reference = np.zeros_like(F)
    for u, row in ref.items():
        for v, f in row.items():
            reference[u, v] = f
    if _close(F, reference, rtol=0., atol=1e-8):
        return True
    # Apart from the mandated legacy reference, require a genuine min-cost flow.
    from ortools.graph.python import min_cost_flow
    opt = min_cost_flow.SimpleMinCostFlow()
    for u, v in zip(*np.nonzero(C)):
        opt.add_arc_with_capacity_and_unit_cost(int(u), int(v), int(C[u, v]), int(W[u, v]))
    opt.set_node_supply(s, int(flow))
    opt.set_node_supply(t, -int(flow))
    return opt.solve() == opt.OPTIMAL and abs(np.sum(F*W)-opt.optimal_cost()) <= 1e-7
