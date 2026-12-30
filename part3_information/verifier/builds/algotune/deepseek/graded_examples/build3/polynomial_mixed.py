import numpy as np

try:
    from threadpoolctl import threadpool_limits
except Exception:
    threadpool_limits = None


def _to_complex(v):
    if isinstance(v, (complex, float, int, np.number)):
        return complex(v)
    if isinstance(v, str):
        return complex(v)
    raise ValueError("not a number")


def is_solution(problem, solution) -> bool:
    try:
        coeffs = np.asarray(problem, dtype=float).reshape(-1)
        if coeffs.size == 0:
            return False
        if not np.all(np.isfinite(coeffs)) or coeffs[0] == 0:
            return False
        degree = coeffs.size - 1
        if not isinstance(solution, (list, tuple, np.ndarray)):
            return False
        vals = np.asarray(solution)
        if vals.shape != (degree,):
            return False
        roots = np.array([_to_complex(v) for v in vals.reshape(-1)], dtype=complex)
        if not np.all(np.isfinite(roots)):
            return False

        # Descending lexicographic order by (real, imaginary).
        for i in range(degree - 1):
            a, b = roots[i], roots[i + 1]
            if a.real < b.real - 1e-9 * max(1.0, abs(a.real)):
                return False
            if abs(a.real - b.real) <= 1e-9 * max(1.0, abs(a.real)) and a.imag < b.imag - 1e-9:
                return False

        if threadpool_limits is not None:
            with threadpool_limits(limits=1):
                ref = np.roots(coeffs)
        else:
            ref = np.roots(coeffs)
        ref = sorted(ref, key=lambda z: (z.real, z.imag), reverse=True)
        ref = np.asarray(ref, dtype=complex)
        # Match the reference roots in their canonical order.
        diff = np.abs(roots - ref)
        tol = 1e-6 * np.maximum(1.0, np.abs(ref)) + 1e-8
        if np.any(diff > tol):
            return False
        return True
    except Exception:
        return False
