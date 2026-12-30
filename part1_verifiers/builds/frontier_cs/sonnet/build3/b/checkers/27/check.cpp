// Problem 27: rectangle-free point set in an n x m grid. Usage: check <input> <output> <ref>
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    long long n, m;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%lld %lld", &n, &m) != 2) finish(0, "bad input file");
        fclose(f);
    }
    Buf ob = readFile(argv[2], 64u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view t;
    long long k;
    if (!tk.next(t) || !parseInt(t, k)) fail("k is not an integer");
    if (k < 0 || k > n * m) fail("k out of range [0, n*m]");
    vector<pair<int, int>> pts;
    pts.reserve(k);
    for (long long i = 0; i < k; ++i) {
        long long r, c;
        if (!tk.next(t) || !parseInt(t, r)) fail("missing/invalid row");
        if (!tk.next(t) || !parseInt(t, c)) fail("missing/invalid column");
        if (r < 1 || r > n || c < 1 || c > m) fail("point out of the grid");
        pts.push_back({(int)r - 1, (int)c - 1});
    }
    if (!tk.atEnd()) fail("extra tokens after k points");
    {
        vector<long long> keys(k);
        for (long long i = 0; i < k; ++i) keys[i] = (long long)pts[i].first * m + pts[i].second;
        sort(keys.begin(), keys.end());
        for (long long i = 1; i < k; ++i) if (keys[i] == keys[i - 1]) fail("duplicate point");
    }
    // Rectangle test: two rows share at most one column. Work on the smaller dimension as "lines":
    // group points by the larger dimension's index, for each group mark all pairs of the small index.
    bool smallIsRow = n <= m;
    long long S = smallIsRow ? n : m;       // small dimension (<= 316)
    long long Lg = smallIsRow ? m : n;      // group dimension
    vector<vector<int>> groups(Lg);
    for (auto& p : pts) {
        if (smallIsRow) groups[p.second].push_back(p.first);
        else groups[p.first].push_back(p.second);
    }
    vector<uint64_t> seen((size_t)(S * S) / 64 + 1, 0);
    for (long long g = 0; g < Lg; ++g) {
        auto& v = groups[g];
        for (size_t i = 0; i < v.size(); ++i)
            for (size_t j = i + 1; j < v.size(); ++j) {
                int a = min(v[i], v[j]), b = max(v[i], v[j]);
                size_t idx = (size_t)a * S + b;
                uint64_t& w = seen[idx >> 6];
                uint64_t bit = 1ULL << (idx & 63);
                if (w & bit) fail("four points form an axis-parallel rectangle");
                w |= bit;
            }
    }
    double N = n, M = m;
    double U = floor(min(min(N * sqrt(M) + M, M * sqrt(N) + N), N * M));
    if (U <= 0) U = 1;
    double a = 0.9 * U;
    double x = (double)k;
    double L = 100.0 * min(1.0, max(0.0, x / (1.5 * U)));
    double P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(x / a));
    char msg[200];
    snprintf(msg, sizeof msg, "valid: K=%lld U=%.0f", k, U);
    finish(P, msg);
}
