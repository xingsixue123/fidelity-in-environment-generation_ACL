#!/usr/bin/env python3
import sys, math

def fail():
    print("POINTS 0")
    sys.exit(0)

def ints_from(path, max_token=1000):
    with open(path, 'rb') as f:
        tail = b''
        while True:
            data = f.read(1 << 20)
            if not data:
                if tail:
                    if len(tail) > max_token:
                        raise ValueError('long token')
                    for x in tail.split():
                        if len(x) > max_token:
                            raise ValueError('long token')
                        yield int(x)
                break
            data = tail + data
            k = max(data.rfind(b' '), data.rfind(b'\n'), data.rfind(b'\r'), data.rfind(b'\t'))
            if k < 0:
                if len(data) > max_token:
                    raise ValueError('long token')
                tail = data
                continue
            part = data[:k]
            tail = data[k + 1:]
            for x in part.split():
                if len(x) > max_token:
                    raise ValueError('long token')
                yield int(x)

def main():
    if len(sys.argv) < 3:
        fail()
    inp, outp = sys.argv[1], sys.argv[2]
    try:
        it = ints_from(inp)
        n = next(it)
        a = [next(it) for _ in range(n)]
    except Exception:
        fail()
    if n < 1 or n > 1000:
        fail()
    if sorted(a) != list(range(1, n + 1)):
        fail()
    try:
        ito = ints_from(outp)
        x = next(ito)
        m = next(ito)
    except Exception:
        fail()
    if x < 1 or x > n or m < 0 or m > 230 * n:
        fail()
    arr = a[:]
    for _ in range(m):
        try:
            l = next(ito); r = next(ito); d = next(ito)
        except StopIteration:
            fail()
        if l < 1 or r > n or l > r or r - l + 1 != x or d not in (0, 1):
            fail()
        seg = arr[l - 1:r]
        if d == 0:
            seg = seg[1:] + seg[:1]
        else:
            seg = seg[-1:] + seg[:-1]
        arr[l - 1:r] = seg
    if arr != list(range(1, n + 1)):
        fail()
    T = m
    if T == 0:
        print("POINTS 100")
        return
    P_low = 60.0 * max(0.0, (230.0 * n - T) / (207.0 * n))
    if P_low <= 60.0:
        P = max(0.0, P_low)
    else:
        r = (23.0 * n) / T
        P = min(100.0, 60.0 + math.log(r))
    P = max(0.0, min(100.0, P))
    print("POINTS %.10f" % P)

if __name__ == '__main__':
    main()
