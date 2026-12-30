// Checker for 15: reach the lexicographically smallest permutation reachable in <=4n block-swap operations
// (prefix x and suffix y are exchanged), scored by the number of operations.
// Reachable minimum: for n>=4 every permutation can be sorted within 4n operations (verified by exhaustive BFS for n<=9,
// and by an explicit <=2n+1 construction for larger n), so the target is the identity. For n=3 the only operation is
// (1,1), i.e. reversal, so the target is min(p, reverse(p)).
#include "ck.h"

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    long long n;
    vector<int> p;
    {
        string in;
        if (!readFile(argv[1], in, 1 << 26)) fail("cannot read input");
        Tok t(in);
        if (!t.nextInt(n) || n < 3) fail("bad input");
        p.resize(n);
        for (auto& v : p) { long long x; if (!t.nextInt(x)) fail("bad input"); v = (int)x; }
    }
    vector<int> target(n);
    if (n == 3) {
        vector<int> r(p.rbegin(), p.rend());
        target = min(p, r);
    } else {
        iota(target.begin(), target.end(), 1);
    }
    string out;
    if (!readFile(argv[2], out, 64u << 20)) fail("output unreadable or too large");
    Tok t(out);
    long long m;
    if (!t.nextInt(m)) fail("missing m");
    if (m < 0 || m > 4 * n) fail("operation count out of range");
    vector<int> cur = p, tmp(n);
    for (long long i = 0; i < m; i++) {
        long long x, y;
        if (!t.nextInt(x) || !t.nextInt(y)) fail("truncated operation list");
        if (x <= 0 || y <= 0 || x + y >= n) fail("bad operation");
        // [prefix x | middle | suffix y] -> [suffix | middle | prefix]
        long long z = n - x - y;
        copy(cur.begin() + (n - y), cur.end(), tmp.begin());
        copy(cur.begin() + x, cur.begin() + x + z, tmp.begin() + y);
        copy(cur.begin(), cur.begin() + x, tmp.begin() + y + z);
        cur.swap(tmp);
    }
    if (!t.atEnd()) fail("trailing garbage");
    if (cur != target) fail("final permutation is not the lexicographically smallest reachable one");
    double x = (double)m, N = (double)n, P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (4.0 * N - x) / (2.0 * N - 1.0));
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log((2.0 * N + 1.0) / x));
    }
    char msg[100]; snprintf(msg, sizeof msg, "ok m=%lld n=%lld", m, n);
    emit(P, msg);
}
