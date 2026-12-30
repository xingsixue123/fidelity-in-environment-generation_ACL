// Checker for 213 "Sequence Shift": sort a permutation with cyclic shifts of windows of one fixed length x.
#include "ck.h"

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    // ---- input ----
    long long n;
    vector<int> a;
    {
        string in;
        if (!readFile(argv[1], in, 1 << 26)) fail("cannot read input");
        Tok t(in);
        if (!t.nextInt(n) || n < 1) fail("bad input");
        a.resize(n);
        for (auto& v : a) { long long x; if (!t.nextInt(x)) fail("bad input"); v = (int)x; }
    }
    // ---- contestant output ----
    string out;
    if (!readFile(argv[2], out, 64u << 20)) fail("output unreadable or too large");
    Tok t(out);
    long long x, m;
    if (!t.nextInt(x) || !t.nextInt(m)) fail("missing x or m");
    if (x < 1 || x > n) fail("x out of range");
    if (m < 0 || m > 230 * n) fail("operation count out of range");
    vector<int> b = a;
    for (long long i = 0; i < m; i++) {
        long long l, r, d;
        if (!t.nextInt(l) || !t.nextInt(r) || !t.nextInt(d)) fail("truncated operation list");
        if (l < 1 || r > n || l > r || r - l + 1 != x) fail("bad segment");
        if (d != 0 && d != 1) fail("bad direction");
        if (d == 0) rotate(b.begin() + (l - 1), b.begin() + l, b.begin() + r);        // left: first element goes to the end
        else        rotate(b.begin() + (l - 1), b.begin() + (r - 1), b.begin() + r);  // right: last element goes to the front
    }
    if (!t.atEnd()) fail("trailing garbage after operations");
    for (long long i = 0; i < n; i++) if (b[i] != i + 1) fail("sequence not sorted");
    double T = (double)m, N = (double)n, P;
    if (m == 0) P = 100;
    else {
        double Pl = 60.0 * max(0.0, (230.0 * N - T) / (207.0 * N));
        if (Pl <= 60.0) P = Pl;
        else P = min(100.0, 60.0 + log((23.0 * N) / T));
    }
    char msg[100]; snprintf(msg, sizeof msg, "ok T=%lld n=%lld", m, n);
    emit(P, msg);
}
