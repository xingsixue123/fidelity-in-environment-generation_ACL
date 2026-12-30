"""Validator for max_flow_min_cost.

Accepted iff the answer is an n x n matrix of finite flows with 0 <= f_ij <= capacity_ij (and f_ij = 0 where there is
no edge), flow conservation at every node other than s and t, net outflow of s equal to the maximum s-t flow value,
and total cost (sum f_ij * cost_ij) not larger than the cost of the reference solve()'s flow. (The reference passes
costs under the wrong networkx attribute and so returns a max flow that is not min-cost; the owner accepts it, so
its cost is the bar; genuinely min-cost answers are cheaper and pass.)
Integer data, so tolerances are tiny (1e-6 relative).
"""
import numpy as np

_TOL = 1e-6


def _reference_cost(cap_list, cost_list, s, t):
    """Max-flow value, and cost (from the cost matrix) of the flow returned by the task's reference solve().

    NOTE: the reference builds its graph with edge attribute 'cost' while networkx minimises attribute 'weight', so
    the reference flow is a maximum flow that is generally NOT of minimum cost. The benchmark owner accepts the
    reference output, so the cost bar is the cost of that reference flow (true min-cost flows are cheaper and pass).
    """
    import networkx as nx
    n = len(cap_list)
    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    for i in range(n):
        for j in range(n):
            if cap_list[i][j] > 0:
                G.add_edge(i, j, capacity=cap_list[i][j], cost=cost_list[i][j])
    flow = nx.max_flow_min_cost(G, s, t)
    total = 0.0
    for i, nbrs in flow.items():
        for j, f in nbrs.items():
            total += float(f) * float(cost_list[i][j])
    value = nx.maximum_flow_value(G, s, t)
    return float(value), total


def _check(problem, solution):
    cap_list = problem["capacity"]
    cost_list = problem["cost"]
    s, t = int(problem["s"]), int(problem["t"])
    cap = np.asarray(cap_list)
    cost = np.asarray(cost_list)
    n = cap.shape[0]
    if cap.shape != (n, n) or cost.shape != (n, n):
        return False

    if isinstance(solution, (str, bytes, dict)) or solution is None:
        return False
    F = np.asarray(solution)
    if F.dtype == object or F.dtype.kind not in "iuf" or F.shape != (n, n):
        return False
    F = F.astype(np.float64)
    if not np.all(np.isfinite(F)):
        return False
    capf = cap.astype(np.float64)
    costf = cost.astype(np.float64)
    scale = max(1.0, float(capf.max()) if capf.size else 1.0)
    tol = _TOL * scale

    # capacity constraints (no flow on non-edges)
    if np.any(F < -tol) or np.any(F > capf + tol):
        return False
    if np.any(np.abs(F[capf <= 0]) > tol):
        return False

    # conservation
    net_out = F.sum(axis=1) - F.sum(axis=0)
    others = np.ones(n, dtype=bool)
    others[[s, t]] = False
    if np.any(np.abs(net_out[others]) > tol * n):
        return False
    value = net_out[s]
    if abs(value + net_out[t]) > tol * n:
        return False

    opt_value, opt_cost = _reference_cost(cap_list, cost_list, s, t)
    if abs(value - opt_value) > tol * n:
        return False
    total_cost = float(np.sum(F * costf))
    return bool(total_cost <= opt_cost + _TOL * max(1.0, abs(opt_cost)))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
