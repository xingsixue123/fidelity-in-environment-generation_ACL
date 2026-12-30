import numpy as np
import networkx as nx

def _plain(x, seen=None):
    if seen is None:
        seen = set()
    if x is None or isinstance(x, (bytes, int, float, bool, np.generic)):
        return True
    if type(x) is np.ndarray:
        if x.dtype.kind == 'O':
            ident = id(x)
            if ident in seen:
                return False
            seen.add(ident)
            try:
                return all(_plain(v, seen) for v in x.flat)
            finally:
                seen.remove(ident)
        return x.dtype.kind in 'biuf'
    if type(x) not in (dict, list, tuple):
        return False
    ident = id(x)
    if ident in seen:
        return False
    seen.add(ident)
    try:
        if type(x) is dict:
            return all(type(k) is str and _plain(v, seen) for k, v in x.items())
        return all(_plain(v, seen) for v in x)
    finally:
        seen.remove(ident)

def is_solution(problem, solution) -> bool:
    try:
        if not _plain(solution): return False
        C=np.asarray(problem['capacity'],dtype=float); W=np.asarray(problem['cost'],dtype=float)
        F=np.asarray(solution,dtype=float); n=len(C); s=int(problem['s']); t=int(problem['t']); eps=1e-5
        if F.shape!=(n,n) or not np.isfinite(F).all():return False
        if np.any(F < -eps) or np.any(F>C+eps) or np.any(np.abs(np.diag(F))>eps):return False
        if np.any((F>eps)&(F.T>eps)):return False
        balance=F.sum(axis=1)-F.sum(axis=0)
        if np.any(np.abs(np.delete(balance,[s,t]))>eps):return False
        if abs(balance[s]+balance[t])>eps or balance[s]<-eps:return False
        G=nx.DiGraph(); G.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if C[i,j]>0:G.add_edge(i,j,capacity=float(C[i,j]),cost=float(W[i,j]))
        ref=nx.max_flow_min_cost(G,s,t)
        ref_flow=sum(ref[s].values())-sum(row.get(s,0) for row in ref.values())
        ref_cost=nx.cost_of_flow(G,ref,weight='cost')
        return bool(balance[s]>=ref_flow-eps and np.sum(np.maximum(F,0)*W)<=ref_cost+eps)
    except Exception:return False
