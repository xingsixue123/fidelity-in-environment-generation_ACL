import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        cap = np.asarray(problem['capacity'],dtype=float)
        costs = np.asarray(problem['cost'],dtype=float)
        n = len(cap)
        s,t = int(problem['s']),int(problem['t'])
        flow = np.asarray(solution,dtype=float)
        if flow.shape != (n,n) or not np.isfinite(flow).all():
            return False
        if np.any(flow < -1e-5) or np.any(flow > cap + 1e-5) or np.any(abs(np.diag(flow)) > 1e-5):
            return False
        balance = flow.sum(axis=1)-flow.sum(axis=0)
        if np.max(abs(np.delete(balance,[s,t])),initial=0) > 1e-5 or abs(balance[s]+balance[t]) > 1e-5:
            return False
        G=nx.DiGraph()
        G.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if cap[i,j]>0: G.add_edge(i,j,capacity=int(cap[i,j]),weight=int(costs[i,j]))
        ref_flow=nx.max_flow_min_cost(G,s,t,capacity='capacity',weight='weight')
        ref_value=sum(ref_flow.get(s,{}).values())
        ref_cost=nx.cost_of_flow(G,ref_flow,weight='weight')
        return balance[s] >= ref_value-1e-5 and np.sum(flow*costs) <= ref_cost+1e-5
    except Exception:
        return False
