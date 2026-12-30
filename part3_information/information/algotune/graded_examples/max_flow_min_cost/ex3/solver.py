import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow
from ortools.graph.python import min_cost_flow


class Solver:
    def solve(self, problem, **kwargs):
        cap = problem["capacity"]
        cost = problem["cost"]
        s = problem["s"]
        t = problem["t"]
        n = len(cap)

        solution = [[0] * n for _ in range(n)]

        try:
            cap_np = np.array(cap, dtype=np.int64)
            cost_np = np.array(cost, dtype=np.int64)

            # Step 1: find max flow value using scipy
            if cap_np.any():
                graph = csr_matrix(cap_np)
                try:
                    maxflow_res = maximum_flow(graph, s, t)
                    flow_value = int(maxflow_res.flow_value)
                except Exception:
                    flow_value = 0
            else:
                flow_value = 0

            if flow_value <= 0:
                return solution

            # Step 2: min cost circulation achieving that flow:
            # add edge t->s with capacity=flow_value and cost 0.
            smcf = min_cost_flow.SimpleMinCostFlow()
            for i in range(n):
                row = cap_np[i]
                for j in np.nonzero(row)[0]:
                    c = int(row[j])
                    if c > 0:
                        smcf.add_arc(int(i), int(j), int(cost_np[i, j]), c)

            # identify a new node for t->s edge (reuse node t->s is fine; it's an arc)
            smcf.add_arc(int(t), int(s), 0, flow_value)

            status = smcf.solve()
            if status != smcf.OPTIMAL:
                return solution

            for k in range(smcf.num_arcs()):
                f = smcf.flow(k)
                if f > 0:
                    u = smcf.tail(k)
                    v = smcf.head(k)
                    if u == t and v == s:
                        continue
                    solution[u][v] = f
            return solution

        except Exception:
            return solution
