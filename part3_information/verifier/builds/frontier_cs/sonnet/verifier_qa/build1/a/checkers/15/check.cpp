// Problem 15: block swap ([P|M|S] -> [S|M|P]) lexicographically-smallest permutation, minimise #ops.
// usage: check <input> <contestant output> <reference (unused)>
#include "tok.h"

static vector<int> applyOp(const vector<int>& p, int x, int y) {
    int n = p.size();
    vector<int> q;
    q.reserve(n);
    q.insert(q.end(), p.begin() + (n - y), p.end());
    q.insert(q.end(), p.begin() + x, p.begin() + (n - y));
    q.insert(q.end(), p.begin(), p.begin() + x);
    return q;
}

int main(int argc, char** argv) {
    install_guard();
    if (argc < 3) grader_failure("usage");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    int n;
    if (fscanf(fin, "%d", &n) != 1) grader_failure("bad input");
    vector<int> p(n);
    for (auto& v : p) if (fscanf(fin, "%d", &v) != 1) grader_failure("bad input perm");
    fclose(fin);

    // ---- target permutation: lexicographically smallest reachable within 4n ops ----
    vector<int> target(n);
    iota(target.begin(), target.end(), 1);
    if (n <= 8) {
        // exact BFS (n! <= 40320 states)
        map<vector<int>, int> dist;
        deque<vector<int>> dq;
        dist[p] = 0;
        dq.push_back(p);
        vector<int> best = p;
        while (!dq.empty()) {
            auto cur = dq.front();
            dq.pop_front();
            int d = dist[cur];
            if (cur < best) best = cur;
            if (d == 4 * n) continue;
            for (int x = 1; x < n; x++)
                for (int y = 1; x + y < n; y++) {
                    auto nx = applyOp(cur, x, y);
                    if (!dist.count(nx)) { dist[nx] = d + 1; dq.push_back(nx); }
                }
        }
        target = best;
    }

    Reader rd(argv[2]);
    if (!rd.opened()) fail("cannot open output");
    IntIn in(rd);
    long long m;
    if (!in.next(m)) fail("empty output");
    if (m < 0 || m > 4LL * n) fail("operation count out of range [0,4n]");
    vector<int> cur = p;
    for (long long i = 0; i < m; i++) {
        long long x = in.need("x"), y = in.need("y");
        if (x <= 0 || y <= 0 || x + y >= n) fail("operation " + to_string(i + 1) + " has invalid x,y");
        cur = applyOp(cur, (int)x, (int)y);
    }
    if (!rd.only_ws_left()) fail("extra output after the answer");
    if (cur != target) fail("final permutation is not the lexicographically smallest reachable one");

    double x = (double)m;
    double P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (4.0 * n - x) / (2.0 * n - 1.0));
        double a = 2.0 * n + 1.0;
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(a / x));
    }
    char buf[100];
    snprintf(buf, sizeof buf, "ok: n=%d ops=%lld", n, m);
    finish(P, buf);
}
