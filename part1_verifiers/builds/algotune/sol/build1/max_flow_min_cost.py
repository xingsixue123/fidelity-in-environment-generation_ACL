import numpy as np
import networkx as nx

def _numeric_output(value, allow_none=False, allow_bool=False):
    if value is None: return allow_none
    if isinstance(value, (bool, np.bool_)): return allow_bool
    if isinstance(value, (int, float, complex, np.number)): return True
    if isinstance(value, np.ndarray):
        if value.dtype == object: return _numeric_output(value.tolist(), allow_none, allow_bool)
        return np.issubdtype(value.dtype, np.number)
    if isinstance(value, dict): return all(_numeric_output(x, allow_none, allow_bool) for x in value.values())
    if isinstance(value, (list, tuple)): return all(_numeric_output(x, allow_none, allow_bool) for x in value)
    return False

def is_solution(problem, solution) -> bool:
    try:
        if not _numeric_output(solution): return False
        C=np.asarray(problem['capacity'],dtype=float); W=np.asarray(problem['cost'],dtype=float); F=np.asarray(solution,dtype=float); n=len(C);s=int(problem['s']);t=int(problem['t'])
        if F.shape!=(n,n) or not np.isfinite(F).all() or np.any(F< -1e-7) or np.any(F>C+1e-7):return False
        balance=F.sum(axis=1)-F.sum(axis=0)
        mask=np.ones(n,dtype=bool);mask[[s,t]]=False
        if np.max(np.abs(balance[mask]),initial=0)>1e-6 or abs(balance[s]+balance[t])>1e-6:return False
        G=nx.DiGraph();G.add_nodes_from(range(n))
        for i,j in zip(*np.where(C>0)):
            G.add_edge(int(i),int(j),capacity=float(C[i,j]),weight=float(W[i,j]))
        best=nx.max_flow_min_cost(G,s,t)
        best_value=sum(best[s].values());best_cost=nx.cost_of_flow(G,best)
        return bool(abs(balance[s]-best_value)<=1e-6*max(1,best_value) and abs(np.sum(F*W)-best_cost)<=1e-6*max(1,best_cost))
    except BaseException:return False
