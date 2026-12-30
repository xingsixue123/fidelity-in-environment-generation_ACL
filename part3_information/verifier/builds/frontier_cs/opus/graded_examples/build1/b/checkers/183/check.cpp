// Checker for problem 183 "Maximum Independent Set Challenge".
// Usage: check <input> <contestant output> <reference file>
// Reference file: one integer R = stored reference independent-set size.
#include <map>
#include <utility>
#include <vector>

#include "chk.h"
using namespace chk;

static long long fallbackRef(long long n, long long m) {
    // Values recovered from the owner's graded examples, keyed by (N, M).
    static const std::map<std::pair<long long, long long>, long long> t = {
        {{10000, 100000}, 4200}, {{10000, 500000}, 4200}, {{9892, 300000}, 4154},
        {{9892, 500000}, 4154},  {{3423, 379503}, 3000},  {{2185, 455248}, 1830},
        {{1955, 401194}, 1599},  {{8274, 299982}, 3475},  {{8363, 277982}, 3512},
        {{8363, 177982}, 3512}};
    auto it = t.find({n, m});
    return it == t.end() ? -1 : it->second;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 10000000, "N (input)");
    long long m = needInt(in, 0, 100000000, "M (input)");
    std::vector<std::pair<int, int>> e(static_cast<size_t>(m));
    for (long long i = 0; i < m; ++i) {
        e[i].first = static_cast<int>(needInt(in, 1, n, "u (input)"));
        e[i].second = static_cast<int>(needInt(in, 1, n, "v (input)"));
    }

    long long R = -1;
    if (argc >= 4) {
        Reader rf(argv[3]);
        std::string t;
        long long v;
        if (rf.ok() && rf.next(t) && parseInt(t, 1, 1000000000, v)) R = v;
    }
    if (R <= 0) R = fallbackRef(n, m);
    if (R <= 0) R = 1;  // should never happen with the shipped reference files

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    std::vector<char> x(static_cast<size_t>(n) + 1, 0);
    long long K = 0;
    for (long long i = 1; i <= n; ++i) {
        x[i] = static_cast<char>(needInt(out, 0, 1, "x_i"));
        K += x[i];
    }
    needEof(out);
    for (const auto& ed : e)
        if (x[ed.first] && x[ed.second]) {
            char b[128];
            std::snprintf(b, sizeof b, "edge (%d, %d) has both endpoints selected", ed.first,
                          ed.second);
            reject(b);
        }
    double L = 60.0 * static_cast<double>(K) / static_cast<double>(R);
    char msg[128];
    std::snprintf(msg, sizeof msg, "valid: K=%lld, reference R=%lld", K, R);
    finish(bandScore(L, static_cast<double>(K) / static_cast<double>(R)), msg);
}
