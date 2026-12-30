// Checker for problem 229: LIS after at most 10 range additions.
// usage: check <input> <output> <ref(unused)>
#include "tok.h"
#include <algorithm>

static void finish(double p, const char* msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    if (msg && *msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", p);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    TokReader in;
    if (!in.load(argv[1], 64u << 20)) finish(0, "cannot read input");
    long long n, x;
    if (!in.nextInt(n) || !in.nextInt(x) || n < 1 || n > 1000000 || x < 0) finish(0, "bad input");
    std::vector<long long> t(n);
    for (long long i = 0; i < n; i++)
        if (!in.nextInt(t[i])) finish(0, "bad input array");

    TokReader out;
    if (!out.load(argv[2], 16u << 20)) finish(0, "cannot read output / too big");
    long long claimed;
    if (!out.nextInt(claimed)) finish(0, "bad first token (claimed LIS)");

    // up to 10 operations "l r d"; fewer lines are accepted (equivalent to padding with d=0)
    std::vector<long long> diff(n + 2, 0);
    int ops = 0;
    while (!out.atEnd()) {
        long long l, r, d;
        if (!out.nextInt(l) || !out.nextInt(r) || !out.nextInt(d)) finish(0, "malformed operation line");
        if (ops >= 10) finish(0, "more than 10 operations");
        if (l < 1 || r > n || l > r) finish(0, "bad interval");
        if (d < -x || d > x) finish(0, "|d| > x");
        diff[l] += d;
        diff[r + 1] -= d;
        ops++;
    }
    // apply
    long long cur = 0;
    std::vector<long long> tails;
    tails.reserve(n);
    for (long long i = 1; i <= n; i++) {
        cur += diff[i];
        long long v = t[i - 1] + cur;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);  // strictly increasing
        if (it == tails.end()) tails.push_back(v); else *it = v;
    }
    long long len = (long long)tails.size();
    if (claimed != len) {
        char msg[200];
        snprintf(msg, sizeof msg, "claimed LIS %lld != actual %lld", claimed, len);
        finish(0, msg);
    }
    double P;
    if (10 * len <= 6 * n) P = 100.0 * (double)len / (double)n;
    else P = 60.0 + std::log((double)len / (0.6 * (double)n));
    if (P > 100) P = 100;
    char msg[200];
    snprintf(msg, sizeof msg, "LIS=%lld n=%lld ops=%d", len, n, ops);
    finish(P, msg);
}
