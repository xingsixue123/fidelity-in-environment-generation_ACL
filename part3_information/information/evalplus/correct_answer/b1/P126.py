def is_sorted(lst):
    counts = {}
    previous = None

    for number in lst:
        if previous is not None and number < previous:
            return False

        counts[number] = counts.get(number, 0) + 1
        if counts[number] > 2:
            return False

        previous = number

    return True
