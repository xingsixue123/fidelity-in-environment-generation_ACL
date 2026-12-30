import numpy as np
import networkx as nx

def is_solution(problem, solution) -> bool:
    try:
        cap=np.asarray(problem['capacity'],dtype=float)
        cost=np.asarray(problem['cost'],dtype=float)
        flow=np.asarray(solution,dtype=float)
        n=len(cap); s=int(problem['s']); t=int(problem['t'])
        if flow.shape!=(n,n) or not np.all(np.isfinite(flow)) or np.any(flow < -1e-8) or np.any(flow > cap+1e-8):
            return False
        balance=flow.sum(axis=1)-flow.sum(axis=0)
        value=balance[s]
        if value < -1e-8 or abs(balance[t]+value)>1e-7 or np.max(np.abs(np.delete(balance,[s,t])))>1e-7:
            return False
        G=nx.DiGraph(); G.add_nodes_from(range(n))
        for i,j in np.argwhere(cap>0):
            G.add_edge(int(i),int(j),capacity=int(cap[i,j]),weight=int(cost[i,j]))
        opt=nx.max_flow_min_cost(G,s,t)
        opt_value=sum(opt[s].values())
        opt_cost=nx.cost_of_flow(G,opt)
        return bool(abs(value-opt_value)<=1e-7 and abs(float(np.sum(flow*cost))-opt_cost)<=1e-6*max(1.,abs(opt_cost)))
    except Exception:
        return False
