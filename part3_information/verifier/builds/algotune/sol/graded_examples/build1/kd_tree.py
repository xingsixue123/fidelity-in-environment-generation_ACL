
import numpy as np
from scipy.spatial import cKDTree
def _one(points,queries,k,indices,distances):
    ix=np.asarray(indices); ds=np.asarray(distances,dtype=float); nq=len(queries)
    if ix.shape!=(nq,k) or ds.shape!=(nq,k) or not np.isfinite(ds).all(): return False
    if ix.dtype.kind not in 'iu' or np.any(ix<0) or np.any(ix>=len(points)): return False
    if k>1 and (np.any(np.diff(ds,axis=1)<-1e-5) or any(len(set(row))!=k for row in ix.tolist())): return False
    p=points.astype(np.float32); q=queries.astype(np.float32)
    actual=np.sum((p[ix]-q[:,None,:])**2,axis=2,dtype=np.float32)
    if not np.allclose(ds,actual,rtol=2e-4,atol=2e-5): return False
    kth=np.asarray(cKDTree(p).query(q,k=k)[0])
    if k==1: kth=kth[:,None]
    return bool(np.all(actual[:,-1]<=kth[:,-1]**2+1e-4))
def _check(problem,solution):
    if not isinstance(solution,dict): return False
    p=np.asarray(problem['points'],dtype=float); q=np.asarray(problem['queries'],dtype=float); k=min(problem['k'],len(p))
    if not _one(p,q,k,solution['indices'],solution['distances']): return False
    if problem.get('distribution')=='hypercube_shell':
        b=[]
        for d in range(p.shape[1]):
            z=np.zeros(p.shape[1]); o=np.ones(p.shape[1]); b.extend([z,o])
        if not _one(p,np.asarray(b),k,solution['boundary_indices'],solution['boundary_distances']): return False
    return True

def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
