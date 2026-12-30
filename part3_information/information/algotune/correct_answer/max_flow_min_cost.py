import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow

class Solver:
    def solve(self, problem, **kw):
        cap = np.asarray(problem["capacity"]); cost = np.asarray(problem["cost"])
        s, t = problem["s"], problem["t"]
        n = len(cap)
        capi = cap.astype(np.int64)
        if not np.array_equal(capi, cap) or not np.array_equal(cost.astype(np.int64), cost):
            return self._nx(problem)
        costi = cost.astype(np.int64)
        mf = maximum_flow(csr_matrix(capi.astype(np.int32)), s, t).flow_value
        out = np.zeros((n, n), dtype=np.int64)
        if mf == 0:
            return out.tolist()
        from ortools.graph.python import min_cost_flow
        smcf = min_cost_flow.SimpleMinCostFlow()
        I, J = np.nonzero(capi)
        smcf.add_arcs_with_capacity_and_unit_cost(I.astype(np.int32), J.astype(np.int32),
                                                  capi[I, J], costi[I, J])
        smcf.set_node_supply(int(s), int(mf)); smcf.set_node_supply(int(t), -int(mf))
        smcf.solve()
        fl = np.array([smcf.flow(a) for a in range(len(I))])
        out[I, J] = fl
        return out.tolist()

    def _nx(self, problem):
        import networkx as nx
        cap = problem["capacity"]; cost = problem["cost"]; n = len(cap)
        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if cap[i][j]:
                    G.add_edge(i, j, capacity=cap[i][j], weight=cost[i][j])
        f = nx.max_flow_min_cost(G, problem["s"], problem["t"])
        out = [[0] * n for _ in range(n)]
        for i in f:
            for j in f[i]:
                out[i][j] = f[i][j]
        return out
