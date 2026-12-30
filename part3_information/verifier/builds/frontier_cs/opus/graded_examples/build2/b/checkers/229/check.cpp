// Checker for problem 229: LIS after ten range additions.
#include "tok.h"
#include <vector>
#include <algorithm>

int main(int argc, char **argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n, x;
    if (!in.readInt(n) || !in.readInt(x) || n < 1 || x < 0) zero("bad input");
    std::vector<long long> t(n + 2, 0);
    for (long long i = 1; i <= n; i++) if (!in.readInt(t[i])) zero("bad input");

    Reader out(argv[2]);
    long long claimed;
    if (!out.readInt(claimed)) zero("cannot read the LIS length");
    std::vector<long long> diff(n + 2, 0);
    for (int op = 0; op < 10; op++) {
        long long l, r, d;
        if (!out.readInt(l) || !out.readInt(r) || !out.readInt(d)) zero("cannot read operation (expected exactly 10 lines l r d)");
        if (l < 1 || r > n || l > r) zero("operation interval invalid");
        if (d < -x || d > x) zero("|d| > x");
        diff[l] += d; diff[r + 1] -= d;
    }
    if (!out.atEof()) zero("extra data after the 10 operations");
    std::vector<long long> tail;   // strictly increasing LIS by patience sorting
    long long run = 0;
    for (long long i = 1; i <= n; i++) {
        run += diff[i];
        long long v = t[i] + run;
        auto it = std::lower_bound(tail.begin(), tail.end(), v);
        if (it == tail.end()) tail.push_back(v); else *it = v;
    }
    long long lis = (long long)tail.size();
    if (claimed != lis) {
        char b[160]; std::snprintf(b, sizeof b, "claimed length %lld differs from the LIS %lld after the operations", claimed, lis); zero(b);
    }
    double len = (double)lis, dn = (double)n;
    double Pl = 100.0 * len / dn, P;
    if (Pl <= 60) P = std::max(0.0, Pl);
    else P = std::min(100.0, 60.0 + std::log(len / (0.6 * dn)));
    char b[160]; std::snprintf(b, sizeof b, "valid: LIS=%lld n=%lld", lis, n);
    finish(P, b);
}
