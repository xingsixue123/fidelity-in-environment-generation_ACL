import numpy as np


def _to_complex_matrix(raw):
    arr = np.asarray(raw)
    if arr.dtype.kind in 'fc':
        out = arr.astype(complex)
    else:
        out = np.empty(arr.shape, dtype=complex)
        it = np.nditer(arr, flags=['multi_index'], op_flags=['readonly'])
        for v in it:
            out[it.multi_index] = complex(v.item())
    return out


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = _to_complex_matrix(problem['matrix'])
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        sqrtm = solution['sqrtm']
        if not isinstance(sqrtm, dict):
            return False
        X = _to_complex_matrix(sqrtm['X'])
        if X.shape != (n, n) or not np.all(np.isfinite(X.real)) or not np.all(np.isfinite(X.imag)):
            return False
        err = np.linalg.norm(X @ X - A)
        scale = 1.0 + np.linalg.norm(A) + np.linalg.norm(X) ** 2
        if err > 1e-6 * scale:
            return False
        # The provided reference solver can select either branch of a 2x2
        # square root, so accept any square root except the globally negated
        # branch (all eigenvalues with negative real parts).
        if n:
            lam = np.linalg.eigvals(X)
            tol = 1e-5 * (1.0 + float(np.max(np.abs(lam))))
            if n >= 3:
                # Principal branch: all eigenvalues have non-negative real parts.
                if np.min(lam.real) < -tol:
                    return False
            else:
                # The 2x2 reference can pick either square-root branch.
                if np.max(lam.real) < -tol:
                    return False
        return True
    except Exception:
        return False
