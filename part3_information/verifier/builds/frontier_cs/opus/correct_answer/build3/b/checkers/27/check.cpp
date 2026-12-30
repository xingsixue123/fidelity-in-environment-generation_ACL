// Checker for problem 27 (rectangle-free point set in an n x m grid).
// Usage: check <input> <contestant output> <reference (unused)>
#include "cklib.h"
#include <vector>
using namespace ck;

int main(int argc, char** argv) {
    if (argc < 3) judgeError("usage: check in out [ref]");
    Reader in(argv[1]);
    if (!in.ok()) judgeError("cannot open input");
    long long n = inInt(in, "n"), m = inInt(in, "m");
    if (n < 1 || m < 1 || n * m > 100000) judgeError("bad n/m");

    Reader out(argv[2]);
    if (!out.ok()) reject("cannot open contestant output");
    long long k = needInt(out, 0, n * m, "k");
    // Occupancy grid (distinctness) + per-line lists along the longer dimension.
    std::vector<char> occ(n * m, 0);
    std::vector<std::pair<int,int>> pts;
    pts.reserve(k);
    for (long long i = 0; i < k; ++i) {
        long long r = needInt(out, 1, n, "row r_i");
        long long c = needInt(out, 1, m, "column c_i");
        long long id = (r - 1) * m + (c - 1);
        if (occ[id]) reject("duplicate point (" + std::to_string(r) + "," + std::to_string(c) + ")");
        occ[id] = 1;
        pts.push_back({(int)r - 1, (int)c - 1});
    }
    needEOF(out);

    // Rectangle check: transpose so that a = short side, b = long side.
    // Rectangle exists iff two "long lines" (indexed by b) share two short-side
    // coordinates, i.e. some pair (a1,a2) of short coordinates appears in two lines.
    int A = (int)std::min(n, m), Bd = (int)std::max(n, m);
    bool rowsShort = (n <= m);
    std::vector<std::vector<int>> line(Bd);
    for (auto& p : pts) {
        int a = rowsShort ? p.first : p.second;
        int b = rowsShort ? p.second : p.first;
        line[b].push_back(a);
    }
    std::vector<char> seen((size_t)A * A, 0);   // A <= 316, so A*A <= 100000
    for (int b = 0; b < Bd; ++b) {
        auto& v = line[b];
        std::sort(v.begin(), v.end());
        for (size_t i = 0; i < v.size(); ++i)
            for (size_t j = i + 1; j < v.size(); ++j) {
                size_t key = (size_t)v[i] * A + v[j];
                if (seen[key]) reject("four chosen points form an axis-parallel rectangle");
                seen[key] = 1;
            }
    }

    long double sn = sqrtl((long double)n), sm = sqrtl((long double)m);
    long double u = std::min({(long double)n * sm + m, (long double)m * sn + n, (long double)n * m});
    long long U = (long long)floorl(u);
    double X = (double)k;
    double L = 100.0 * std::min(1.0, std::max(0.0, X / (1.5 * (double)U)));
    double P;
    if (L <= 60.0) P = L;
    else P = upperBand(X / (0.9 * (double)U));
    finish(P, "OK K=" + std::to_string(k) + " U=" + std::to_string(U));
}
