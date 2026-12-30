import math
import numbers

import numpy as np


def is_plain_array(value, ndim, finite=False, allow_object=False):
    if not isinstance(value, np.ndarray) or type(value) is not np.ndarray:
        return False
    if value.ndim != ndim:
        return False
    if allow_object:
        return True
    if value.dtype.kind not in "fiu" or value.dtype.kind == "c":
        return False
    if finite and not np.all(np.isfinite(value)):
        return False
    return True


def is_matrix(value, rows=None, cols=None, numeric="real", finite=True):
    if isinstance(value, np.ndarray):
        if type(value) is not np.ndarray:
            return False
        if value.ndim != 2:
            return False
        if numeric == "real":
            if value.dtype.kind not in "fiu":
                return False
            values = value
        elif numeric == "complex":
            if value.dtype.kind not in "cfiu":
                return False
            values = value
        else:
            return False
        if finite and not np.all(np.isfinite(values)):
            return False
    elif isinstance(value, list):
        if rows is not None and len(value) != rows:
            return False
        if cols is not None and any(not isinstance(row, list) or len(row) != cols for row in value):
            return False
        values = []
        for row in value:
            converted = []
            for item in row:
                if numeric == "complex":
                    try:
                        if isinstance(item, bool):
                            return False
                        converted.append(np.complex128(item))
                    except Exception:
                        return False
                else:
                    if isinstance(item, (bool, str, bytes)) or not isinstance(item, numbers.Real):
                        return False
                    try:
                        converted.append(float(item))
                    except Exception:
                        return False
            values.append(converted)
        values = np.asarray(values)
        if numeric == "complex":
            values = values.astype(np.complex128)
        if finite and not np.all(np.isfinite(values)):
            return False
    else:
        return False
    if rows is not None and values.shape[0] != rows:
        return False
    if cols is not None and values.shape[1] != cols:
        return False
    return True


def is_vector(value, size=None, numeric="real", finite=True):
    if isinstance(value, np.ndarray) and type(value) is np.ndarray:
        if value.ndim != 1:
            return False
        if value.dtype.kind not in ("cfiu" if numeric == "complex" else "fiu"):
            return False
        values = value
    elif isinstance(value, list):
        converted = []
        for item in value:
            try:
                if numeric == "real" and (isinstance(item, (bool, str, bytes)) or not isinstance(item, numbers.Real)):
                    return False
                converted.append(np.complex128(item) if numeric == "complex" else float(item))
            except Exception:
                return False
        values = np.asarray(converted)
    else:
        return False
    if numeric == "real" and values.dtype.kind == "c":
        return False
    if numeric == "real":
        values = np.asarray(values, dtype=float)
    if finite and not np.all(np.isfinite(values)):
        return False
    return size is None or values.shape[0] == size


def integral_scalar(value):
    return isinstance(value, numbers.Integral) or (isinstance(value, numbers.Real) and isinstance(value, (int, float, np.integer, np.floating)) and float(value).is_integer())


def integer_index(value, limit=None, allow_integral_float=False):
    if isinstance(value, bool):
        return False
    if isinstance(value, numbers.Integral) or (allow_integral_float and isinstance(value, numbers.Real) and isinstance(value, (int, float, np.integer, np.floating)) and float(value).is_integer()):
        result = int(value)
        if limit is None or 0 <= result < limit:
            return result
    return None


def comparable_close(a, b, rtol=0.0, atol=0.0):
    try:
        return bool(np.allclose(np.asarray(a), np.asarray(b), rtol=rtol, atol=atol, equal_nan=False))
    except Exception:
        return False
