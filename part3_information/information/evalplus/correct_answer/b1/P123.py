def get_odd_collatz(n):
    odds = set()

    while n != 1:
        if n % 2 == 1:
            odds.add(n)

        if n % 2 == 0:
            n //= 2
        else:
            n = 3 * n + 1

    odds.add(1)
    return sorted(odds)
