import numpy as np

from _validator_utils import finite_array, numeric_array


def is_solution(problem, solution) -> bool:
    try:
        coefficients = finite_array(problem)
        if coefficients is None or coefficients.ndim != 1 or coefficients.size < 2:
            return False
        roots = numeric_array(solution, dtype=complex)
        if roots is None or roots.shape != (coefficients.size - 1,) or not np.all(np.isfinite(roots)):
            return False
        residuals = np.abs(np.polyval(coefficients, roots))
        scale = max(1.0, float(np.max(np.abs(coefficients))))
        if np.max(residuals) > 1e-5 * scale:
            return False
        return True
    except Exception:
        return False

