import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        n=int(problem['num_nodes'])
        edges=problem['edges']
        given=solution['mst_edges']
        if not isinstance(given,(list,tuple,np.ndarray)) or len(given)!=n-1:
            return False
        weights={}
        for u,v,w in edges:
            u,v=int(u),int(v)
            weights[(min(u,v),max(u,v))]=float(w)
        parent=list(range(n))
        def root(x):
            while parent[x]!=x:
                parent[x]=parent[parent[x]]; x=parent[x]
            return x
        total=0.
        for edge in given:
            if len(edge)!=3:
                return False
            u,v,w=edge
            if isinstance(u,(bool,np.bool_)) or isinstance(v,(bool,np.bool_)) or int(u)!=u or int(v)!=v:
                return False
            u,v=int(u),int(v)
            if not (0<=u<n and 0<=v<n and u!=v) or (min(u,v),max(u,v)) not in weights or not np.isfinite(float(w)) or abs(float(w)-weights[(min(u,v),max(u,v))])>1e-8:
                return False
            ru,rv=root(u),root(v)
            if ru==rv:
                return False
            parent[ru]=rv
            total+=weights[(min(u,v),max(u,v))]
        if len({root(i) for i in range(n)})!=1:
            return False
        parent=list(range(n)); optimum=0.
        for (u,v),w in sorted(weights.items(),key=lambda pair:pair[1]):
            ru,rv=root(u),root(v)
            if ru!=rv:
                parent[ru]=rv; optimum+=w
        return abs(total-optimum)<=1e-7*max(1.,abs(optimum))
    except Exception:
        return False
