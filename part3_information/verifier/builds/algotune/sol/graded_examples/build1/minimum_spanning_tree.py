
import networkx as nx
import numpy as np
def _check(problem,solution):
    n=problem['num_nodes']; es=solution['mst_edges']
    if not isinstance(es,list): return False
    supplied={}
    for u,v,w in problem['edges']: supplied.setdefault((min(u,v),max(u,v)),[]).append(w)
    g=nx.Graph(); g.add_nodes_from(range(n)); g.add_weighted_edges_from(problem['edges'])
    if len(es)!=n-nx.number_connected_components(g): return False
    h=nx.Graph(); h.add_nodes_from(range(n)); total=0.
    for edge in es:
        if not isinstance(edge,(list,tuple)) or len(edge)!=3: return False
        u,v,w=edge
        if isinstance(u,bool) or isinstance(v,bool) or not isinstance(u,(int,np.integer)) or not isinstance(v,(int,np.integer)) or not np.isfinite(w): return False
        if not 0<=u<n or not 0<=v<n or u==v or not any(abs(w-t)<=1e-8 for t in supplied.get((min(u,v),max(u,v)),[])): return False
        h.add_edge(u,v); total+=w
    if not nx.is_forest(h) or nx.number_connected_components(h)!=nx.number_connected_components(g): return False
    return abs(total-nx.minimum_spanning_tree(g).size(weight='weight'))<=1e-7*max(1.,abs(total))

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
