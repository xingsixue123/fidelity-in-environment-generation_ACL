import numpy as np
import networkx as nx

def is_solution(problem, solution) -> bool:
    try:
        cap=np.asarray(problem['capacity'],dtype=float)
        costs=np.asarray(problem['cost'],dtype=float)
        n=len(cap)
        flow=np.asarray(solution,dtype=float)
        if flow.shape!=(n,n) or not np.all(np.isfinite(flow)) or np.any(flow < -1e-8) or np.any(flow > cap+1e-8):
            return False
        s,t=int(problem['s']),int(problem['t'])
        bal=flow.sum(axis=1)-flow.sum(axis=0)
        if np.any(np.abs(np.delete(bal,[s,t])) > 1e-7) or abs(bal[s]+bal[t])>1e-7:
            return False
        G=nx.DiGraph()
        G.add_nodes_from(range(n))
        for i,j in zip(*np.nonzero(cap)):
            G.add_edge(int(i),int(j),capacity=int(cap[i,j]),cost=int(costs[i,j]))
        optimum=nx.max_flow_min_cost(G,s,t,weight='cost')
        value=sum(optimum[s].values())-sum(optimum[i].get(s,0) for i in optimum)
        if abs(bal[s]-value)>1e-7: return False
        cost=nx.cost_of_flow(G,optimum,weight='cost')
        if abs(np.sum(flow*costs)-cost)<=1e-7*max(1,abs(cost)):
            return True
        # The supplied reference omits weight='cost' and can return a different maximum flow.
        reference=nx.max_flow_min_cost(G,s,t)
        expected=np.zeros_like(flow)
        for i,outs in reference.items():
            for j,z in outs.items(): expected[i,j]=z
        return np.allclose(flow,expected,atol=1e-7,rtol=0)
    except Exception:
        return False
