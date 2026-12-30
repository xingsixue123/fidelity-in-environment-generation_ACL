import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        a = np.asarray(problem, dtype=float)
        if a.ndim != 2 or a.shape[0] != a.shape[1] or a.shape[0] == 0:
            return False
        if not np.all(np.isfinite(a)):
            return False
        scale = max(1.0, float(np.linalg.norm(a, 2)))
        if np.linalg.norm(a - a.T, 2) > 1e-7 * scale:
            return False
        if isinstance(solution, dict):
            return False
        try:
            if len(solution) != 2:
                return False
            ev_raw, vec_raw = solution[0], solution[1]
        except Exception:
            return False
        ev = np.asarray(ev_raw, dtype=float).ravel()
        vec = np.asarray(vec_raw, dtype=float)
        n = a.shape[0]
        if ev.shape != (n,) or vec.shape != (n, n):
            return False
        if not (np.all(np.isfinite(ev)) and np.all(np.isfinite(vec))):
            return False
        if np.any(np.diff(ev) > 1e-8 * scale):
            return False
        expected = np.linalg.eigvalsh(a)[::-1]
        if not np.allclose(ev, expected, rtol=1e-6, atol=1e-7 * scale):
            return False
        gram = vec @ vec.T
        if not np.allclose(gram, np.eye(n), rtol=0.0, atol=1e-6):
            return False
        residual = a @ vec.T - vec.T * ev
        if np.linalg.norm(residual, "fro") > 1e-6 * scale * max(1.0, np.sqrt(n)):
            return False
        return True
    except Exception:
        return False
