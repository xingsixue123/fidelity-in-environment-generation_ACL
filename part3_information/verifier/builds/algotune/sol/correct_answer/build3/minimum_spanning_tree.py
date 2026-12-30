import math
import networkx as nx
import numpy as np
from numbers import Integral

def is_solution(problem, solution) -> bool:
    try:
        n=int(problem['num_nodes']); raw=solution['mst_edges']
        if not isinstance(raw,(list,tuple,np.ndarray)) or any(len(e)!=3 for e in raw): return False
        g=nx.Graph(); g.add_nodes_from(range(n))
        for u,v,w in problem['edges']: g.add_edge(int(u),int(v),weight=float(w))
        h=nx.Graph(); h.add_nodes_from(range(n)); seen=set()
        for u,v,w in raw:
            if isinstance(u,(bool,np.bool_)) or isinstance(v,(bool,np.bool_)): return False
            if not (isinstance(u,(Integral,float,np.floating)) and isinstance(v,(Integral,float,np.floating))): return False
            if not (math.isfinite(u) and math.isfinite(v) and float(u).is_integer() and float(v).is_integer()): return False
            u=int(u); v=int(v)
            if not (0<=u<n and 0<=v<n): return False
            key=(min(u,v),max(u,v))
            if key in seen or not g.has_edge(u,v) or not math.isfinite(float(w)) or abs(float(w)-g[u][v]['weight'])>1e-8: return False
            seen.add(key); h.add_edge(u,v,weight=float(w))
        if not nx.is_forest(h): return False
        if {frozenset(c) for c in nx.connected_components(h)}!={frozenset(c) for c in nx.connected_components(g)}: return False
        got=sum(d['weight'] for _,_,d in h.edges(data=True)); opt=sum(d['weight'] for _,_,d in nx.minimum_spanning_edges(g,data=True))
        return abs(got-opt)<=1e-7*max(1.,abs(opt))
    except Exception: return False
