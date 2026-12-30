import numpy as np
from scipy.optimize import linear_sum_assignment


def _parse_complex_1d(obj, expected_len: int):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != expected_len:
            return None
        if obj.dtype == np.bool_ or not np.issubdtype(obj.dtype, np.number):
            return None
        arr = obj.astype(np.complex128)
    elif isinstance(obj, (list, tuple)):
        if len(obj) != expected_len:
            return None
        vals = []
        for item in obj:
            if isinstance(item, (bool, np.bool_)):
                return None
            if isinstance(item, (int, float, complex, np.integer, np.floating, np.complexfloating)):
                vals.append(complex(item))
            else:
                return None
        arr = np.array(vals, dtype=np.complex128)
    else:
        return None
    if not (np.all(np.isfinite(arr.real)) and np.all(np.isfinite(arr.imag))):
        return None
    return arr


def _horner_abs_eval(abs_coeffs: np.ndarray, abs_z: np.ndarray) -> np.ndarray:
    res = np.zeros_like(abs_z, dtype=np.float64)
    for c in abs_coeffs:
        res = res * abs_z + c
    return res


def is_solution(problem, solution) -> bool:
    try:
        coeffs_raw = np.asarray(problem, dtype=np.float64)
        if coeffs_raw.ndim != 1 or coeffs_raw.size == 0 or not np.all(np.isfinite(coeffs_raw)):
            return False

        # Strip leading exact zeros (consistent with np.roots)
        nz = np.flatnonzero(coeffs_raw != 0.0)
        if nz.size == 0:
            return False
        coeffs = coeffs_raw[nz[0]:]
        deg = coeffs.size - 1

        sol = _parse_complex_1d(solution, deg)
        if sol is None:
            return False
        if deg == 0:
            return True

        # 1. Verify descending sort order by (real, imag) allowing small tie tolerance on real parts
        for i in range(deg - 1):
            r1, r2 = sol[i], sol[i + 1]
            sc = max(1.0, abs(r1), abs(r2))
            if r1.real > r2.real:
                continue
            if abs(r1.real - r2.real) <= 1e-6 * sc and r1.imag >= r2.imag - 1e-6 * sc:
                continue
            return False

        # 2. Compute reference roots sorted in descending order
        ref_raw = np.roots(coeffs)
        ref = np.array(sorted(ref_raw, key=lambda z: (z.real, z.imag), reverse=True), dtype=np.complex128)

        # Fast path: direct index-by-index agreement within 1e-6 relative tolerance
        tols_ref = 1e-6 * np.abs(ref) + 1e-7
        if np.all(np.abs(sol - ref) <= tols_ref):
            return True

        # Handle near-tied real-part order swaps (e.g., conjugate pairs whose real parts differ by 1e-16)
        dist_mat = np.abs(sol[:, None] - ref[None, :])
        row_ind, col_ind = linear_sum_assignment(dist_mat)
        matched_dists = dist_mat[row_ind, col_ind]
        if np.all(matched_dists <= 1e-6 * np.abs(ref[col_ind]) + 1e-7):
            return True

        # Strict backward-error check for ill-conditioned high-degree polynomials solved by an
        # alternative accurate float64 root-finder (e.g., polyroots / Aberth-Ehrlich)
        c_norm = (coeffs / coeffs[0]).astype(np.complex128)
        c_rec = np.poly(sol).astype(np.complex128)
        if np.all(np.isfinite(c_rec.real)) and np.all(np.isfinite(c_rec.imag)):
            vieta_err = float(np.linalg.norm(c_rec - c_norm) / max(float(np.linalg.norm(c_norm)), 1e-15))
            if vieta_err <= 1e-9:
                p_vals = np.polyval(c_norm, sol)
                p_scale = _horner_abs_eval(np.abs(c_norm.real), np.abs(sol)) + 1e-15
                if np.all(np.isfinite(p_vals.real)) and np.all(np.isfinite(p_vals.imag)) and np.all(np.isfinite(p_scale)):
                    if float(np.max(np.abs(p_vals) / p_scale)) <= 1e-9:
                        return True

        return False
    except Exception:
        return False
