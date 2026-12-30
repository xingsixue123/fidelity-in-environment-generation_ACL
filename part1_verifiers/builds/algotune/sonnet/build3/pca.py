"""Validator for pca.

solution = array V of shape (n_components, n_features) (ndarray or nested list). Accepted iff
  * V is real, finite, and has orthonormal rows (max |V V^T - I| <= 1e-8);
  * the variance captured by the row space of V, ||(X - mean) Q||_F^2 with Q an orthonormal basis of span(V) (so that
    slightly non-orthonormal rows cannot inflate the score), is within 1e-11 (relative) of the maximum possible
    value, the sum of the n_components largest eigenvalues of the centred Gram matrix.
Any orthonormal basis of an optimal subspace is accepted (row order / signs / rotations inside the subspace are free;
the reference's own gap is ~1e-15). In the generated data the weakest kept component carries only ~1e-8 of the total
variance, so a loose tolerance would not notice a missing/wrong weakest component (e.g. skipped centering, float32
(gap ~1e-8), randomized SVD without power iterations (gap ~3e-10)); 1e-11 rejects those.
"""
import numpy as np


def is_solution(problem, solution):
    try:
        X = np.asarray(problem["X"], dtype=float)
        r = problem["n_components"]
        if isinstance(r, (bool, np.bool_)) or int(r) != r:
            return False
        r = int(r)
        if X.ndim != 2 or r < 1 or r > min(X.shape) or not np.all(np.isfinite(X)):
            return False
        m, f = X.shape
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        V = np.asarray(solution)
        if V.dtype.kind == "c":
            if np.any(V.imag != 0):
                return False
            V = V.real
        if V.dtype == object or V.dtype.kind not in "fiu":
            return False
        V = V.astype(float)
        if V.shape != (r, f) or not np.all(np.isfinite(V)):
            return False
        if np.max(np.abs(V @ V.T - np.eye(r))) > 1e-8:
            return False
        Xc = X - X.mean(axis=0)
        G = Xc @ Xc.T if m < f else Xc.T @ Xc
        ev = np.linalg.eigvalsh(G)
        opt = float(np.sum(ev[-r:]))
        total = float(np.sum(ev[ev > 0])) if np.any(ev > 0) else 0.0
        Q, _ = np.linalg.qr(V.T)  # f x r orthonormal basis of the row space of V
        cap = float(np.sum((Xc @ Q) ** 2))
        return bool(cap >= opt - 1e-11 * max(opt, 0.0) - 1e-13 * total)
    except Exception:
        return False
