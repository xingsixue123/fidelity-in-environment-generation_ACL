import numpy as np

def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'],dtype=float)
        k = int(problem['n_components'])
        V = np.asarray(solution,dtype=float)
        n,d = X.shape
        if V.shape != (k,d) or not np.all(np.isfinite(V)) or not np.allclose(V@V.T,np.eye(k),atol=1e-6,rtol=1e-6):
            return False
        C = X-X.mean(axis=0)
        cov = C.T@C
        eig = np.linalg.eigvalsh(cov)
        optimum = eig[-k:].sum()
        captured = np.trace(V@cov@V.T)
        return bool(captured >= optimum - 1e-6*max(1.,optimum))
    except Exception:
        return False
