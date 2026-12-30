// Checker for problem 27: rectangle-free point set in an n x m grid.
// usage: check <input> <output> <ref>   (ref unused)
#include "chk.h"
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) reject("usage: check in out [ref]");
    std::vector<std::string> in = readAllTokens(argv[1], 4);
    long long n, m;
    if (in.size() < 2 || !Reader::parseInt(in[0], n) || !Reader::parseInt(in[1], m) || n < 1 || m < 1)
        reject("bad input");
    long long nm = n * m;

    Reader out;
    if (!out.open(argv[2])) reject("cannot open output");
    long long k;
    if (!out.readInt(k)) reject("cannot read k");
    if (k < 0 || k > nm) reject("k out of range [0, n*m]");

    std::vector<int> R((size_t)k), C((size_t)k);
    std::vector<char> used((size_t)nm, 0);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!out.readInt(r) || !out.readInt(c)) reject("cannot read point / fewer than k points");
        if (r < 1 || r > n || c < 1 || c > m) reject("point out of grid");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (used[id]) reject("duplicate point");
        used[id] = 1;
        R[(size_t)i] = (int)r;
        C[(size_t)i] = (int)c;
    }
    if (!out.atEOF()) reject("extra data after k points");

    // Rectangle check: let 'small' be the smaller dimension (<= 316).
    // Group points by the other coordinate; within each group, every pair of
    // small-coordinates may occur at most once overall.
    bool rowsSmall = (n <= m);
    long long sdim = rowsSmall ? n : m, bdim = rowsSmall ? m : n;
    std::vector<std::vector<int>> grp((size_t)bdim + 1);
    for (long long i = 0; i < k; i++) {
        int s = rowsSmall ? R[(size_t)i] : C[(size_t)i];
        int b = rowsSmall ? C[(size_t)i] : R[(size_t)i];
        grp[(size_t)b].push_back(s);
    }
    std::vector<char> pairSeen((size_t)(sdim + 1) * (size_t)(sdim + 1), 0);
    for (long long b = 1; b <= bdim; b++) {
        auto& g = grp[(size_t)b];
        for (size_t i = 0; i < g.size(); i++)
            for (size_t j = i + 1; j < g.size(); j++) {
                int p = std::min(g[i], g[j]), q = std::max(g[i], g[j]);
                size_t id = (size_t)p * (size_t)(sdim + 1) + (size_t)q;
                if (pairSeen[id]) reject("four points form an axis-parallel rectangle");
                pairSeen[id] = 1;
            }
    }

    double dn = (double)n, dm = (double)m;
    double U = std::floor(std::min(std::min(dn * std::sqrt(dm) + dm, dm * std::sqrt(dn) + dn), dn * dm));
    double a = 0.9 * U;
    double x = (double)k;
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * U)));
    double pts = (L <= 60.0) ? L : upperMax(x, a);
    char buf[160];
    std::snprintf(buf, sizeof buf, "valid: k=%lld U=%.0f", k, U);
    finish(pts, buf);
}
