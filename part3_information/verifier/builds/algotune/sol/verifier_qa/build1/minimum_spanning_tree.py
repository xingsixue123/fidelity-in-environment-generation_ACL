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
        if not isinstance(solution,dict) or not isinstance(solution.get('mst_edges'),list):return False
        G=nx.Graph(); G.add_nodes_from(range(problem['num_nodes']))
        for u,v,w in problem['edges']:G.add_edge(u,v,weight=w)
        ref=[]
        for u,v,d in nx.minimum_spanning_edges(G,data=True):
            if u>v:u,v=v,u
            ref.append([u,v,d['weight']])
        ref.sort(key=lambda x:(x[0],x[1]))
        got=solution['mst_edges']
        return len(got)==len(ref) and all(isinstance(e,list) and len(e)==3 and all(isinstance(x,(int,float,np.integer,np.floating)) for x in e) and e==r for e,r in zip(got,ref))
    except Exception:return False
