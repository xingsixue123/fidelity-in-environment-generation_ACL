import numpy as np


def _close(z, w):
    return abs(z - w) <= 1e-6 * (1.0 + abs(w))


def is_solution(problem, solution) -> bool:
    try:
        coeffs = np.asarray(problem, dtype=float).ravel()
        if coeffs.size < 2 or not np.all(np.isfinite(coeffs)):
            return False
        if abs(coeffs[0]) == 0.0:
            return False
        roots_raw = solution
        if isinstance(roots_raw, np.ndarray):
            roots = np.asarray(roots_raw, dtype=complex).ravel()
        else:
            roots = np.asarray(list(roots_raw), dtype=complex).ravel()
        if roots.size != coeffs.size - 1:
            return False
        if not np.all(np.isfinite(roots.real)) or not np.all(np.isfinite(roots.imag)):
            return False
        ref = np.roots(coeffs)
        ref = ref[np.lexsort((ref.imag, ref.real))][::-1]
        got = roots[np.lexsort((roots.imag, roots.real))][::-1]
        # Multiset comparison (independent of input ordering), within the stated tolerance.
        used = [False] * len(got)
        for zr in ref:
            found = False
            for j, zg in enumerate(got):
                if not used[j] and _close(zg, zr):
                    used[j] = True
                    found = True
                    break
            if not found:
                return False
        # Output must be sorted descending by real part, then imaginary part.
        for i in range(len(roots) - 1):
            a, b = roots[i], roots[i + 1]
            tol = 1e-6 * (1.0 + abs(a) + abs(b))
            if a.real < b.real - tol:
                return False
            if abs(a.real - b.real) <= tol and a.imag < b.imag - tol:
                return False
        return True
    except Exception:
        return False
