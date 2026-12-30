import numpy as np
from sklearn.decomposition import PCA


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        r = int(problem['n_components'])
        if X.ndim != 2 or r < 1:
            return False
        m, n = X.shape
        if r > n:
            return False
        if not np.all(np.isfinite(X)):
            return False

        try:
            V = np.asarray(solution, dtype=float)
        except Exception:
            return False
        if V.shape != (r, n) or not np.all(np.isfinite(V)):
            return False

        # Orthonormal rows.
        gram = V @ V.T
        if np.max(np.abs(gram - np.eye(r))) > 1e-5:
            return False

        centered = X - np.mean(X, axis=0)
        try:
            pca = PCA(n_components=r, svd_solver='full')
            pca.fit(centered)
            ref = np.asarray(pca.components_, dtype=float)
        except Exception:
            return False
        if ref.shape != V.shape:
            return False

        # Component alignment (rows are determined up to sign).
        aligned = True
        for i in range(r):
            if not (
                np.allclose(V[i], ref[i], rtol=1e-4, atol=1e-5)
                or np.allclose(V[i], -ref[i], rtol=1e-4, atol=1e-5)
            ):
                aligned = False
                break
        if aligned:
            return True

        # Also allow alternative orthonormal bases of the same (possibly
        # degenerate) principal subspace.
        proj = V.T @ V
        ref_proj = ref.T @ ref
        if np.max(np.abs(proj - ref_proj)) <= 1e-4:
            return True
        return False
    except Exception:
        return False
