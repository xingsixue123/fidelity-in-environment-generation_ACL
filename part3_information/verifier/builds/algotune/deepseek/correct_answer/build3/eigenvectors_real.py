import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        if not np.allclose(A, A.T, atol=1e-7 * (1.0 + np.max(np.abs(A))), rtol=0.0):
            return False
        n = A.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        vals_raw, vecs_raw = solution
        vals_c = np.asarray(vals_raw, dtype=complex)
        V = np.asarray(vecs_raw)
        if vals_c.ndim != 1 or vals_c.size != n:
            return False
        if V.ndim != 2 or V.shape != (n, n):
            return False
        vals = vals_c.real
        if np.max(np.abs(vals_c.imag)) > 1e-7 * (1.0 + np.max(np.abs(vals))):
            return False
        if not np.all(np.isfinite(vals)):
            return False
        # descending order
        for i in range(n - 1):
            if vals[i] < vals[i + 1] - 1e-6 * (1.0 + abs(vals[i]) + abs(vals[i + 1])):
                return False
        Vc = np.asarray(V, dtype=complex)
        if np.max(np.abs(Vc.imag)) > 1e-7 * (1.0 + np.max(np.abs(Vc.real))):
            return False
        Vr = Vc.real

        normA = float(np.linalg.norm(A, 2)) if n else 0.0
        maxv = float(np.max(np.abs(Vr))) if Vr.size else 0.0
        for vectors in (Vr, Vr.T):
            G = vectors @ vectors.T
            if not np.allclose(G, np.eye(n), atol=1e-5 * (1.0 + maxv * maxv), rtol=0.0):
                continue
            ok = True
            for i in range(n):
                v = vectors[i]
                r = A @ v - vals[i] * v
                if np.linalg.norm(r) > 1e-5 * (1.0 + normA + abs(vals[i])):
                    ok = False
                    break
            if ok:
                return True
        return False
    except Exception:
        return False
