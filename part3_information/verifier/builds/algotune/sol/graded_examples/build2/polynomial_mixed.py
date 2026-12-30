import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coeff = np.asarray(problem, dtype=float)
        roots = np.asarray(solution, dtype=complex)
        if roots.shape != (len(coeff) - 1,) or not np.isfinite(roots).all():
            return False
        ref = sorted(np.roots(coeff), key=lambda z: (z.real, z.imag), reverse=True)
        return bool(np.allclose(roots, ref, rtol=1e-6, atol=1e-6))
    except Exception:
        return False
