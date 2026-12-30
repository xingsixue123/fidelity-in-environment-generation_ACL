import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        if X.ndim != 2:
            return False
        m, n = X.shape
        r = int(problem["n_components"])
        if r < 0 or r > n:
            return False
        V = np.asarray(solution, dtype=float)
        if V.shape != (r, n):
            return False
        if not np.all(np.isfinite(V)):
            return False

        # Orthonormal rows.
        if np.max(np.abs(V @ V.T - np.eye(r))) > 1e-6:
            return False

        Xc = X - X.mean(axis=0, keepdims=True)
        # Captured energy must be essentially optimal for an r-dimensional subspace.
        row_energy = np.array([float(np.sum((Xc @ V[i]) ** 2)) for i in range(r)])
        try:
            sv = np.linalg.svd(Xc, compute_uv=False)
        except np.linalg.LinAlgError:
            return False
        opt = float(np.sum(sv[:r] ** 2))
        cap = float(np.sum(row_energy))
        if cap < opt - 1e-5 * max(1.0, opt):
            return False

        # Principal components are ordered by explained variance.
        for i in range(r - 1):
            if row_energy[i + 1] > row_energy[i] + 1e-6 * max(1.0, row_energy[i]):
                return False
        return True
    except Exception:
        return False
