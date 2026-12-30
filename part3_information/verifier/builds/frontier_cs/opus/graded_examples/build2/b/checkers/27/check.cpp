// Checker for problem 27: rectangle-free point set in an n x m grid.
#include "tok.h"
#include <vector>
#include <algorithm>
#include <cstdint>

int main(int argc, char **argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    Reader in(argv[1]);
    long long n, m;
    if (!in.readInt(n) || !in.readInt(m) || n < 1 || m < 1 || n * m > 10000000) zero("bad input");
    Reader out(argv[2]);
    long long k;
    if (!out.readInt(k)) zero("cannot read k");
    if (k < 0 || k > n * m) zero("k out of range [0, n*m]");
    // orient so that `a` is the smaller dimension: we enumerate pairs of indices of the small side
    bool swapRC = n > m;
    long long A = swapRC ? m : n, Bd = swapRC ? n : m;   // A = small side, Bd = large side
    std::vector<uint8_t> used(n * m, 0);
    std::vector<std::vector<int>> byLarge(Bd);           // for each large-side index, list of small-side indices
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!out.readInt(r) || !out.readInt(c)) zero("cannot read point");
        if (r < 1 || r > n || c < 1 || c > m) zero("point outside the grid");
        long long id = (r - 1) * m + (c - 1);
        if (used[id]) zero("duplicate point");
        used[id] = 1;
        long long s = swapRC ? c : r, l = swapRC ? r : c;
        byLarge[l - 1].push_back((int)(s - 1));
    }
    if (!out.atEof()) zero("extra data after the k points");
    // A rectangle exists iff two large-side lines share a pair of small-side indices.
    std::vector<uint8_t> pairSeen((size_t)A * (size_t)A, 0);
    for (long long l = 0; l < Bd; l++) {
        auto &v = byLarge[l];
        for (size_t i = 0; i < v.size(); i++)
            for (size_t j = i + 1; j < v.size(); j++) {
                int a = std::min(v[i], v[j]), b = std::max(v[i], v[j]);
                uint8_t &f = pairSeen[(size_t)a * A + b];
                if (f) zero("four points form an axis-parallel rectangle");
                f = 1;
            }
    }
    double dn = (double)n, dm = (double)m;
    double U = std::floor(std::min(std::min(dn * std::sqrt(dm) + dm, dm * std::sqrt(dn) + dn), dn * dm));
    double a = 0.9 * U, x = (double)k;
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * U)));
    double P;
    if (L <= 60) P = L; else P = std::min(100.0, 60.0 + std::log(x / a));
    char b[160]; std::snprintf(b, sizeof b, "valid: k=%lld U=%.0f", k, U);
    finish(P, b);
}
