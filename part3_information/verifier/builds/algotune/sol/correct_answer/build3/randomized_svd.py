import numpy as np
from sklearn.utils.extmath import randomized_svd

def is_solution(problem, solution) -> bool:
    try:
        a=np.asarray(problem['matrix'],dtype=float); n,m=a.shape; k=int(problem['n_components'])
        u=np.asarray(solution['U'],dtype=float); s=np.asarray(solution['S'],dtype=float); v=np.asarray(solution['V'],dtype=float)
        if u.shape!=(n,k) or s.shape!=(k,) or v.shape!=(m,k) or not (np.all(np.isfinite(u)) and np.all(np.isfinite(s)) and np.all(np.isfinite(v))): return False
        if np.any(s < -1e-8) or np.any(np.diff(s)>1e-7): return False
        if np.linalg.norm(u.T@u-np.eye(k),ord='fro')>1e-5*max(1,k**.5) or np.linalg.norm(v.T@v-np.eye(k),ord='fro')>1e-5*max(1,k**.5): return False
        recon=(u*s)@v.T; err=np.linalg.norm(a-recon,ord='fro')
        it=10 if problem.get('matrix_type')=='ill_conditioned' else 5
        ur,sr,vr=randomized_svd(a,n_components=k,n_iter=it,random_state=42)
        referr=np.linalg.norm(a-(ur*sr)@vr,ord='fro')
        scale=max(1.,np.linalg.norm(a,ord='fro'))
        if err>referr+1e-3*scale: return False
        return bool(np.linalg.norm(a@v-u*s,ord='fro')<=max(2*referr,1e-5*scale))
    except Exception: return False
