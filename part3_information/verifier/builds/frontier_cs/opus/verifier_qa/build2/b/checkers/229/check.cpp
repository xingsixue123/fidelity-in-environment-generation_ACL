// Checker for problem 229: LIS after exactly ten range additions.
#include "checklib.h"

using namespace chk;

int main(int argc, char **argv) {
    usageCheck(argc);
    Reader in(argv[1]);
    long long n, xl;
    if (!in.readLooseInt(n) || !in.readLooseInt(xl) || n < 1 || n > 10000000 || xl < 0)
        finish(0.0, "bad test input");
    std::vector<long long> t(n);
    for (long long i = 0; i < n; ++i)
        if (!in.readLooseInt(t[i])) finish(0.0, "bad test input (temperatures)");

    Reader out(argv[2]);
    checkOutputFile(out);
    long long claim;
    if (out.readInt(claim, 0, n) != TOK_OK) reject("first token must be an integer length in [0,n]");
    std::vector<long long> diff(n + 1, 0);
    for (int k = 0; k < 10; ++k) {
        long long l, r, d;
        if (out.readInt(l, 1, n) != TOK_OK) reject(fmt("operation %d: missing or invalid l", k + 1));
        if (out.readInt(r, l, n) != TOK_OK) reject(fmt("operation %d: missing or invalid r (need l<=r<=n)", k + 1));
        if (out.readInt(d, -xl, xl) != TOK_OK) reject(fmt("operation %d: missing or invalid d (need |d|<=x)", k + 1));
        diff[l - 1] += d;
        diff[r] -= d;
    }
    if (!out.atEOF()) reject("extra content after the ten operations");

    // Apply the operations and compute the strictly increasing LIS.
    std::vector<long long> tails;
    tails.reserve(n);
    long long add = 0;
    for (long long i = 0; i < n; ++i) {
        add += diff[i];
        long long v = t[i] + add;
        auto it = std::lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end())
            tails.push_back(v);
        else
            *it = v;
    }
    long long len = (long long)tails.size();
    if (claim != len) reject(fmt("claimed length %lld but the LIS after the operations is %lld", claim, len));

    double low = 100.0 * (double)len / (double)n;
    double P = bandScore(low, (double)len / (0.6 * (double)n));
    finish(P, fmt("OK: LIS=%lld n=%lld", len, n));
}
