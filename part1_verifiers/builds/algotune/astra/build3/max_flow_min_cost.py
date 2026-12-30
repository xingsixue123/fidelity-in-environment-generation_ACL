"""Self-contained validator for max_flow_min_cost."""
import numpy as np


def _array(value, shape=None, *, complex_ok=False, strings=False, finite=True, boolean=False):
    """Parse numeric containers without broadcasting or discarding imaginary parts."""
    a = np.asarray(value)
    if shape is not None and a.shape != shape:
        raise ValueError("wrong shape")
    allowed = "iuf" + ("c" if complex_ok else "") + ("b" if boolean else "")
    if a.dtype.kind == "O":
        types = (int, float, np.integer, np.floating)
        if complex_ok:
            types += (complex, np.complexfloating)
        if strings:
            types += (str,)
        for item in a.flat:
            if isinstance(item, (bool, np.bool_)):
                if not boolean:
                    raise ValueError("boolean instead of number")
            elif not isinstance(item, types):
                raise ValueError("non-numeric element")
    elif a.dtype.kind not in allowed and not (strings and a.dtype.kind in "US"):
        raise ValueError("non-numeric array")
    a = np.array(a, dtype=np.complex128 if complex_ok else np.float64, copy=True)
    if finite and not np.all(np.isfinite(a)):
        raise ValueError("non-finite number")
    return a


def _integers(value, shape=None):
    a = _array(value, shape)
    if not np.all((np.abs(a) <= 2**53) & (a == np.floor(a))):
        raise ValueError("non-integral value")
    return a.astype(np.int64)


def _scalar(value):
    return float(_array(value, ()))


def _near(a, b, rtol=1e-6, atol=1e-8):
    return bool(np.shape(a) == np.shape(b) and
                np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=False))

import networkx as nx


def _validate(problem, solution):
    capacity = np.asarray(problem["capacity"], dtype=float)
    cost = np.asarray(problem["cost"], dtype=float)
    flow = _array(solution, capacity.shape)
    n = len(capacity)
    s, t = int(problem["s"]), int(problem["t"])
    if not np.all((flow >= -1e-8) & (flow <= capacity + 1e-8)):
        return False
    if not np.all(np.abs(flow[capacity == 0]) <= 1e-8):
        return False
    balance = flow.sum(axis=1) - flow.sum(axis=0)
    interior = np.ones(n, dtype=bool)
    interior[[s, t]] = False
    if not (np.all(np.abs(balance[interior]) <= 1e-7) and abs(balance[s] + balance[t]) <= 1e-7):
        return False
    graph = nx.DiGraph()
    graph.add_nodes_from(range(n))
    for u, v in zip(*np.nonzero(capacity)):
        graph.add_edge(int(u), int(v), capacity=int(capacity[u, v]), weight=int(cost[u, v]))
    # The packet reference stores costs under "cost" but omits weight="cost".
    # Set NetworkX's actual weight attribute to validate the stated min-cost objective.
    optimal = nx.max_flow_min_cost(graph, s, t, capacity="capacity", weight="weight")
    value = sum(optimal[s].values()) - sum(row.get(s, 0) for row in optimal.values())
    optimum_cost = nx.cost_of_flow(graph, optimal, weight="weight")
    return (abs(balance[s] - value) <= 1e-7 and
            abs(np.sum(flow * cost) - optimum_cost) <= 1e-7 + 1e-9 * abs(optimum_cost))


def is_solution(problem, solution) -> bool:
    """Return False for malformed outputs as well as mathematically wrong answers."""
    try:
        with np.errstate(all="ignore"):
            return bool(_validate(problem, solution))
    except BaseException:
        return False

