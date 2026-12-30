import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        x=np.asarray(problem['X'],dtype=float); v=np.asarray(solution,dtype=float); k=int(problem['n_components']); d=x.shape[1]
        if v.shape!=(k,d) or not np.all(np.isfinite(v)): return False
        if np.linalg.norm(v@v.T-np.eye(k),ord='fro')>1e-6*max(1,k**.5): return False
        xc=x-x.mean(axis=0); gram=xc.T@xc
        values=np.linalg.eigvalsh(gram)
        opt=values[-k:].sum(); got=np.sum((xc@v.T)**2)
        return bool(got >= opt-1e-6*max(1.,opt))
    except Exception: return False
