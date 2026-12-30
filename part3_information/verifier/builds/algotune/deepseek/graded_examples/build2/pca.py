import numpy as np
from sklearn.decomposition import PCA


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        r = int(problem['n_components'])
        if X.ndim != 2 or r < 1:
            return False
        m, d = X.shape
        if r > d:
            return False
        V = np.asarray(solution, dtype=float)
        if V.shape != (r, d) or not np.all(np.isfinite(V)):
            return False

        if not np.allclose(V @ V.T, np.eye(r), rtol=1e-5, atol=1e-6):
            return False

        Xc = X - X.mean(axis=0)
        model = PCA(n_components=r)
        model.fit(Xc)
        Vref = np.asarray(model.components_, dtype=float)

        # PCA components must be in decreasing-variance order.  Compare the
        # energy captured by each row with the corresponding reference row.
        cand_energy = np.linalg.norm(Xc @ V.T, axis=0)
        ref_energy = np.linalg.norm(Xc @ Vref.T, axis=0)
        scale = max(1.0, float(np.max(ref_energy)))
        return bool(np.allclose(cand_energy, ref_energy, rtol=1e-4, atol=1e-6 * scale))
    except Exception:
        return False
