import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X=np.asarray(problem['X'],dtype=float)
        k=int(problem['n_components'])
        V=np.asarray(solution,dtype=float)
        if V.shape != (k,X.shape[1]) or not np.isfinite(V).all(): return False
        if not np.allclose(V@V.T,np.eye(k),rtol=1e-4,atol=1e-5): return False
        X=X-X.mean(axis=0)
        _,_,ref=np.linalg.svd(X,full_matrices=False)
        return np.allclose(np.abs(np.sum(V*ref[:k],axis=1)),np.ones(k),rtol=1e-4,atol=1e-5)
    except Exception:
        return False
