import sys
from array import array
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import *


MASK = (1 << 64)-1


def mix(x):
    x = (x + 0x9e3779b97f4a7c15) & MASK
    x = ((x ^ (x >> 30))*0xbf58476d1ce4e5b9) & MASK
    x = ((x ^ (x >> 27))*0x94d049bb133111eb) & MASK
    return x ^ (x >> 31)


def check(inp, out, ref):
    a = Reader(tokens(inp))
    n, q = a.int(), a.int()
    perm = [a.int(1, n) for _ in range(n)]
    reqs = [(a.int(1, n), a.int(1, n)) for _ in range(q)]
    a.end()
    h1 = [mix(v) for v in range(n+1)]
    h2 = [mix(v+0x123abc456789def) for v in range(n+1)]
    prefix1 = [0]
    prefix2 = [0]
    for v in perm:
        prefix1.append(prefix1[-1] ^ h1[v])
        prefix2.append(prefix2[-1] ^ h2[v])
    lo = array('H', [0]) + array('H', perm)
    hi = array('H', [0]) + array('H', perm)
    sizes = array('H', [0]) + array('H', [1])*n
    hash1 = array('Q', [0]) + array('Q', (h1[v] for v in perm))
    hash2 = array('Q', [0]) + array('Q', (h2[v] for v in perm))
    with open(out, 'rb') as f:
        line = f.readline(100)
        parts = line.split()
        if len(parts) != 1:
            raise Invalid()
        count = integer(parts[0].decode('ascii'))
        if count < n or count > 2_200_000:
            raise Invalid()
        for i in range(n+1, count+1):
            parts = f.readline(100).split()
            if len(parts) != 2:
                raise Invalid()
            u, v = (integer(z.decode('ascii')) for z in parts)
            if not (1 <= u < i and 1 <= v < i and hi[u] < lo[v]):
                raise Invalid()
            lo.append(lo[u]); hi.append(hi[v])
            sizes.append(sizes[u] + sizes[v])
            hash1.append(hash1[u] ^ hash1[v])
            hash2.append(hash2[u] ^ hash2[v])
        ids = []
        answer_bytes = 0
        while len(ids) <= q:
            line = f.readline(8_000_000)
            if not line:
                break
            answer_bytes += len(line)
            if answer_bytes > 2_000_000:
                raise Invalid()
            parts = line.split()
            if len(ids)+len(parts) > q:
                raise Invalid()
            ids.extend(integer(z.decode('ascii')) for z in parts)
        if len(ids) != q:
            raise Invalid()
        extra = f.read(1_000_001)
        if len(extra) > 1_000_000 or extra.strip():
            raise Invalid()
    for (l, r), idx in zip(reqs, ids):
        if not (1 <= l <= r <= n and 1 <= idx <= count):
            raise Invalid()
        if sizes[idx] != r-l+1 or hash1[idx] != (prefix1[r] ^ prefix1[l-1]) or hash2[idx] != (prefix2[r] ^ prefix2[l-1]):
            raise Invalid()
    return min_score(count, 880000, 100*(1-count/2200000))


run(check)
