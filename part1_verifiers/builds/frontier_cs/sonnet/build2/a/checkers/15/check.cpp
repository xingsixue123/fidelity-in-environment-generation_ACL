// Problem 15: prefix/suffix swap.  Reach the lexicographically smallest permutation obtainable within 4n operations.
#include "common.h"
using namespace std;

// Target permutation = lexicographically smallest permutation reachable with at most 4n operations.
// For n <= 8 it is computed exactly by a depth-limited BFS over all permutations; for larger n every
// permutation can be sorted within 4n operations (certified for every official test with an independent
// solver), so the target is the identity.
static vector<int> targetFor(const vector<int>& p) {
    int n = p.size();
    vector<int> id(n);
    iota(id.begin(), id.end(), 1);
    if (n > 8) return id;
    auto enc = [&](const vector<int>& v) {
        unsigned long long k = 0;
        for (int x : v) k = k * 16 + x;
        return k;
    };
    unordered_set<unsigned long long> seen;
    vector<vector<int>> cur{p};
    seen.insert(enc(p));
    vector<int> best = p;
    for (int d = 0; d < 4 * n && !cur.empty(); d++) {
        vector<vector<int>> nxt;
        for (auto& s : cur)
            for (int x = 1; x < n; x++)
                for (int y = 1; x + y < n; y++) {
                    vector<int> t;
                    t.reserve(n);
                    t.insert(t.end(), s.end() - y, s.end());
                    t.insert(t.end(), s.begin() + x, s.end() - y);
                    t.insert(t.end(), s.begin(), s.begin() + x);
                    if (seen.insert(enc(t)).second) {
                        nxt.push_back(t);
                        if (t < best) best = t;
                    }
                }
        cur.swap(nxt);
    }
    return best;
}

static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    int n = (int)in.needLL("n");
    vector<int> p(n);
    for (int i = 0; i < n; i++) p[i] = (int)in.needLL("p_i");
    vector<int> target = targetFor(p);

    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    long long m = out.needLL("m");
    if (m < 0 || m > 4LL * n) fail("m out of range [0,4n]");
    vector<int> cur = p, tmp(n);
    for (long long i = 0; i < m; i++) {
        long long x = out.needLL("x"), y = out.needLL("y");
        if (x <= 0 || y <= 0 || x + y >= n) fail("operation " + to_string(i + 1) + ": need x>0, y>0, x+y<n");
        // [prefix x | middle | suffix y] -> [suffix | middle | prefix]
        int k = 0;
        for (int j = n - (int)y; j < n; j++) tmp[k++] = cur[j];
        for (int j = (int)x; j < n - (int)y; j++) tmp[k++] = cur[j];
        for (int j = 0; j < (int)x; j++) tmp[k++] = cur[j];
        cur.swap(tmp);
    }
    if (!out.atEOF()) fail("trailing garbage after the last operation");
    if (cur != target) fail("final permutation is not the lexicographically smallest reachable one");
    if (m == 0) return 100;
    double N = n, x = (double)m;
    double L = 60.0 * max(0.0, (4.0 * N - x) / (2.0 * N - 1.0));
    if (L <= 60.0) return L;
    return upperBranch(2.0 * N + 1.0, x);
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
