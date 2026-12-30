import numpy as np
from sklearn.utils.extmath import randomized_svd

def is_solution(problem, solution) -> bool:
    try:
        A=np.asarray(problem['matrix'],dtype=float)
        n,m=A.shape; k=int(problem['n_components'])
        U=np.asarray(solution['U'],dtype=float)
        S=np.asarray(solution['S'],dtype=float)
        V=np.asarray(solution['V'],dtype=float)
        if U.shape!=(n,k) or S.shape!=(k,) or V.shape!=(m,k) or not all(np.all(np.isfinite(a)) for a in (U,S,V)):
            return False
        if np.any(S<0) or np.any(np.diff(S)>1e-7) or not np.allclose(U.T@U,np.eye(k),atol=1e-5,rtol=1e-5) or not np.allclose(V.T@V,np.eye(k),atol=1e-5,rtol=1e-5):
            return False
        residual=np.linalg.norm(A-(U*S)@V.T,ord='fro')
        iters=10 if problem.get('matrix_type')=='ill_conditioned' else 5
        u,s,vt=randomized_svd(A,n_components=k,n_iter=iters,random_state=42)
        baseline=np.linalg.norm(A-(u*s)@vt,ord='fro')
        norm_sq=float(np.sum(A*A))
        explained=max(0.,norm_sq-baseline**2)
        return bool(residual<=1.02*baseline+1e-6*max(1.,np.sqrt(norm_sq)) and
                    norm_sq-residual**2>=0.95*explained-1e-6*max(1.,norm_sq))
    except Exception:
        return False
