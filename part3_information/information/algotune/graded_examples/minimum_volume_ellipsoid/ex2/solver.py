import numpy as np
import scipy.linalg as sla
import logging


class Solver:
    def solve(self, problem, **kwargs):
        points = np.asarray(problem["points"], dtype=float)
        (n, d) = points.shape

        try:
            result = self._khachiyan(points, d)
            if result is not None:
                return result
        except Exception as e:
            logging.warning(f"Khachiyan failed: {e}")

        return self._cvxpy_fallback(points, d, n)

    def _khachiyan(self, points, d, tol=1e-12, max_iter=20000):
        n = points.shape[0]
        P = points
        lam = np.full(n, 1.0 / n)

        for _ in range(max_iter):
            M = (P * lam[:, None]).T @ P
            try:
                L = np.linalg.cholesky(M)
            except np.linalg.LinAlgError:
                M += 1e-12 * np.eye(d)
                try:
                    L = np.linalg.cholesky(M)
                except np.linalg.LinAlgError:
                    return None
            Minv = sla.cho_solve((L, True), np.eye(d))
            g = np.einsum("ij,jk,ik->i", P, Minv, P)
            j = int(np.argmax(g))
            gmax = g[j]
            if gmax <= d * (1 + tol):
                break
            alpha = (gmax - d) / (d * (gmax - 1.0))
            if alpha <= 0:
                break
            alpha = min(alpha, 1.0)
            lam = (1 - alpha) * lam
            lam[j] += alpha

        M = (P * lam[:, None]).T @ P
        try:
            L = np.linalg.cholesky(M)
        except np.linalg.LinAlgError:
            return None
        # center
        b = lam @ P
        c = sla.cho_solve((L, True), b)
        # A = (d M)^{-1}; X = A^{1/2} = (d M)^{-1/2}
        w, V = np.linalg.eigh(M)
        w = np.maximum(w, 1e-15)
        X = (V / np.sqrt(d * w)) @ V.T
        X = 0.5 * (X + X.T)
        Y = -X @ c
        objective = 0.5 * np.log(np.linalg.det(M)) + 0.5 * d * np.log(d)
        return {
            "objective_value": float(objective),
            "ellipsoid": {"X": X, "Y": Y},
        }

    def _cvxpy_fallback(self, points, d, n):
        import cvxpy as cp

        X = cp.Variable((d, d), symmetric=True)
        Y = cp.Variable((d,))
        constraints = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
        prob = cp.Problem(cp.Minimize(-cp.log_det(X)), constraints)
        try:
            prob.solve(solver=cp.CLARABEL, verbose=False)
        except Exception:
            pass
        if prob.status not in ["optimal", "optimal_inaccurate"] or X.value is None:
            return {
                "objective_value": float("inf"),
                "ellipsoid": {
                    "X": np.nan * np.ones((d, d)),
                    "Y": np.nan * np.ones((d,)),
                },
            }
        return {
            "objective_value": float(prob.value),
            "ellipsoid": {"X": X.value, "Y": Y.value},
        }
