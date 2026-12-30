import numpy as np


def _as_real(value):
    arr = np.asarray(value)
    if np.iscomplexobj(arr):
        if np.any(np.abs(arr.imag) > 1e-12):
            return None
        arr = arr.real
    return np.asarray(arr, dtype=float)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        eigenvalues, eigenvectors = solution

        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if n == 0:
            return True

        values = _as_real(eigenvalues)
        if values is None or values.ndim != 1 or values.shape[0] != n:
            return False
        if not np.all(np.isfinite(values)):
            return False

        # Descending order (allow only numerical noise).
        scale = max(1.0, float(np.max(np.abs(values))))
        if np.any(values[:-1] < values[1:] - 1e-8 * scale):
            return False

        vectors = _as_real(eigenvectors)
        if vectors is None or vectors.ndim != 2 or vectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(vectors)):
            return False

        # Unit rows.
        norms = np.sqrt(np.sum(vectors * vectors, axis=1))
        if np.any(np.abs(norms - 1.0) > 1e-6):
            return False
        # Orthonormality.
        gram = vectors @ vectors.T
        if np.max(np.abs(gram - np.eye(n))) > 1e-6:
            return False

        # Compare eigenvalues with the reference sorted spectrum.
        try:
            ref_values = np.linalg.eigvalsh(A)[::-1]
        except Exception:
            return False
        if np.any(np.abs(values - ref_values) > 1e-6 + 1e-6 * np.abs(ref_values)):
            return False

        # Residual A v_i = lambda_i v_i, scaled by ||A||_F.
        residual = A @ vectors.T - vectors.T * values.reshape(1, n)
        res_norms = np.sqrt(np.sum(residual * residual, axis=0))
        a_norm = float(np.linalg.norm(A, 'fro'))
        if a_norm <= 1e-14:
            return bool(np.max(res_norms) <= 1e-12)
        if np.max(res_norms) > 1e-6 * a_norm:
            return False

        return True
    except Exception:
        return False
