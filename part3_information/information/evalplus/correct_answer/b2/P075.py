def is_multiply_prime(a):
    """Write a function that returns true if the given number is the multiplication of 3 prime numbers
    and false otherwise.
    Knowing that (a) is less then 100. 
    Example:
    is_multiply_prime(30) == True
    30 = 2 * 3 * 5
    """
    if a < 2:
        return False

    n = a
    prime_factors_count = 0
    divisor = 2

    while divisor * divisor <= n:
        while n % divisor == 0:
            n //= divisor
            prime_factors_count += 1
            if prime_factors_count > 3:
                return False
        divisor += 1

    if n > 1:
        prime_factors_count += 1

    return prime_factors_count == 3
