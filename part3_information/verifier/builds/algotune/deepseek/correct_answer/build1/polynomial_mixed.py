import numpy as np


def _to_complex(value):
    if isinstance(value, complex):
        return value
    if isinstance(value, str):
        return complex(value.strip())
    if isinstance(value, dict):
        return complex(value.get("real", 0.0), value.get("imag", 0.0))
    if hasattr(value, "item"):
        value = value.item()
    return complex(value)


def _complex_vector(value):
    arr = np.asarray(value)
    if arr.dtype.kind in "fcbiu":
        return arr.astype(complex).ravel()
    out = np.empty(arr.size, dtype=complex)
    flat = arr.reshape(-1)
    for i in range(flat.size):
        out[i] = _to_complex(flat[i])
    return out


def is_solution(problem, solution) -> bool:
    try:
        coeff = np.asarray(problem, dtype=float).ravel()
        if coeff.size < 2 or not np.all(np.isfinite(coeff)) or coeff[0] == 0:
            return False
        roots = _complex_vector(solution)
        degree = coeff.size - 1
        if roots.size != degree:
            return False
        if not (np.all(np.isfinite(roots.real)) and np.all(np.isfinite(roots.imag))):
            return False
        scale = max(1.0, float(np.max(np.abs(roots))))
        for i in range(len(roots) - 1):
            a = roots[i]
            b = roots[i + 1]
            if a.real < b.real - 1e-8 * scale:
                return False
            if abs(a.real - b.real) <= 1e-8 * scale and a.imag < b.imag - 1e-8 * scale:
                return False
        reference = np.roots(coeff)
        used = np.zeros(len(reference), dtype=bool)
        for z in sorted(roots, key=lambda w: (w.real, w.imag), reverse=True):
            found = False
            for j, r in enumerate(reference):
                if used[j]:
                    continue
                if abs(z - r) <= 1e-6 * max(1.0, abs(r)):
                    used[j] = True
                    found = True
                    break
            if not found:
                return False
        return True
    except Exception:
        return False
