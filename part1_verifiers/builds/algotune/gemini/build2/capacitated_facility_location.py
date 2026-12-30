import math
import highspy
import numpy as np


def _is_bool_like(val) -> bool:
    return isinstance(val, (bool, np.bool_))


def _is_real_scalar(val) -> bool:
    if _is_bool_like(val):
        return False
    if isinstance(val, (int, float, np.integer, np.floating)):
        return True
    return False


def _parse_binary_vector(obj, length: int, allow_bool: bool = True, tol: float = 1e-5):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 1 or obj.shape[0] != length:
            return None
        if obj.dtype == np.bool_:
            if not allow_bool:
                return None
            return obj.astype(np.float64), obj.astype(np.float64)
        if not np.issubdtype(obj.dtype, np.number) or np.issubdtype(obj.dtype, np.complexfloating):
            return None
        raw = obj.astype(np.float64)
    elif isinstance(obj, (list, tuple)):
        if len(obj) != length:
            return None
        vals = []
        for item in obj:
            if _is_bool_like(item):
                if not allow_bool:
                    return None
                vals.append(1.0 if bool(item) else 0.0)
            elif _is_real_scalar(item):
                vals.append(float(item))
            else:
                return None
        raw = np.array(vals, dtype=np.float64)
    else:
        return None

    if not np.all(np.isfinite(raw)):
        return None
    if not np.all(np.minimum(np.abs(raw), np.abs(raw - 1.0)) <= tol):
        return None
    rounded = np.rint(raw)
    return raw, rounded


def _parse_binary_matrix(obj, nrows: int, ncols: int, tol: float = 1e-5):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2 or obj.shape != (nrows, ncols):
            return None
        if obj.dtype == np.bool_:
            raw = obj.astype(np.float64)
        elif np.issubdtype(obj.dtype, np.number) and not np.issubdtype(obj.dtype, np.complexfloating):
            raw = obj.astype(np.float64)
        else:
            return None
    elif isinstance(obj, (list, tuple)):
        if len(obj) != nrows:
            return None
        rows = []
        for row in obj:
            if isinstance(row, np.ndarray):
                if row.ndim != 1 or row.shape[0] != ncols:
                    return None
                if row.dtype == np.bool_:
                    rows.append(row.astype(np.float64))
                elif np.issubdtype(row.dtype, np.number) and not np.issubdtype(row.dtype, np.complexfloating):
                    rows.append(row.astype(np.float64))
                else:
                    return None
            elif isinstance(row, (list, tuple)):
                if len(row) != ncols:
                    return None
                rvals = []
                for item in row:
                    if _is_bool_like(item):
                        rvals.append(1.0 if bool(item) else 0.0)
                    elif _is_real_scalar(item):
                        rvals.append(float(item))
                    else:
                        return None
                rows.append(np.array(rvals, dtype=np.float64))
            else:
                return None
        raw = np.array(rows, dtype=np.float64).reshape((nrows, ncols))
    else:
        return None

    if not np.all(np.isfinite(raw)):
        return None
    if not np.all(np.minimum(np.abs(raw), np.abs(raw - 1.0)) <= tol):
        return None
    rounded = np.rint(raw)
    return raw, rounded


