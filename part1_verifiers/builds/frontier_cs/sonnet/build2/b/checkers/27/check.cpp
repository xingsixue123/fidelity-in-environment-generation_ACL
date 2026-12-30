// Checker for problem 27: rectangle-free point set in an n x m grid.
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

static long long isqrtll(long long v) {
    long long r = (long long)std::sqrt((long double)v);
    while (r * r > v) r--;
    while ((r + 1) * (r + 1) <= v) r++;
    return r;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    TokReader in;
    if (!in.load(argv[1], 1 << 20)) finish(0, "cannot read input");
    long long n, m;
    if (!in.nextInt(n) || !in.nextInt(m) || n < 1 || m < 1 || n * m > 100000) finish(0, "bad input");

    // U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m)), computed exactly with integer sqrt
    long long U1 = isqrtll(n * n * m) + m;
    long long U2 = isqrtll(m * m * n) + n;
    long long U3 = n * m;
    long long U = std::min(U1, std::min(U2, U3));
    if (U <= 0) U = 1;

    TokReader out;
    if (!out.load(argv[2], 64u << 20)) finish(0, "cannot read output / too big");
    long long k;
    if (!out.nextInt(k)) finish(0, "bad k");
    if (k < 0 || k > n * m) finish(0, "k out of range");
    std::vector<int> R(k), C(k);
    std::vector<char> seen((size_t)(n * m), 0);
    for (long long i = 0; i < k; i++) {
        long long r, c;
        if (!out.nextInt(r) || !out.nextInt(c)) finish(0, "missing/bad coordinate");
        if (r < 1 || r > n || c < 1 || c > m) finish(0, "coordinate out of range");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (seen[id]) finish(0, "duplicate point");
        seen[id] = 1;
        R[i] = (int)(r - 1);
        C[i] = (int)(c - 1);
    }
    if (!out.atEnd()) finish(0, "extra tokens");

    // rectangle check: lines along the larger dimension, pairs over the smaller dimension
    bool rowsSmall = (n <= m);
    long long S = rowsSmall ? n : m;      // size of the pair dimension
    long long Lc = rowsSmall ? m : n;     // number of lines
    std::vector<std::vector<int>> lines(Lc);
    for (long long i = 0; i < k; i++) {
        if (rowsSmall) lines[C[i]].push_back(R[i]);
        else lines[R[i]].push_back(C[i]);
    }
    std::vector<char> mark((size_t)(S * S), 0);
    for (long long l = 0; l < Lc; l++) {
        auto& v = lines[l];
        std::sort(v.begin(), v.end());
        for (size_t a = 0; a < v.size(); a++)
            for (size_t b = a + 1; b < v.size(); b++) {
                size_t id = (size_t)v[a] * S + v[b];
                if (mark[id]) finish(0, "rectangle found");
                mark[id] = 1;
            }
    }

    // scoring: a = 0.9U, L(x) = 100*min(1,max(0,x/(1.5U)))
    double x = (double)k;
    double P;
    if (10 * k <= 9 * U) {
        P = 100.0 * x / (1.5 * (double)U);
    } else {
        P = 60.0 + std::log(x / (0.9 * (double)U));
        if (P > 100) P = 100;
    }
    char msg[200];
    snprintf(msg, sizeof msg, "k=%lld U=%lld ref(0.9U)=%.3f", k, U, 0.9 * (double)U);
    finish(P, msg);
}
