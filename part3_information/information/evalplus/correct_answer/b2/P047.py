def median(l: list):
    if not l:
        raise ValueError("median() arg is an empty sequence")
    sorted_l = sorted(l)
    n = len(sorted_l)
    mid = n // 2
    if n % 2 == 1:
        return sorted_l[mid]
    return (sorted_l[mid - 1] + sorted_l[mid]) / 2
