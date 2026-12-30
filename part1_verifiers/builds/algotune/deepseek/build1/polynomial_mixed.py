import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        coeff = np.asarray(problem, dtype=float).reshape(-1)
        if coeff.size < 2 or not np.all(np.isfinite(coeff)) or abs(coeff[0]) < 1e-300:
            return False
        roots = np.asarray(solution, dtype=complex).reshape(-1)
        degree = coeff.size - 1
        if roots.size != degree or not np.all(np.isfinite(roots)):
            return False

        expected = np.roots(coeff)
        expected = np.asarray(sorted(expected, key=lambda z: (z.real, z.imag), reverse=True))
        order_tol = 1e-12 * max(1.0, float(np.max(np.abs(roots), initial=0.0)))
        for i in range(len(roots) - 1):
            if roots[i].real < roots[i + 1].real - order_tol:
                return False
            if abs(roots[i].real - roots[i + 1].real) <= order_tol and roots[i].imag < roots[i + 1].imag - order_tol:
                return False

        used = np.zeros(degree, dtype=bool)
        for z in roots:
            tol = 1e-6 * max(1.0, abs(z)) + 1e-8
            choices = np.flatnonzero((~used) & (np.abs(expected - z) <= tol))
            if choices.size == 0:
                return False
            used[choices[0]] = True
        return bool(np.all(used))
    except Exception:
        return False
