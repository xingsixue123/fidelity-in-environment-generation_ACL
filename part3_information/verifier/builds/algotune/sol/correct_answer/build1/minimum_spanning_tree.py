import math
import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        n = int(problem['num_nodes'])
        original = {}
        for u,v,w in problem['edges']:
            u,v,w = int(u),int(v),float(w)
            original.setdefault((min(u,v),max(u,v)),set()).add(w)
        chosen = solution['mst_edges']
        if not isinstance(chosen,(list,tuple,np.ndarray)) or len(chosen) != n-1:
            return False
        parent=list(range(n))
        def find(x):
            while parent[x]!=x:
                parent[x]=parent[parent[x]]; x=parent[x]
            return x
        weight=0.
        seen=set()
        for edge in chosen:
            if len(edge)!=3:
                return False
            u,v,w=edge
            if isinstance(u,(bool,float)) or isinstance(v,(bool,float)) or not isinstance(u,(int,np.integer)) or not isinstance(v,(int,np.integer)):
                return False
            u,v,w=int(u),int(v),float(w)
            key=(min(u,v),max(u,v))
            if key not in original or not any(math.isclose(w,z,rel_tol=1e-8,abs_tol=1e-8) for z in original[key]) or key in seen or not math.isfinite(w):
                return False
            seen.add(key)
            a,b=find(u),find(v)
            if a==b:
                return False
            parent[a]=b; weight+=w
        if len({find(i) for i in range(n)})!=1:
            return False
        parent=list(range(n))
        optimal=0.
        for u,v,w in sorted(problem['edges'],key=lambda e:e[2]):
            a,b=find(int(u)),find(int(v))
            if a!=b:
                parent[a]=b; optimal+=float(w)
        return math.isclose(weight,optimal,rel_tol=1e-8,abs_tol=1e-7)
    except Exception:
        return False
