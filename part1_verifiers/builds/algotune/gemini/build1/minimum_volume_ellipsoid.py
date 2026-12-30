"""Validator for the minimum_volume_ellipsoid task."""

from __future__ import annotations

import numpy as np


def _contains_bool_or_invalid(obj, max_depth: int = 2) -> bool:
    if isinstance(obj, np.ndarray):
        if obj.dtype == np.bool_ or np.issubdtype(obj.dtype, np.bool_):
            return True
        if obj.dtype == object:
            return any(
                isinstance(x, (bool, np.bool_, str, bytes, dict, set)) or x is None
                for x in obj.flat
            )
        return False
    if isinstance(obj, (list, tuple)):
        if max_depth <= 0:
            return True
        for item in obj:
            if isinstance(item, (list, tuple, np.ndarray)):
                if _contains_bool_or_invalid(item, max_depth - 1):
                    return True
            elif isinstance(item, (bool, np.bool_)) or not isinstance(
                item, (int, float, np.integer, np.floating)
            ):
                return True
        return False
    return True


def _to_real_array(obj, shape: tuple[int, ...]) -> np.ndarray | None:
    if not isinstance(obj, (list, tuple, np.ndarray)):
        return None
    if _contains_bool_or_invalid(obj, max_depth=len(shape)):
        return None
    try:
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.shape != shape:
        return None
    if arr.dtype == object or arr.dtype == np.bool_ or np.issubdtype(arr.dtype, np.bool_):
        return None
    if np.iscomplexobj(arr):
        return None
    if not (np.issubdtype(arr.dtype, np.floating) or np.issubdtype(arr.dtype, np.integer)):
        return None
    try:
        arr = arr.astype(np.float64, copy=False)
    except Exception:
        return None
    if not np.all(np.isfinite(arr)):
        return None
    return arr


def _mvee_dual_bounds(points: np.ndarray, tol: float = 1e-8, max_iter: int = 10000) -> tuple[bool, float, float]:
    """Compute certified [dual_lb, primal_ub] bounds on optimal -log det(X) via Wolfe away-step Khachiyan."""
    n, d = points.shape
    if n < d + 1:
        return False, float("-inf"), float("-inf")

    # Center and scale for numerical conditioning.
    center = np.mean(points, axis=0)
    P0 = points - center
    scale = float(np.max(np.abs(P0)))
    if scale <= 0.0:
        return False, float("-inf"), float("-inf")
    Pn = P0 / scale

    # Verify full affine dimension.
    sv = np.linalg.svd(Pn, compute_uv=False)
    if sv.size < d or sv[-1] <= 1e-12 * max(1.0, float(sv[0])):
        return False, float("-inf"), float("-inf")

    Q = np.hstack([Pn, np.ones((n, 1), dtype=np.float64)])  # (n, d + 1)
    m = d + 1
    u = np.full(n, 1.0 / n, dtype=np.float64)
    M = (Q.T * u) @ Q
    try:
        Minv = np.linalg.inv(M)
    except np.linalg.LinAlgError:
        return False, float("-inf"), float("-inf")

    g = np.einsum("ij,jk,ik->i", Q, Minv, Q)

    for it in range(max_iter):
        j = int(np.argmax(g))
        g_max = float(g[j])
        pos = u > 1e-15
        pos_idx = np.where(pos)[0]
        i_min = int(pos_idx[int(np.argmin(g[pos_idx]))])
        g_min = float(g[i_min])

        eps_plus = (g_max - m) / m
        eps_minus = (m - g_min) / m
        if max(eps_plus, eps_minus) <= tol:
            break

        if eps_plus >= eps_minus:
            denom_step = m * (g_max - 1.0)
            if denom_step <= 0.0:
                break
            alpha = (g_max - m) / denom_step
            alpha = min(max(alpha, 0.0), 1.0 - 1e-15)
            u = (1.0 - alpha) * u
            u[j] += alpha
            v = Minv @ Q[j]
            beta = alpha / (1.0 - alpha)
            denom_sm = 1.0 + beta * g_max
            if abs(denom_sm) < 1e-12:
                M = (Q.T * u) @ Q
                Minv = np.linalg.inv(M)
            else:
                Minv = (Minv - (beta / denom_sm) * np.outer(v, v)) / (1.0 - alpha)
        else:
            alpha_max = u[i_min] / max(1.0 - u[i_min], 1e-15)
            if g_min > 1.0:
                alpha_opt = (m - g_min) / (m * (g_min - 1.0))
                alpha = min(alpha_opt, alpha_max)
            else:
                alpha = alpha_max
            alpha = max(alpha, 0.0)
            u = (1.0 + alpha) * u
            u[i_min] -= alpha
            if u[i_min] < 1e-15:
                u[i_min] = 0.0
            u_sum = float(np.sum(u))
            if u_sum <= 0.0:
                return False, float("-inf"), float("-inf")
            u /= u_sum
            v = Minv @ Q[i_min]
            beta = -alpha / (1.0 + alpha)
            denom_sm = 1.0 + beta * g_min
            if abs(denom_sm) < 1e-12:
                M = (Q.T * u) @ Q
                Minv = np.linalg.inv(M)
            else:
                Minv = (Minv - (beta / denom_sm) * np.outer(v, v)) / (1.0 + alpha)

        if it % 50 == 49:
            M = (Q.T * u) @ Q
            Minv = np.linalg.inv(M)
        g = np.einsum("ij,jk,ik->i", Q, Minv, Q)

    # Final exact recomputation for certified bounds.
    M = (Q.T * u) @ Q
    M = 0.5 * (M + M.T)
    sign, logdet_M = np.linalg.slogdet(M)
    if sign <= 0.0 or not np.isfinite(logdet_M):
        return False, float("-inf"), float("-inf")
    Minv = np.linalg.inv(M)
    g = np.einsum("ij,jk,ik->i", Q, Minv, Q)
    max_g = float(np.max(g))

    shift_obj = d * float(np.log(scale))
    obj_dual = 0.5 * (d * float(np.log(d)) + float(logdet_M)) + shift_obj
    obj_primal = obj_dual + 0.5 * d * float(np.log(max((max_g - 1.0) / d, 1.0)))
    return True, obj_dual, obj_primal


