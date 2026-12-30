import numpy as np


def _real_array(x):
    a = np.asarray(x)
    if a.dtype.kind not in "fiu":  # reject bool / complex / object / str
        return None
    return a.astype(np.float64)


def _check(problem, solution) -> bool:
    """G must be an orthogonal matrix minimising ||G A - B||_F (the polar factor of B A^T)."""
    try:
        A = _real_array(problem["A"])
        B = _real_array(problem["B"])
        if A is None or B is None or A.ndim != 2 or A.shape != B.shape:
            return False
        if not (np.all(np.isfinite(A)) and np.all(np.isfinite(B))):
            return False
        p = A.shape[0]

        if not isinstance(solution, dict) or "solution" not in solution:
            return False
        G = _real_array(solution["solution"])
        if G is None or G.shape != (p, p) or not np.all(np.isfinite(G)):
            return False

        # orthogonality: G^T G = G G^T = I
        I = np.eye(p)
        if np.max(np.abs(G.T @ G - I)) > 1e-8 or np.max(np.abs(G @ G.T - I)) > 1e-8:
            return False

        # optimality
        M = B @ A.T
        U, S, Vt = np.linalg.svd(M)
        Gs = U @ Vt
        f_scale = float(np.sum(A * A) + np.sum(B * B))
        if f_scale == 0.0:
            return True  # A = B = 0: every orthogonal G is optimal
        f_opt = f_scale - 2.0 * float(np.sum(S))
        f_val = float(np.sum((G @ A - B) ** 2))
        # objective value (necessary; weak) -- relative to the data scale
        if f_val > f_opt + 1e-9 * f_scale:
            return False
        smax = float(S[0]) if len(S) else 0.0
        smin = float(S[-1]) if len(S) else 0.0
        if smax > 0.0 and smin > 1e-8 * smax:
            # the minimiser is unique: compare G itself with it
            if np.linalg.norm(G - Gs) > 1e-7:
                return False
        else:
            # (numerically) singular B A^T: the minimiser is not unique, rely on the first-order
            # optimality condition (G^T M symmetric positive semidefinite) and a tight objective gap
            if f_val > f_opt + 1e-12 * f_scale:
                return False
            Sm = G.T @ M
            nM = float(np.linalg.norm(M))
            if np.linalg.norm(Sm - Sm.T) > 1e-8 * nM:
                return False
            if np.min(np.linalg.eigvalsh((Sm + Sm.T) / 2.0)) < -1e-8 * nM:
                return False
        return True
    except Exception:
        return False


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
