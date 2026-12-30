import numpy as np


def _complex_roots(x):
    if x is None or isinstance(x, (str, bytes, dict)):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in "iufc":
        return None
    a = a.astype(np.complex128)
    if a.ndim != 1 or not np.all(np.isfinite(a)):
        return None
    return a


def _backward_error(c, z):
    """Normwise relative mismatch between p(x) = sum c_k x^(n-k) and c_0 * prod (x - z_i) on circles around 0.

    Evaluated on |x| = rho * rmax for a few radii with all quantities scaled to avoid overflow; the error is
    measured relative to sum |c_k| |x|^(n-k) (the size of the polynomial's terms), which is the natural
    backward-error scale for root finders (np.roots is backward stable in this normwise sense only).
    """
    deg = len(c) - 1
    rmax = max(1.0, float(np.max(np.abs(z))))
    npts = max(64, 2 * deg + 2)
    theta = 2.0 * np.pi * (np.arange(npts) + 0.5) / npts
    u = np.exp(1j * theta)
    worst = 0.0
    nzmask = c != 0
    logc = np.full(len(c), -np.inf)
    logc[nzmask] = np.log(np.abs(c[nzmask]))
    powers = np.arange(deg, -1, -1)  # exponent of x for each coefficient
    for f in (1.0, 1.5, 2.0):
        rho = f * rmax
        logrho = np.log(rho)
        lterm = logc + powers * logrho            # log |c_k| rho^power
        lmax = float(np.max(lterm))
        b = np.where(nzmask, np.sign(c) * np.exp(lterm - lmax), 0.0)   # scaled coefficients, |b| <= 1
        pv = np.zeros(npts, dtype=np.complex128)
        for bk in b:                                # Horner in u (|u| = 1) -> values bounded by deg+1
            pv = pv * u + bk
        bv = float(np.sum(np.abs(b)))
        diff = u[:, None] - (z / rho)[None, :]
        mag = np.abs(diff)
        lq = np.log(abs(c[0])) + deg * logrho + np.sum(np.log(np.maximum(mag, 1e-300)), axis=1)
        ph = np.sum(np.angle(diff), axis=1) + (np.pi if c[0] < 0 else 0.0)
        qv = np.exp(lq - lmax + 1j * ph)
        worst = max(worst, float(np.max(np.abs(pv - qv))) / bv)
    return worst


def is_solution(problem, solution) -> bool:
    try:
        coeffs = np.asarray(problem, dtype=np.float64).ravel()
        if not np.all(np.isfinite(coeffs)):
            return False
        # np.roots semantics: leading zeros are stripped; trailing zeros are roots at 0
        nz = np.nonzero(coeffs)[0]
        if len(nz) == 0:
            return False
        c = coeffs[nz[0]:]
        deg = len(c) - 1
        z = _complex_roots(solution)
        if z is None or len(z) != deg:
            return False
        if deg == 0:
            return True
        scale = max(1.0, float(np.max(np.abs(z))))
        # sorted in descending order by real part (up to rounding noise); roots with exactly equal real parts
        # (e.g. complex-conjugate pairs) in descending order of the imaginary part
        re = z.real
        if np.any(np.diff(re) > 1e-9 * scale):
            return False
        tie = np.diff(re) == 0
        if np.any(tie & (np.diff(z.imag) > 1e-12 * scale)):
            return False
        # (1) the reported roots form an (essentially) exact factorisation of the polynomial: this is the
        #     backward-error criterion, which is what any backward-stable root finder guarantees and which
        #     remains meaningful when the polynomial is so ill-conditioned that different (equally good)
        #     solvers return different roots.
        if _backward_error(c, z) <= 1e-9:
            return True
        # (2) agreement with the reference np.roots within a relative error of 1e-6 (matched as multisets)
        try:
            from threadpoolctl import threadpool_limits
            with threadpool_limits(limits=1):
                ref = np.roots(c)
        except Exception:
            ref = np.roots(c)
        if len(ref) != deg:
            return False
        from scipy.optimize import linear_sum_assignment
        Dm = np.abs(z[:, None] - ref[None, :])
        r_i, c_i = linear_sum_assignment(Dm)
        err = Dm[r_i, c_i]
        return bool(np.all(err <= 1e-6 * np.maximum(1.0, np.abs(ref[c_i]))))
    except Exception:
        return False
