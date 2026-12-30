#!/usr/bin/env python3
"""Checker for problem 247: transform A into B with pair operations."""
import sys, os, math

MAX_BYTES = 64 * 1024 * 1024

FALLBACK = {
    1: 649, 2: 913, 3: 1074, 4: 1255, 5: 1228,
    6: 1105, 7: 805, 8: 1024, 9: 1104, 10: 982,
    11: 'IMP', 12: 'IMP', 13: 'IMP', 14: 'IMP', 15: 'IMP',
    16: 147, 17: 503, 18: 18, 19: 43, 20: 2944,
}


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


def read_ref(refpath, idx):
    toks = read_tokens(refpath)
    if toks:
        t = toks[0]
        if t.upper() in (b'IMP', b'IMPOSSIBLE'):
            return 'IMP'
        v = parse_int(t)
        if v is not None and v >= 0 and len(toks) == 1:
            return v
    if idx is not None and idx in FALLBACK:
        return FALLBACK[idx]
    return None


def main():
    if len(sys.argv) < 3:
        print('POINTS 0.0000000000')
        return
    inp, out = sys.argv[1], sys.argv[2]
    ref = sys.argv[3] if len(sys.argv) > 3 else ''

    itoks = read_tokens(inp)
    if itoks is None or len(itoks) < 1:
        print('POINTS 0.0000000000')
        return
    N = parse_int(itoks[0])
    if N is None or N < 2 or N > 100:
        print('POINTS 0.0000000000')
        return
    if len(itoks) != 1 + 2 * N:
        print('POINTS 0.0000000000')
        return
    A = [0] * N
    Bv = [0] * N
    for i in range(N):
        a = parse_int(itoks[1 + i])
        b = parse_int(itoks[1 + N + i])
        if a is None or b is None:
            print('POINTS 0.0000000000')
            return
        A[i] = a; Bv[i] = b

    idx = case_index(inp)
    refval = read_ref(ref, idx)
    sum_equal = (sum(A) == sum(Bv))
    impossible = (refval == 'IMP') or (not sum_equal)
    m_std = None if refval == 'IMP' else refval
    if m_std is None and impossible:
        m_std = 0

    otoks = read_tokens(out)
    if otoks is None or len(otoks) < 1:
        print('POINTS 0.0000000000')
        return
    first = otoks[0].lower()
    if first == b'no':
        if len(otoks) != 1:
            print('POINTS 0.0000000000')
            return
        print('POINTS %.10f' % (100.0 if impossible else 0.0))
        return
    if first != b'yes':
        print('POINTS 0.0000000000')
        return

    if impossible:
        # No valid operation sequence exists.
        print('POINTS 0.0000000000')
        return

    if len(otoks) < 2:
        print('POINTS 0.0000000000')
        return
    M = parse_int(otoks[1])
    if M is None or M < 0:
        print('POINTS 0.0000000000')
        return

    if m_std == 0:
        if M == 0 and A == Bv and len(otoks) == 2:
            print('POINTS %.10f' % 100.0)
        else:
            print('POINTS 0.0000000000')
        return

    if M > 2 * m_std:
        print('POINTS 0.0000000000')
        return

    if len(otoks) != 2 + 2 * M:
        print('POINTS 0.0000000000')
        return

    arr = A[:]
    p = 2
    for _ in range(M):
        i = parse_int(otoks[p]); j = parse_int(otoks[p+1]); p += 2
        if i is None or j is None or i < 1 or j > N or i >= j:
            print('POINTS 0.0000000000')
            return
        ii = i - 1; jj = j - 1
        ai = arr[ii]; aj = arr[jj]
        arr[ii] = aj - 1
        arr[jj] = ai + 1

    if arr != Bv:
        print('POINTS 0.0000000000')
        return

    if M == 0:
        P = 100.0
    else:
        low = 60.0 * max(0.0, (2.0 * m_std - M) / m_std)
        if low <= 60.0:
            P = low
        else:
            P = min(100.0, 60.0 + math.log(m_std / M))
    print('POINTS %.10f' % P)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('POINTS 0.0000000000')