def is_solution(problem, solution) -> bool:
    """Validate Minimum Volume Enclosing Ellipsoid (X, Y) and objective -log det(X)."""
    try:
        if not isinstance(problem, dict) or "points" not in problem:
            return False
        points = np.asarray(problem["points"], dtype=np.float64)
        if points.ndim != 2 or not np.all(np.isfinite(points)):
            return False
        n, d = points.shape
        if n == 0 or d == 0:
            return False

        if not isinstance(solution, dict):
            return False
        if "objective_value" not in solution or "ellipsoid" not in solution:
            return False
        ell = solution["ellipsoid"]
        if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
            return False

        raw_obj = solution["objective_value"]
        if isinstance(raw_obj, (bool, np.bool_)) or not isinstance(
            raw_obj, (int, float, np.integer, np.floating)
        ):
            return False
        reported_obj = float(raw_obj)
        if not np.isfinite(reported_obj):
            return False

        X = _to_real_array(ell["X"], (d, d))
        Y = _to_real_array(ell["Y"], (d,))
        if X is None or Y is None:
            return False

        # 1. X must be symmetric.
        x_scale_fro = max(1.0, float(np.linalg.norm(X, "fro")))
        x_scale_max = max(1.0, float(np.max(np.abs(X))))
        if float(np.linalg.norm(X - X.T, "fro")) > 1e-5 * x_scale_fro:
            return False
        if float(np.max(np.abs(X - X.T))) > 1e-5 * x_scale_max:
            return False

        # 2. X must be strictly positive definite.
        X_sym = 0.5 * (X + X.T)
        eigs = np.linalg.eigvalsh(X_sym)
        if float(np.min(eigs)) <= 1e-12:
            return False

        # 3. Containment: ||X @ a_i + Y||_2 <= 1 for all points a_i.
        transformed_raw = points @ X.T + Y[np.newaxis, :]
        norms_raw = np.linalg.norm(transformed_raw, axis=1)
        transformed_sym = points @ X_sym.T + Y[np.newaxis, :]
        norms_sym = np.linalg.norm(transformed_sym, axis=1)
        max_norm = max(float(np.max(norms_raw)), float(np.max(norms_sym)))
        if max_norm > 1.0 + 1e-4:
            return False

        # 4. Objective consistency: reported_obj == -log det(X).
        sign, logdet = np.linalg.slogdet(X_sym)
        if sign <= 0.0 or not np.isfinite(logdet):
            return False
        actual_obj = -float(logdet)
        obj_tol = 1e-4 * max(1.0, abs(actual_obj))
        if abs(reported_obj - actual_obj) > obj_tol:
            return False

        # 5. Optimal volume check using anti-scaling feasible objective.
        #    If max_norm > 1.0, rescaling X -> X / max_norm restores exact containment
        #    and adds d * log(max_norm) to -log det(X), preventing norm-slack gaming.
        scaled_feasible_obj = actual_obj + d * float(np.log(max(max_norm, 1.0)))

        ok, obj_dual, obj_primal = _mvee_dual_bounds(points)
        if not ok:
            return False

        opt_tol = 1e-3 * max(1.0, abs(obj_primal))
        if scaled_feasible_obj > obj_primal + opt_tol:
            return False
        if scaled_feasible_obj < obj_dual - opt_tol:
            return False

        return True
    except Exception:
        return False
