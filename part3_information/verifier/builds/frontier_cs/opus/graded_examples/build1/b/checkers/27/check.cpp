// Checker for problem 27 "no axis-parallel rectangle" point placement.
// Usage: check <input> <contestant output> [reference file (unused)]
// The reference level a = 0.9*U is computed from n, m directly.
#include <algorithm>
#include <cmath>
#include <vector>

#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n = needInt(in, 1, 100000, "n (input)");
    long long m = needInt(in, 1, 100000, "m (input)");
    long long nm = n * m;

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open output");
    long long k = needInt(out, 0, nm, "k");
    std::vector<int> rr(static_cast<size_t>(k)), cc(static_cast<size_t>(k));
    std::vector<char> used(static_cast<size_t>(nm), 0);
    for (long long i = 0; i < k; ++i) {
        long long r = needInt(out, 1, n, "r_i");
        long long c = needInt(out, 1, m, "c_i");
        size_t id = static_cast<size_t>((r - 1) * m + (c - 1));
        if (used[id]) {
            char b[128];
            std::snprintf(b, sizeof b, "duplicate point (%lld, %lld)", r, c);
            reject(b);
        }
        used[id] = 1;
        rr[i] = static_cast<int>(r);
        cc[i] = static_cast<int>(c);
    }
    needEof(out);

    // Rectangle test: orient so that the "pair" dimension is the smaller one
    // (<= 316), group points by the larger coordinate, and mark every pair of
    // small coordinates seen in a group.  A pair seen twice is a rectangle.
    // At most C(small,2)+1 pairs are visited before a repeat must occur.
    bool swapDims = n < m;  // groups along the larger dimension
    long long big = swapDims ? m : n, small = swapDims ? n : m;
    std::vector<std::vector<int>> groups(static_cast<size_t>(big) + 1);
    for (long long i = 0; i < k; ++i) {
        int g = swapDims ? cc[i] : rr[i];
        int s = swapDims ? rr[i] : cc[i];
        groups[g].push_back(s);
    }
    std::vector<char> pairSeen(static_cast<size_t>(small * small), 0);
    for (long long g = 1; g <= big; ++g) {
        auto& v = groups[g];
        std::sort(v.begin(), v.end());
        for (size_t i = 0; i < v.size(); ++i)
            for (size_t j = i + 1; j < v.size(); ++j) {
                size_t id = static_cast<size_t>((v[i] - 1) * small + (v[j] - 1));
                if (pairSeen[id]) reject("four chosen points form an axis-parallel rectangle");
                pairSeen[id] = 1;
            }
    }

    double dn = static_cast<double>(n), dm = static_cast<double>(m);
    double U = std::floor(std::min({dn * std::sqrt(dm) + dm, dm * std::sqrt(dn) + dn, dn * dm}));
    double x = static_cast<double>(k);
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * U)));
    double a = 0.9 * U;
    char msg[128];
    std::snprintf(msg, sizeof msg, "valid: K=%lld, U=%.0f", k, U);
    finish(x > 0 ? bandScore(L, x / a) : 0.0, msg);
}
