#!/usr/bin/env python3
"""Checker for problem 183: Maximum Independent Set Challenge."""
import sys, os, math

MAX_BYTES = 64 * 1024 * 1024
FALLBACK_R = {1:4200, 2:4200, 3:4154, 4:4154, 5:3000,
              6:1830, 7:1599, 8:3475, 9:3512, 10:3512}
FALLBACK_BY_N = {10000:4200, 9892:4154, 3423:3000, 2185:1830,
                 1955:1599, 8274:3475, 8363:3512}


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


def read_ref_value(refpath, idx, N=None):
    toks = read_tokens(refpath)
    if toks:
        v = parse_int(toks[0])
        if v is not None and v > 0 and len(toks) == 1:
            return v
    if idx is not None and idx in FALLBACK_R:
        return FALLBACK_R[idx]
    if N is not None and N in FALLBACK_BY_N:
        return FALLBACK_BY_N[N]
    return None


def main():
    if len(sys.argv) < 3:
        print('POINTS 0.0000000000')
        return
    inp, out = sys.argv[1], sys.argv[2]
    ref = sys.argv[3] if len(sys.argv) > 3 else ''

    itoks = read_tokens(inp)
    if itoks is None or len(itoks) < 2:
        print('POINTS 0.0000000000')
        return
    N = parse_int(itoks[0])
    M = parse_int(itoks[1])
    if N is None or M is None or N < 1 or M < 0:
        print('POINTS 0.0000000000')
        return
    if len(itoks) < 2 + 2 * M:
        print('POINTS 0.0000000000')
        return
    eu = [0] * M
    ev = [0] * M
    pos = 2
    bad_input = False
    for i in range(M):
        u = parse_int(itoks[pos]); v = parse_int(itoks[pos + 1]); pos += 2
        if u is None or v is None:
            bad_input = True
            break
        eu[i] = u; ev[i] = v
    if bad_input:
        print('POINTS 0.0000000000')
        return

    idx = case_index(inp)
    R = read_ref_value(ref, idx, N)
    if R is None:
        print('POINTS 0.0000000000')
        return

    otoks = read_tokens(out)
    if otoks is None or len(otoks) != N:
        print('POINTS 0.0000000000')
        return

    sel = bytearray(N + 1)
    K = 0
    for i, t in enumerate(otoks):
        if t == b'0':
            continue
        if t == b'1':
            sel[i + 1] = 1
            K += 1
        else:
            print('POINTS 0.0000000000')
            return

    for i in range(M):
        u = eu[i]; v = ev[i]
        if 1 <= u <= N and 1 <= v <= N and sel[u] and sel[v]:
            print('POINTS 0.0000000000')
            return

    if K == 0:
        P = 0.0
    else:
        low = 60.0 * K / R
        if low <= 60.0:
            P = max(0.0, low)
        else:
            P = min(100.0, 60.0 + math.log(K / R))
    print('POINTS %.10f' % P)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('POINTS 0.0000000000')
