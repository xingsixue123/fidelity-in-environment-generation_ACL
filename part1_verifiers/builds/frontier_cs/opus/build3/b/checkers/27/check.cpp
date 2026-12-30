// Checker for problem 27: rectangle-free point set in an n x m grid (maximize k).
#include "checklib.h"
#include <vector>
#include <cmath>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage: check <input> <output> [reference]");
    Reader in; if (!in.open(argv[1], false)) finish(0, "INTERNAL ERROR: cannot open input");
    in.isOutput = false;
    long long n = in.readInt(1, 100000, "n"), m = in.readInt(1, 100000, "m");
    if (n * m > 100000) in.fail("n*m > 100000");

    Reader out; if (!out.open(argv[2], true)) invalid("cannot open contestant output");
    long long k = out.readInt(0, n * m, "k");
    // Occupancy bitmap for distinctness; per-row / per-column lists for the rectangle test.
    std::vector<unsigned char> occ((size_t)(n * m), 0);
    std::vector<int> R(k), C(k);
    for (long long i = 0; i < k; ++i) {
        long long r = out.readInt(1, n, "r_i"), c = out.readInt(1, m, "c_i");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (occ[id]) invalid(fmt("duplicate point (%lld, %lld)", r, c));
        occ[id] = 1;
        R[i] = (int)(r - 1); C[i] = (int)(c - 1);
    }
    out.expectEof();

    // Rectangle test. Let `a` be the smaller dimension (rows if n<=m). For every line of the
    // other dimension, enumerate pairs of `a`-coordinates on it; a pair seen twice is a rectangle.
    // At most C(a,2)+1 pairs are enumerated before a repeat must occur, and a <= 316.
    bool rowsSmall = (n <= m);
    int a = (int)(rowsSmall ? n : m), b = (int)(rowsSmall ? m : n);
    std::vector<std::vector<int>> lines(b);
    for (long long i = 0; i < k; ++i) {
        if (rowsSmall) lines[C[i]].push_back(R[i]); else lines[R[i]].push_back(C[i]);
    }
    std::vector<unsigned char> seen((size_t)a * a, 0);
    for (int L = 0; L < b; ++L) {
        auto& v = lines[L];
        for (size_t x = 0; x < v.size(); ++x)
            for (size_t y = x + 1; y < v.size(); ++y) {
                int p = std::min(v[x], v[y]), q = std::max(v[x], v[y]);
                size_t id = (size_t)p * a + q;
                if (seen[id]) {
                    if (rowsSmall) invalid(fmt("rectangle: rows %d,%d share columns", p + 1, q + 1));
                    else invalid(fmt("rectangle: columns %d,%d share rows", p + 1, q + 1));
                }
                seen[id] = 1;
            }
    }

    double dn = (double)n, dm = (double)m;
    double U = std::floor(std::min({dn * std::sqrt(dm) + dm, dm * std::sqrt(dn) + dn, dn * dm}));
    double x = (double)k;
    double a60 = 0.9 * U;
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * U)));
    double P = (L <= 60.0) ? L : bandScore(L, x / a60);
    finish(P, fmt("OK k=%lld U=%.0f a=0.9U=%.1f", k, U, a60));
}
