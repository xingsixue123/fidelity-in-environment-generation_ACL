#!/usr/bin/env python3
"""Checker for problem 229: LIS after ten range additions."""
import sys, os, math
from bisect import bisect_left

MAX_BYTES = 64 * 1024 * 1024


def read_tokens(path, max_tokens=2500000):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, 'rb') as f:
            data = f.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            return None
        toks = []
        i = 0
        n = len(data)
        while i < n:
            while i < n and data[i] <= 32:
                i += 1
            if i >= n:
                break
            j = i
            while j < n and data[j] > 32:
                j += 1
            if len(toks) >= max_tokens:
                return None
            toks.append(data[i:j])
            i = j
        return toks
    except Exception:
        return None


def is_int_token(tok):
    if not tok:
        return False
    i = 0
    if tok[0:1] == b'-':
        i = 1
        if i == len(tok):
            return False
        if tok[i:i+1] == b'0':
            return False
    else:
        if tok[0:1] == b'0':
            return len(tok) == 1
    for c in tok[i:]:
        if c < 48 or c > 57:
            return False
    return True


def parse_int(tok):
    if not is_int_token(tok):
        return None
    try:
        return int(tok)
    except Exception:
        return None


def main():
    if len(sys.argv) < 3:
        print('POINTS 0.0000000000')
        return
    inp, out = sys.argv[1], sys.argv[2]

    itoks = read_tokens(inp)
    if itoks is None or len(itoks) < 2:
        print('POINTS 0.0000000000')
        return
    n = parse_int(itoks[0]); x = parse_int(itoks[1])
    if n is None or x is None or n < 1 or n > 200000 or x < 0:
        print('POINTS 0.0000000000')
        return
    if len(itoks) != 2 + n:
        print('POINTS 0.0000000000')
        return
    t = [0] * n
    for i in range(n):
        v = parse_int(itoks[2 + i])
        if v is None:
            print('POINTS 0.0000000000')
            return
        t[i] = v

    otoks = read_tokens(out)
    if otoks is None or len(otoks) != 1 + 30:
        print('POINTS 0.0000000000')
        return
    claim = parse_int(otoks[0])
    if claim is None:
        print('POINTS 0.0000000000')
        return

    diff = [0] * (n + 1)
    p = 1
    for _ in range(10):
        l = parse_int(otoks[p]); r = parse_int(otoks[p+1]); d = parse_int(otoks[p+2])
        p += 3
        if l is None or r is None or d is None:
            print('POINTS 0.0000000000')
            return
        if l < 1 or r > n or l > r or d < -x or d > x:
            print('POINTS 0.0000000000')
            return
        diff[l-1] += d
        diff[r] -= d

    cur = 0
    tails = []
    for i in range(n):
        cur += diff[i]
        v = t[i] + cur
        j = bisect_left(tails, v)
        if j == len(tails):
            tails.append(v)
        else:
            tails[j] = v
    lis = len(tails)

    if claim != lis:
        print('POINTS 0.0000000000')
        return

    low = 100.0 * lis / n
    if low <= 60.0:
        P = max(0.0, low)
    else:
        P = min(100.0, 60.0 + math.log(lis / (0.6 * n)))
    print('POINTS %.10f' % P)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('POINTS 0.0000000000')