def _solve_cflp_optimal(f: np.ndarray, s: np.ndarray, d: np.ndarray, c: np.ndarray):
    nf = f.shape[0]
    nc = d.shape[0]
    if nc == 0:
        return "optimal", float(np.sum(np.minimum(f, 0.0)))
    if nf == 0:
        return "infeasible", float("inf")

    n_vars = nf + nf * nc
    costs = np.concatenate([f, c.ravel()]).astype(np.float64)

    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("mip_rel_gap", 1e-4)

    empty_i = np.array([], dtype=np.int32)
    empty_f = np.array([], dtype=np.float64)
    h.addCols(
        n_vars,
        costs,
        np.zeros(n_vars, dtype=np.float64),
        np.ones(n_vars, dtype=np.float64),
        0,
        empty_i,
        empty_i,
        empty_f,
    )
    h.changeColsIntegrality(
        n_vars,
        np.arange(n_vars, dtype=np.int32),
        np.full(n_vars, highspy.HighsVarType.kInteger),
    )

    row_starts = [0]
    col_idx = []
    vals = []
    rl = []
    ru = []

    # 1. sum_i x_{ij} == 1 for all j
    for j in range(nc):
        for i in range(nf):
            col_idx.append(nf + i * nc + j)
            vals.append(1.0)
        row_starts.append(len(col_idx))
        rl.append(1.0)
        ru.append(1.0)

    # 2. sum_j d_j x_{ij} - s_i y_i <= 0 for all i
    for i in range(nf):
        col_idx.append(i)
        vals.append(-float(s[i]))
        for j in range(nc):
            col_idx.append(nf + i * nc + j)
            vals.append(float(d[j]))
        row_starts.append(len(col_idx))
        rl.append(-highspy.kHighsInf)
        ru.append(0.0)

    # 3. x_{ij} - y_i <= 0 for all i, j
    for i in range(nf):
        for j in range(nc):
            col_idx.append(i)
            vals.append(-1.0)
            col_idx.append(nf + i * nc + j)
            vals.append(1.0)
            row_starts.append(len(col_idx))
            rl.append(-highspy.kHighsInf)
            ru.append(0.0)

    h.addRows(
        len(rl),
        np.array(rl, dtype=np.float64),
        np.array(ru, dtype=np.float64),
        len(col_idx),
        np.array(row_starts[:-1], dtype=np.int32),
        np.array(col_idx, dtype=np.int32),
        np.array(vals, dtype=np.float64),
    )
    h.run()
    status = h.getModelStatus()
    if status == highspy.HighsModelStatus.kOptimal:
        return "optimal", float(h.getObjectiveValue())
    if status in (
        highspy.HighsModelStatus.kInfeasible,
        highspy.HighsModelStatus.kUnboundedOrInfeasible,
    ):
        return "infeasible", float("inf")
    return "error", float("inf")


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        for key in ("fixed_costs", "capacities", "demands", "transportation_costs"):
            if key not in problem:
                return False
        for key in ("objective_value", "facility_status", "assignments"):
            if key not in solution:
                return False

        f = np.asarray(problem["fixed_costs"], dtype=np.float64)
        s = np.asarray(problem["capacities"], dtype=np.float64)
        d = np.asarray(problem["demands"], dtype=np.float64)
        c = np.asarray(problem["transportation_costs"], dtype=np.float64)

        if f.ndim != 1 or s.ndim != 1 or d.ndim != 1:
            return False
        nf = f.shape[0]
        nc = d.shape[0]
        if s.shape[0] != nf:
            return False
        if nc == 0:
            c = c.reshape((nf, 0)) if c.size == 0 else c
        if c.ndim != 2 or c.shape != (nf, nc):
            return False

        reported_obj = solution["objective_value"]
        if not _is_real_scalar(reported_obj):
            return False
        reported_obj = float(reported_obj)
        if math.isnan(reported_obj):
            return False

        parsed_y = _parse_binary_vector(solution["facility_status"], nf, allow_bool=True, tol=1e-5)
        parsed_x = _parse_binary_matrix(solution["assignments"], nf, nc, tol=1e-5)
        if parsed_y is None or parsed_x is None:
            return False
        y_raw, y_bin = parsed_y
        x_raw, x_bin = parsed_x

        if math.isinf(reported_obj):
            if reported_obj < 0:
                return False
            ref_status, _ = _solve_cflp_optimal(f, s, d, c)
            return bool(ref_status == "infeasible")

        # Feasibility checks on both raw and binary-rounded variables
        if nc > 0:
            col_sums_raw = np.sum(x_raw, axis=0)
            col_sums_bin = np.sum(x_bin, axis=0)
            if not np.all(np.abs(col_sums_raw - 1.0) <= 1e-5):
                return False
            if not np.all(col_sums_bin == 1.0):
                return False
            if not np.all(x_raw <= y_raw[:, None] + 1e-5):
                return False
            if not np.all(x_bin <= y_bin[:, None]):
                return False

        cap_tol = 1e-5 * np.maximum(1.0, np.abs(s))
        if nc > 0:
            used_raw = x_raw @ d
            used_bin = x_bin @ d
        else:
            used_raw = np.zeros(nf, dtype=np.float64)
            used_bin = np.zeros(nf, dtype=np.float64)
        if not np.all(used_raw <= s * y_raw + cap_tol):
            return False
        if not np.all(used_bin <= s * y_bin + cap_tol):
            return False

        actual_obj_bin = float(np.dot(f, y_bin) + (np.sum(c * x_bin) if nc > 0 else 0.0))
        actual_obj_raw = float(np.dot(f, y_raw) + (np.sum(c * x_raw) if nc > 0 else 0.0))
        if not math.isclose(reported_obj, actual_obj_bin, rel_tol=1e-5, abs_tol=1e-5):
            return False
        if not math.isclose(reported_obj, actual_obj_raw, rel_tol=1e-5, abs_tol=1e-5):
            return False

        ref_status, ref_obj = _solve_cflp_optimal(f, s, d, c)
        if ref_status != "optimal":
            return False

        opt_tol = 1e-4 * max(1.0, abs(ref_obj)) + 1e-5
        if actual_obj_bin > ref_obj + opt_tol:
            return False

        return True
    except Exception:
        return False
