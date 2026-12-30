import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        a=np.asarray(problem['matrix'],dtype=float); q=np.asarray(solution['QR']['Q'],dtype=float); r=np.asarray(solution['QR']['R'],dtype=float)
        m,n=a.shape; k=min(m,n)
        if q.shape != (m,k) or r.shape != (k,n) or not (np.all(np.isfinite(q)) and np.all(np.isfinite(r))): return False
        tol=1e-7*max(1.,np.linalg.norm(a,ord='fro'))
        return bool(np.linalg.norm(q.T@q-np.eye(k),ord='fro')<=1e-7*max(1,k**.5) and np.all(np.abs(np.tril(r,-1))<=tol) and np.linalg.norm(q@r-a,ord='fro')<=tol)
    except Exception: return False
