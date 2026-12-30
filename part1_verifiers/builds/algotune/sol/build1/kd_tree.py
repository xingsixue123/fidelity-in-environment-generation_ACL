import numpy as np
from scipy.spatial import cKDTree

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
        P=np.asarray(problem['points'],dtype=float);Q=np.asarray(problem['queries'],dtype=float);k=min(int(problem['k']),len(P)); nq=len(Q)
        ids=solution['indices'];dists=np.asarray(solution['distances'],dtype=float)
        if len(ids)!=nq or dists.shape!=(nq,k) or not np.isfinite(dists).all() or np.any(dists<0):return False
        I=np.empty((nq,k),dtype=int)
        for r,row in enumerate(ids):
            if len(row)!=k:return False
            for c,x in enumerate(row):
                if isinstance(x,(bool,np.bool_)) or not isinstance(x,(int,np.integer)) or not 0<=int(x)<len(P):return False
                I[r,c]=int(x)
            if len(set(I[r]))!=k:return False
        true=np.linalg.norm(P[I]-Q[:,None,:],axis=2)
        kth=cKDTree(P).query(Q,k=k)[0]
        kth=np.asarray(kth).reshape(nq,k)[:,-1]
        if np.any(true>kth[:,None]+2e-5):return False
        if np.any(np.diff(true,axis=1)<-2e-5):return False
        euclidean=np.allclose(dists,true,rtol=2e-4,atol=2e-4)
        squared=np.allclose(dists,true**2,rtol=2e-4,atol=2e-4)
        return bool(euclidean or squared)
    except BaseException:return False
