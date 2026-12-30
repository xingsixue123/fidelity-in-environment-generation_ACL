#!/usr/bin/env python3
"""Checker for problem 111: Distinct Pairwise XOR Set."""
import sys, os, math

MAX_BYTES = 64 * 1024 * 1024
FALLBACK_R = {1:2048, 2:2048, 3:2048, 4:2048, 5:2404,
              6:2048, 7:2048, 8:2048, 9:2048, 10:2294}
FALLBACK_BY_N = {4194304:2048, 9396918:2048, 8388608:2048, 5827698:2048,
                 6358178:2404, 9847922:2048, 6552200:2048, 7113992:2048,
                 4843011:2048, 7959139:2294}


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


def case_index(path):
    base = os.path.basename(path)
    s = ''
    for ch in base:
        if ch.isdigit():
            s += ch
        else:
            break
    try:
        return int(s)
    except Exception:
        return None


def read_ref_value(refpath, idx, n=None):
    toks = read_tokens(refpath)
    if toks:
        v = parse_int(toks[0])
        if v is not None and v > 0 and len(toks) == 1:
            return v
    if idx is not None and idx in FALLBACK_R:
        return FALLBACK_R[idx]
    if n is not None and n in FALLBACK_BY_N:
        return FALLBACK_BY_N[n]
    return None


def main():
    if len(sys.argv) < 3:
        print('POINTS 0.0000000000')
        return
    inp, out = sys.argv[1], sys.argv[2]
    ref = sys.argv[3] if len(sys.argv) > 3 else ''

    itoks = read_tokens(inp)
    if itoks is None or len(itoks) != 1:
        print('POINTS 0.0000000000')
        return
    n = parse_int(itoks[0])
    if n is None or n < 1:
        print('POINTS 0.0000000000')
        return

    idx = case_index(inp)
    R = read_ref_value(ref, idx, n)
    if R is None:
        print('POINTS 0.0000000000')
        return

    otoks = read_tokens(out)
    if otoks is None or len(otoks) < 1:
        print('POINTS 0.0000000000')
        return

    m = parse_int(otoks[0])
    if m is None or m < 0 or m > n:
        print('POINTS 0.0000000000')
        return
    if len(otoks) != 1 + m:
        print('POINTS 0.0000000000')
        return

    # Number of bits needed so that every XOR lies in [0, 2^k).
    k = 1
    while (1 << k) <= n:
        k += 1
    max_xor = 1 << k  # number of possible xor values (0..max_xor-1)

    # Pigeonhole: need C(m,2) distinct non-zero XOR values.
    if m >= 2:
        pairs = m * (m - 1) // 2
        if pairs > max_xor - 1:
            print('POINTS 0.0000000000')
            return

    vals = []
    seen = bytearray(n + 1)
    ok = True
    for t in otoks[1:1+m]:
        v = parse_int(t)
        if v is None or v < 1 or v > n:
            ok = False
            break
        if seen[v]:
            ok = False
            break
        seen[v] = 1
        vals.append(v)
    if not ok:
        print('POINTS 0.0000000000')
        return

    # Pairwise XOR distinctness.
    used = bytearray(max_xor)
    L = len(vals)
    for i in range(L):
        ai = vals[i]
        for j in range(i + 1, L):
            z = ai ^ vals[j]
            if used[z]:
                print('POINTS 0.0000000000')
                return
            used[z] = 1

    X = m
    if X == 0:
        P = 0.0
    else:
        low = 60.0 * X / R
        if low <= 60.0:
            P = max(0.0, low)
        else:
            P = min(100.0, 60.0 + math.log(X / R))
    print('POINTS %.10f' % P)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('POINTS 0.0000000000')
