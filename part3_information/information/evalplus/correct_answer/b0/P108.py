def count_nums(arr):
    def digit_sum(n):
        s = str(abs(n))
        total = -int(s[0]) if n < 0 else int(s[0])
        for c in s[1:]:
            total += int(c)
        return total
    return sum(1 for n in arr if digit_sum(n) > 0)
