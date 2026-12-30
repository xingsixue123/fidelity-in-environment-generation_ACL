import numpy as np
from scipy.spatial import cKDTree

def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict): return False
        p = np.asarray(problem['points'], dtype=float); q = np.asarray(problem['queries'], dtype=float)
        k = min(int(problem['k']), len(p)); ii = np.asarray(solution['indices']); dd = np.asarray(solution['distances'], dtype=float)
        if ii.shape != (len(q),k) or ii.dtype.kind not in 'iu' or dd.shape != ii.shape or np.any(ii < 0) or np.any(ii >= len(p)) or not np.all(np.isfinite(dd)): return False
        if any(len(set(row.tolist())) != k for row in ii): return False
        actual = np.linalg.norm(p[ii]-q[:,None,:], axis=2)
        # The description calls these Euclidean distances; FAISS returns squared L2.
        if not (np.allclose(dd, actual, rtol=2e-5, atol=2e-5) or np.allclose(dd, actual**2, rtol=2e-5, atol=2e-5)): return False
        if np.any(np.diff(actual, axis=1) < -2e-5): return False
        target = cKDTree(p).query(q,k=k)[0].reshape(len(q),k)
        if not np.allclose(actual, target, rtol=2e-5, atol=2e-5): return False
        if 'boundary_indices' in solution or 'boundary_distances' in solution:
            if 'boundary_indices' not in solution or 'boundary_distances' not in solution: return False
            dim = p.shape[1]; bq=[]
            for d in range(dim):
                z=np.zeros(dim); o=np.ones(dim); bq.extend((z,o))
            bi=np.asarray(solution['boundary_indices']); bd=np.asarray(solution['boundary_distances'],dtype=float)
            bq=np.asarray(bq); bt=cKDTree(p).query(bq,k=k)[0].reshape(len(bq),k)
            if bi.shape != bt.shape or bi.dtype.kind not in 'iu' or bd.shape != bt.shape or np.any(bi<0) or np.any(bi>=len(p)): return False
            ba=np.sum((p[bi]-bq[:,None,:])**2,axis=2)
            if not ((np.allclose(bd,ba,rtol=2e-5,atol=2e-5) or np.allclose(bd,np.sqrt(ba),rtol=2e-5,atol=2e-5)) and np.allclose(ba,bt**2,rtol=2e-5,atol=2e-5)): return False
        return True
    except Exception: return False
