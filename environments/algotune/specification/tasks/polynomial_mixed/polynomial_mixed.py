# Task module (the benchmark's reference): instance generator generate_problem(n, random_seed) and reference
# solve(problem). The validator method is_solution has been REMOVED: writing it is your job.
# It imports `from tasklib.base import register_task, Task`; a minimal base is provided in base.py.

from contextlib import nullcontext
import logging
import random
import numpy as np
from tasklib.base import register_task, Task
try:
    from threadpoolctl import threadpool_limits
except Exception:
    threadpool_limits = None

def _single_thread_blas():
    if threadpool_limits is None:
        return nullcontext()
    return threadpool_limits(limits=1)

@register_task('polynomial_mixed')
class PolynomialMixed(Task):

    def __init__(self, **kwargs):
        """
        Initialize the PolynomialMixed Task.

        :param kwargs: Keyword arguments.
        """
        super().__init__(**kwargs)

    def generate_problem(self, n: int, random_seed: int=1) -> list[float]:
        """
        Generate a polynomial problem of degree n with real coefficients.

        The polynomial is constructed so that it has a mix of real and complex roots.
        Since the polynomial has real coefficients, any non-real roots appear in conjugate pairs.
        This method returns a list of polynomial coefficients (real numbers) in descending order,
        representing the polynomial:
            p(x) = a_n * x^n + a_{n-1} * x^{n-1} + ... + a_0.

        :param n: Degree of the polynomial (must be ≥ 1).
        :param random_seed: Seed for reproducibility.
        :raises ValueError: If n < 1.
        :return: A list of polynomial coefficients (real numbers) in descending order.
        """
        logging.debug(f'Starting generate_problem with n={n}, random_seed={random_seed}')
        random.seed(random_seed)
        if n < 1:
            raise ValueError('Polynomial degree must be at least 1.')
        possible_r = [r for r in range(1, n + 1) if (n - r) % 2 == 0]
        r = random.choice(possible_r)
        c = (n - r) // 2
        real_roots = set()
        while len(real_roots) < r:
            candidate = round(random.uniform(-1, 1), 6)
            real_roots.add(candidate)
        real_roots = list(real_roots)
        complex_roots = set()
        while len(complex_roots) < c:
            real_part = round(random.uniform(-1, 1), 6)
            imag_part = round(random.uniform(-1, 1), 6)
            if abs(imag_part) < 1e-06:
                continue
            candidate = complex(real_part, imag_part)
            complex_roots.add(candidate)
        complex_roots = list(complex_roots)
        roots = real_roots + [z for pair in complex_roots for z in (pair, complex(pair.real, -pair.imag))]
        random.shuffle(roots)
        coefficients = np.poly(roots).tolist()
        logging.debug(f'Generated polynomial of degree {n} with coefficients={coefficients}')
        return coefficients

    def solve(self, problem: list[float]) -> list[complex]:
        """
        Solve the polynomial problem by finding all roots of the polynomial.

        The polynomial is given as a list of coefficients [a_n, a_{n-1}, ..., a_0],
        representing p(x) = a_n * x^n + a_{n-1} * x^{n-1} + ... + a_0.
        The coefficients are real numbers.
        This method computes all the roots (which may be real or complex) and returns them
        sorted in descending order by their real parts and, if necessary, by their imaginary parts.

        :param problem: A list of polynomial coefficients (real numbers) in descending order.
        :return: A list of roots (real and complex) sorted in descending order.
        """
        coefficients = problem
        with _single_thread_blas():
            computed_roots = np.roots(coefficients)
        sorted_roots = sorted(computed_roots, key=lambda z: (z.real, z.imag), reverse=True)
        logging.debug(f'Computed roots (descending order): {sorted_roots}')
        return sorted_roots
