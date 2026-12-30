import numpy as np


def _real_array(x):
    """Convert to a finite real float64 ndarray, or return None."""
    try:
        if isinstance(x, (str, bytes, dict)) or x is None:
            return None
        a = np.asarray(x)
        if a.dtype == object or a.dtype.kind not in "biuf":
            if a.dtype.kind == "c":
                if np.all(a.imag == 0):
                    a = a.real
                else:
                    return None
            else:
                return None
        if a.dtype.kind == "b":
            return None
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        A = _real_array(problem)
        if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        w = _real_array(solution[0])
        V = _real_array(solution[1])
        if w is None or V is None:
            return False
        if w.shape != (n,) or V.shape != (n, n):
            return False
        scale = max(1.0, float(np.linalg.norm(A, 2))) if n > 0 else 1.0
        # eigenvalues sorted in descending order
        if n > 1 and np.any(np.diff(w) > 1e-9 * scale):
            return False
        # The description is ambiguous about the layout: the prose says "n eigenvectors"
        # (rows, as in the reference solver), the example shows eigenvectors as columns
        # (numpy eigh layout).  Accept either layout, each interpreted consistently.
        for W in (V, V.T):
            # unit length & orthogonal
            G = W @ W.T
            if np.max(np.abs(G - np.eye(n))) > 1e-7:
                continue
            # A v_i = w_i v_i  (rows of W are the eigenvectors)
            R = A @ W.T - W.T * w[None, :]
            if np.max(np.abs(R)) <= 1e-7 * scale:
                return True
        return False
    except Exception:
        return False
