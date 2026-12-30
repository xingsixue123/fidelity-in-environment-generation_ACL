// Checker for problem 27: rectangle-free point set in an n x m grid.
#include "common.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) zero("usage: check <in> <out> [ref]");
    long long n, m;
    {
        Reader in(argv[1]);
        if (!in.readInt(n, 1, 100000) || !in.readInt(m, 1, 100000) || n * m > 100000) zero("bad input");
    }
    Reader out(argv[2]);
    if (!out.opened()) zero("cannot open output");
    long long k;
    if (!out.readInt(k, 0, n * m)) zero("invalid k");
    std::vector<int> pr(k), pc(k);
    std::vector<char> used(n * m, 0);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!out.readInt(r, 1, n) || !out.readInt(c, 1, m)) zero("invalid / missing point");
        long long id = (r - 1) * m + (c - 1);
        if (used[id]) zero("duplicate point");
        used[id] = 1;
        pr[i] = (int)r - 1;
        pc[i] = (int)c - 1;
    }
    // Rectangle test: work with the smaller dimension d as "lines"; for each
    // element of the other dimension, every pair of lines it touches may be
    // used at most once. Stops at the first repeated pair, so the work is
    // bounded by d*(d-1)/2 + 1 pair visits.
    bool rowsSmall = n <= m;
    int d = (int)(rowsSmall ? n : m), e = (int)(rowsSmall ? m : n);
    std::vector<std::vector<int>> groups(e);
    for (long long i = 0; i < k; i++) {
        if (rowsSmall) groups[pc[i]].push_back(pr[i]);
        else groups[pr[i]].push_back(pc[i]);
    }
    std::vector<char> pairUsed((size_t)d * d, 0);
    for (int g = 0; g < e; g++) {
        auto& v = groups[g];
        for (size_t a = 0; a < v.size(); a++)
            for (size_t b = a + 1; b < v.size(); b++) {
                int x = std::min(v[a], v[b]), y = std::max(v[a], v[b]);
                size_t id = (size_t)x * d + y;
                if (pairUsed[id]) zero("rectangle found");
                pairUsed[id] = 1;
            }
    }
    long double nn = n, mm = m;
    long double u1 = nn * sqrtl(mm) + mm, u2 = mm * sqrtl(nn) + nn, u3 = nn * mm;
    long double U = floorl(std::min(u1, std::min(u2, u3)));
    double x = (double)k;
    double Lx = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * (double)U)));
    double P;
    if (Lx <= 60.0) P = Lx;
    else P = std::min(100.0, 60.0 + std::log(x / (0.9 * (double)U)));
    char msg[200];
    snprintf(msg, sizeof msg, "OK k=%lld U=%.0Lf", k, U);
    finish(P, msg);
}
