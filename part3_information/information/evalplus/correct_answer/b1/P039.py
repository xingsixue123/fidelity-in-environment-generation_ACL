from math import isqrt


def _is_prime(num: int) -> bool:
    """Return True if num is prime, otherwise False."""
    if num < 2:
        return False

    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small_primes:
        if num % p == 0:
            return num == p

    # Miller-Rabin primality test
    d = num - 1
    s = 0
    while d % 2 == 0:
        s += 1
        d //= 2

    if num < 2**64:
        bases = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)
    else:
        bases = small_primes + (41, 43, 47, 53, 59, 61, 67, 71)

    for a in bases:
        if a % num == 0:
            continue

        x = pow(a, d, num)
        if x == 1 or x == num - 1:
            continue

        for _ in range(s - 1):
            x = pow(x, 2, num)
            if x == num - 1:
                break
        else:
            return False

    return True


def prime_fib(n: int):
    """
    prime_fib returns n-th number that is a Fibonacci number and it's also prime.
    >>> prime_fib(1)
    2
    >>> prime_fib(2)
    3
    >>> prime_fib(3)
    5
    >>> prime_fib(4)
    13
    >>> prime_fib(5)
    89
    """
    if n < 1:
        raise ValueError("n must be a positive integer")

    count = 0
    a, b = 0, 1

    while True:
        a, b = b, a + b
        if _is_prime(a):
            count += 1
            if count == n:
                return a
