// Problem 229: LIS after 10 range additions. Usage: check <input> <output> <ref>
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    int n; long long x;
    vector<long long> t;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%d %lld", &n, &x) != 2) finish(0, "bad input file");
        t.resize(n);
        for (int i = 0; i < n; ++i) if (fscanf(f, "%lld", &t[i]) != 1) finish(0, "bad input file");
        fclose(f);
    }
    Buf ob = readFile(argv[2], 16u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view tok;
    long long claimed;
    if (!tk.next(tok) || !parseInt(tok, claimed)) fail("first line is not an integer");
    vector<long long> diff(n + 2, 0);
    for (int k = 0; k < 10; ++k) {
        long long l, r, d;
        if (!tk.next(tok) || !parseInt(tok, l)) fail("operation line: bad l");
        if (!tk.next(tok) || !parseInt(tok, r)) fail("operation line: bad r");
        if (!tk.next(tok) || !parseInt(tok, d)) fail("operation line: bad d");
        if (l < 1 || r > n || l > r) fail("interval out of range");
        if (d < -x || d > x) fail("|d| exceeds x");
        diff[l] += d;
        diff[r + 1] -= d;
    }
    if (!tk.atEnd()) fail("extra tokens after the 10 operations");
    // modified array, LIS (strict)
    vector<long long> tails;
    tails.reserve(n);
    long long run = 0;
    for (int i = 1; i <= n; ++i) {
        run += diff[i];
        long long v = t[i - 1] + run;
        auto it = lower_bound(tails.begin(), tails.end(), v);   // strictly increasing
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    long long len = tails.size();
    if (claimed != len) {
        char m[200];
        snprintf(m, sizeof m, "claimed LIS %lld differs from actual LIS %lld", claimed, len);
        fail(m);
    }
    double Pl = 100.0 * (double)len / (double)n;
    double P;
    if (Pl <= 60.0) P = max(0.0, Pl);
    else P = min(100.0, 60.0 + log((double)len / (0.6 * n)));
    char msg[200];
    snprintf(msg, sizeof msg, "valid: LIS=%lld n=%d", len, n);
    finish(P, msg);
}
