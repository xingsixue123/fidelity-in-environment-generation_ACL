import numpy as np


def _parse_complex_scalar(val):
    if isinstance(val, (bool, np.bool_)):
        return None
    if isinstance(val, (int, float, complex, np.integer, np.floating, np.complexfloating)):
        z = complex(val)
    elif isinstance(val, str):
        s = val.strip().replace(" ", "")
        if not s:
            return None
        try:
            z = complex(s)
        except ValueError:
            return None
    else:
        return None
    if not (np.isfinite(z.real) and np.isfinite(z.imag)):
        return None
    return z


def _parse_complex_2d(obj, expected_shape=None):
    if isinstance(obj, (dict, str, bytes, set)):
        return None
    if isinstance(obj, np.ndarray):
        if obj.ndim != 2:
            return None
        if expected_shape is not None and obj.shape != expected_shape:
            return None
        if obj.dtype == np.bool_:
            return None
        if np.issubdtype(obj.dtype, np.number):
            arr = obj.astype(np.complex128)
        elif obj.dtype.kind in ("U", "S", "O"):
            nrows, ncols = obj.shape
            arr = np.empty((nrows, ncols), dtype=np.complex128)
            for i in range(nrows):
                for j in range(ncols):
                    z = _parse_complex_scalar(obj[i, j])
                    if z is None:
                        return None
                    arr[i, j] = z
        else:
            return None
    elif isinstance(obj, (list, tuple)):
        nrows = len(obj)
        if expected_shape is not None and nrows != expected_shape[0]:
            return None
        if nrows == 0:
            if expected_shape is not None and expected_shape != (0, 0):
                return None
            return np.empty((0, 0), dtype=np.complex128)
        rows = []
        ncols = None
        for row in obj:
            if isinstance(row, (dict, str, bytes, set)):
                return None
            if isinstance(row, np.ndarray):
                if row.ndim != 1:
                    return None
                row_items = row.tolist()
            elif isinstance(row, (list, tuple)):
                row_items = row
            else:
                return None
            if ncols is None:
                ncols = len(row_items)
                if expected_shape is not None and ncols != expected_shape[1]:
                    return None
            elif len(row_items) != ncols:
                return None
            parsed_row = []
            for item in row_items:
                z = _parse_complex_scalar(item)
                if z is None:
                    return None
                parsed_row.append(z)
            rows.append(parsed_row)
        arr = np.array(rows, dtype=np.complex128).reshape((nrows, ncols))
    else:
        return None

    if not (np.all(np.isfinite(arr.real)) and np.all(np.isfinite(arr.imag))):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        if "matrix" not in problem or "sqrtm" not in solution:
            return False
        sqrtm_dict = solution["sqrtm"]
        if not isinstance(sqrtm_dict, dict) or "X" not in sqrtm_dict:
            return False

        A = _parse_complex_2d(problem["matrix"])
        if A is None or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]

        X = _parse_complex_2d(sqrtm_dict["X"], expected_shape=(n, n))
        if X is None:
            return False

        if n == 0:
            return True

        # 1. Square root equation: X @ X == A
        residual = X @ X - A
        norm_A = float(np.linalg.norm(A, ord="fro"))
        max_A = float(np.max(np.abs(A)))
        if float(np.linalg.norm(residual, ord="fro")) > 1e-5 * norm_A + 1e-9:
            return False
        if float(np.max(np.abs(residual))) > 1e-5 * max_A + 1e-9:
            return False

        # 2. Principal square root condition: all eigenvalues of X have non-negative real parts
        eigvals = np.linalg.eigvals(X)
        scale = max(float(np.max(np.abs(eigvals))), 1.0)
        if np.any(eigvals.real < -1e-6 * scale):
            return False

        return True
    except Exception:
        return False
