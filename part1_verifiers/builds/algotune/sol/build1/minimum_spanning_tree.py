import numpy as np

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
        n=int(problem['num_nodes']); edges=problem['edges']; chosen=solution['mst_edges']
        if not isinstance(chosen,(list,tuple,np.ndarray)): return False
        weights={}
        for u,v,w in edges:
            u=int(u);v=int(v);weights[(min(u,v),max(u,v))]=float(w)
        def kruskal(items):
            parent=list(range(n))
            def find(x):
                while parent[x]!=x: x=parent[x]
                return x
            total=0.; count=0
            for u,v,w in items:
                a=find(u);b=find(v)
                if a!=b: parent[a]=b; total+=w; count+=1
            return total,count,parent
        best,bcount,_=kruskal(sorted(((u,v,w) for (u,v),w in weights.items()),key=lambda x:x[2]))
        seen=set(); out=[]
        for row in chosen:
            if len(row)!=3:return False
            u,v,w=row
            if isinstance(u,(bool,np.bool_)) or isinstance(v,(bool,np.bool_)) or not isinstance(u,(int,np.integer)) or not isinstance(v,(int,np.integer)):return False
            u=int(u);v=int(v);w=float(w)
            if u==v or not (0<=u<n and 0<=v<n) or not np.isfinite(w):return False
            key=(min(u,v),max(u,v))
            if key in seen or key not in weights or abs(w-weights[key])>1e-7:return False
            seen.add(key);out.append((u,v,w))
        total,count,_=kruskal(out)
        return bool(count==bcount==len(out) and abs(total-best)<=1e-6*max(1,abs(best)))
    except BaseException:return False
