"""Validator for matrix_sqrt (principal square root of a complex matrix).

solution = {'sqrtm': {'X': n x n array of complex numbers}}; entries may be complex/real numbers or strings such as
"1+2j" / "(1-2j)" / "1+2i". Accepted iff
  * X is n x n and finite;
  * ||X X - A||_F <= 1e-9 * ||A||_F (a genuine square root);
  * it is the PRINCIPAL root: all eigenvalues of X have real part >= -1e-8 * max(1, ||X||_2)
    (any other root of a matrix with generic eigenvalues has an eigenvalue in the open left half-plane).
"""
import numpy as np


def _parse_complex_array(x):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype.kind in "fiuc":
        return a.astype(complex)
    if a.dtype.kind in "USO":
        flat = a.ravel()
        out = np.empty(flat.shape, dtype=complex)
        for i, v in enumerate(flat):
            if isinstance(v, (complex, np.complexfloating)):
                out[i] = v
            elif isinstance(v, (bool, np.bool_)) or v is None:
                raise ValueError
            elif isinstance(v, (int, float, np.integer, np.floating)):
                out[i] = complex(v)
            else:
                s = str(v).strip().replace(" ", "").replace("i", "j").replace("I", "j")
                if s.startswith("(") and s.endswith(")"):
                    s = s[1:-1]
                out[i] = complex(s)
        return out.reshape(a.shape)
    raise ValueError


def is_solution(problem, solution):
    try:
        A = np.asarray(problem["matrix"], dtype=complex)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or not isinstance(solution.get("sqrtm"), dict) or "X" not in solution["sqrtm"]:
            return False
        X = _parse_complex_array(solution["sqrtm"]["X"])
        if X.shape != (n, n) or not np.all(np.isfinite(X)):
            return False
        nA = np.linalg.norm(A)
        if np.linalg.norm(X @ X - A) > 1e-9 * max(nA, 1e-300):
            return False
        ev = np.linalg.eigvals(X)
        return bool(np.min(ev.real) >= -1e-8 * max(1.0, float(np.linalg.norm(X, 2))))
    except Exception:
        return False
