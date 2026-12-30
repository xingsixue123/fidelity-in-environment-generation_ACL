#!/usr/bin/env python3
"""Checker for problem 83: Completely multiplicative function."""
import sys, os, math

MAX_BYTES = 64 * 1024 * 1024
R = 7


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
    if itoks is None or len(itoks) != 1:
        print('POINTS 0.0000000000')
        return
    n = parse_int(itoks[0])
    if n is None or n < 1 or n > 1000000:
        print('POINTS 0.0000000000')
        return

    otoks = read_tokens(out)
    if otoks is None or len(otoks) != n:
        print('POINTS 0.0000000000')
        return

    f = [0] * (n + 1)
    for i in range(1, n + 1):
        t = otoks[i - 1]
        if t == b'1':
            f[i] = 1
        elif t == b'-1':
            f[i] = -1
        else:
            print('POINTS 0.0000000000')
            return

    if f[1] != 1:
        print('POINTS 0.0000000000')
        return

    # Smallest prime factor sieve.
    spf = list(range(n + 1))
    if n >= 1:
        spf[0] = 0
    lim = math.isqrt(n)
    for p in range(2, lim + 1):
        if spf[p] == p:
            step = p
            start = p * p
            for m in range(start, n + 1, step):
                if spf[m] == m:
                    spf[m] = p

    # Complete multiplicativity is checked via f(i) = f(spf(i)) * f(i/spf(i)).
    for i in range(2, n + 1):
        p = spf[i]
        if f[i] != f[p] * f[i // p]:
            print('POINTS 0.0000000000')
            return

    pref = 0
    M = 0
    for i in range(1, n + 1):
        pref += f[i]
        if abs(pref) > M:
            M = abs(pref)

    if M == 0:
        P = 100.0
    else:
        low = 60.0 * R / M
        if low <= 60.0:
            P = max(0.0, low)
        else:
            P = min(100.0, 60.0 + math.log(R / M))
    print('POINTS %.10f' % P)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('POINTS 0.0000000000')
