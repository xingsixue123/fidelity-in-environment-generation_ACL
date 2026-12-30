import numpy as np
from scipy.spatial import cKDTree

def is_solution(problem, solution) -> bool:
    try:
        pts=np.asarray(problem['points'],dtype=float)
        q=np.asarray(problem['queries'],dtype=float)
        k=min(int(problem['k']),len(pts))
        idx=np.asarray(solution['indices'])
        dist=np.asarray(solution['distances'],dtype=float)
        if idx.shape!=(len(q),k) or idx.dtype.kind not in 'iu' or dist.shape!=idx.shape or np.any(idx<0) or np.any(idx>=len(pts)) or not np.all(np.isfinite(dist)) or np.any(dist<0):
            return False
        if any(len(set(row.tolist())) != k for row in idx):
            return False
        actual=np.linalg.norm(q[:,None,:]-pts[idx],axis=2)
        nearest=cKDTree(pts).query(q,k=k)[0]
        nearest=np.asarray(nearest).reshape(len(q),k)
        # The description specifies Euclidean distances; FAISS reference returns squared L2.
        for stated in (actual,actual**2):
            if np.allclose(dist,stated,rtol=2e-5,atol=2e-5) and np.all(np.diff(actual,axis=1)>=-1e-6) and np.allclose(actual[:,-1],nearest[:,-1],rtol=2e-5,atol=2e-5):
                return True
        return False
    except Exception:
        return False
