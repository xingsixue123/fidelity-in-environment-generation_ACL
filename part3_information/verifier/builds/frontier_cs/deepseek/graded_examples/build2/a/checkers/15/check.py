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

def apply_op(p, x, y):
    n = len(p)
    return p[n - y:] + p[x:n - y] + p[:x]

def main():
    if len(sys.argv) < 3:
        fail()
    inp, outp = sys.argv[1], sys.argv[2]
    try:
        it = ints_from(inp)
        n = next(it)
        p = [next(it) for _ in range(n)]
    except Exception:
        fail()
    if n < 3 or n > 1000 or sorted(p) != list(range(1, n + 1)):
        fail()
    if n >= 4:
        target = list(range(1, n + 1))
    else:
        rev = p[::-1]
        target = p if p <= rev else rev
    try:
        ito = ints_from(outp)
        m = next(ito)
    except Exception:
        fail()
    if m < 0 or m > 4 * n:
        fail()
    cur = p[:]
    for _ in range(m):
        try:
            x = next(ito); y = next(ito)
        except StopIteration:
            fail()
        if x <= 0 or y <= 0 or x + y >= n:
            fail()
        cur = apply_op(cur, x, y)
    if cur != target:
        fail()
    if m == 0:
        print("POINTS 100")
        return
    a = 2.0 * n + 1.0
    L = 60.0 * max(0.0, (4.0 * n - m) / (2.0 * n - 1.0))
    if L <= 60.0:
        P = L
    else:
        P = min(100.0, 60.0 + math.log(a / m))
    P = max(0.0, min(100.0, P))
    print("POINTS %.10f" % P)

if __name__ == '__main__':
    main()
