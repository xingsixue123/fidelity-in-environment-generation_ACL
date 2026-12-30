#!/usr/bin/env python3
"""Checker for problem 207: Efficient Sorting."""
import sys, os, math
from array import array

MAX_BYTES = 64 * 1024 * 1024
BVAL = 3.3e15
HVAL = 1e13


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
    N = parse_int(itoks[0])
    if N is None or N < 1 or N > 200000:
        print('POINTS 0.0000000000')
        return
    pos = 1
    if len(itoks) < pos + N + 1:
        print('POINTS 0.0000000000')
        return
    S0 = array('i', [0]) * N
    for i in range(N):
        v = parse_int(itoks[pos + i])
        if v is None:
            print('POINTS 0.0000000000')
            return
        S0[i] = v
    pos += N
    M = parse_int(itoks[pos]); pos += 1
    if M is None or M < 0:
        print('POINTS 0.0000000000')
        return
    if len(itoks) < pos + 2 * M:
        print('POINTS 0.0000000000')
        return
    xs = array('i', [0]) * M
    ys = array('i', [0]) * M
    for j in range(M):
        a = parse_int(itoks[pos + 2 * j])
        b = parse_int(itoks[pos + 2 * j + 1])
        if a is None or b is None:
            print('POINTS 0.0000000000')
            return
        xs[j] = a; ys[j] = b
    del itoks

    otoks = read_tokens(out)
    if otoks is None or len(otoks) < 1:
        print('POINTS 0.0000000000')
        return
    Rrounds = parse_int(otoks[0])
    if Rrounds is None or Rrounds < 0 or Rrounds > M:
        print('POINTS 0.0000000000')
        return
    if len(otoks) != 1 + 2 * Rrounds + 1:
        print('POINTS 0.0000000000')
        return

    arr = S0[:]
    total_dist = 0
    idx = 1
    for k in range(Rrounds):
        u = parse_int(otoks[idx]); v = parse_int(otoks[idx + 1]); idx += 2
        if u is None or v is None or u < 0 or u >= N or v < 0 or v >= N:
            print('POINTS 0.0000000000')
            return
        # Jerry's move, then contestant's move.
        ja = xs[k]; jb = ys[k]
        if 0 <= ja < N and 0 <= jb < N:
            arr[ja], arr[jb] = arr[jb], arr[ja]
        arr[u], arr[v] = arr[v], arr[u]
        total_dist += abs(u - v)

    Vtok = parse_int(otoks[idx])
    if Vtok is None:
        print('POINTS 0.0000000000')
        return
    Vtrue = Rrounds * total_dist
    if Vtok != Vtrue:
        print('POINTS 0.0000000000')
        return

    for i in range(N):
        if arr[i] != i:
            print('POINTS 0.0000000000')
            return

    V = Vtok
    if V == 0:
        P = 100.0
    else:
        low = 60.0 * max(0.0, (BVAL - V) / (BVAL - HVAL))
        if low <= 60.0:
            P = low
        else:
            P = min(100.0, 60.0 + math.log(HVAL / V))
    print('POINTS %.10f' % P)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('POINTS 0.0000000000')
