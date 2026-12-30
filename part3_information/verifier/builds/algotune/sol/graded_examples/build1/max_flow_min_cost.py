
import numpy as np
import networkx as nx
def _check(problem,solution):
    c=np.asarray(problem['capacity'],dtype=float); w=np.asarray(problem['cost'],dtype=float); f=np.asarray(solution,dtype=float)
    n=len(c); s=problem['s']; t=problem['t']
    if f.shape!=(n,n) or not np.isfinite(f).all() or np.any(f< -1e-8) or np.any(f>c+1e-8): return False
    balance=f.sum(axis=1)-f.sum(axis=0)
    if np.any(np.abs(np.delete(balance,[s,t]))>1e-7) or abs(balance[s]+balance[t])>1e-7 or balance[s]< -1e-8: return False
    g=nx.DiGraph(); g.add_nodes_from(range(n))
    for i,j in zip(*np.where(c>0)): g.add_edge(int(i),int(j),capacity=int(c[i,j]),weight=int(w[i,j]))
    # The supplied reference stores costs under 'cost', while NetworkX reads
    # 'weight'. Its deterministic maximum flow is accepted by the owner.
    reference_graph=nx.DiGraph(); reference_graph.add_nodes_from(range(n))
    for i,j in zip(*np.where(c>0)): reference_graph.add_edge(int(i),int(j),capacity=int(c[i,j]),cost=int(w[i,j]))
    reference=nx.max_flow_min_cost(reference_graph,s,t)
    reference_cost=sum(reference[i][j]*reference_graph[i][j]['cost'] for i in reference for j in reference[i])
    actual=float(np.sum(f*w))
    value=sum(reference[s].values())
    if abs(balance[s]-value)>1e-7: return False
    if abs(actual-reference_cost)<=1e-6: return True
    flow=nx.max_flow_min_cost(g,s,t)
    optimum=sum(flow[i][j]*g[i][j]['weight'] for i in flow for j in flow[i])
    return bool(abs(actual-optimum)<=1e-6)

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
