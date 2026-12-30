// Checker for 22 "A+B Problem": tree decomposition (bags of size <= 4, K <= 4N) of "tree + outer ring on the leaves".
// usage: check <input> <output> <reference>   (reference unused)
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg.c_str(), pts);
    exit(0);
}
static bool readAll(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + k > cap) { s.append(buf, min(k, cap + 1 - s.size())); fclose(f); return true; }
        s.append(buf, k);
    }
    fclose(f);
    return true;
}
// sequential integer reader over a string
struct Reader {
    const string& s; size_t i = 0;
    explicit Reader(const string& s_) : s(s_) {}
    // returns false at end of input; sets bad on malformed token
    bool next(long long& v, bool& bad) {
        size_t n = s.size();
        while (i < n && isspace((unsigned char)s[i])) i++;
        if (i >= n) return false;
        size_t j = i;
        bool neg = false;
        if (s[j] == '-') { neg = true; j++; }
        else if (s[j] == '+') j++;
        size_t d0 = j;
        long long val = 0;
        while (j < n && s[j] >= '0' && s[j] <= '9') {
            if (val < (long long)4e17) val = val * 10 + (s[j] - '0');
            j++;
        }
        if (j == d0 || (j < n && !isspace((unsigned char)s[j]))) { bad = true; return false; }
        v = neg ? -val : val;
        i = j;
        return true;
    }
    bool atEnd() {
        while (i < s.size() && isspace((unsigned char)s[i])) i++;
        return i >= s.size();
    }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    string in, out;
    readAll(argv[1], in, 1 << 26);
    int N;
    vector<int> par;
    {
        Reader r(in);
        long long v; bool bad = false;
        if (!r.next(v, bad)) finish(0, "bad input");
        N = (int)v;
        par.assign(N + 1, 0);
        for (int i = 2; i <= N; i++) {
            if (!r.next(v, bad)) finish(0, "bad input");
            par[i] = (int)v;
        }
    }
    // graph edges
    vector<pair<int, int>> ge;
    vector<int> deg(N + 1, 0);
    for (int i = 2; i <= N; i++) { ge.push_back({par[i], i}); deg[par[i]]++; deg[i]++; }
    vector<int> leaves;
    for (int v = 1; v <= N; v++) if (deg[v] == 1) leaves.push_back(v);
    for (size_t i = 0; i < leaves.size(); i++) {
        int a = leaves[i], b = leaves[(i + 1) % leaves.size()];
        if (a != b) ge.push_back({a, b});
    }

    if (!readAll(argv[2], out, 96u << 20) || out.size() > (96u << 20)) finish(0, "unreadable or too large output");
    Reader r(out);
    long long v; bool bad = false;
    if (!r.next(v, bad)) finish(0, bad ? "malformed token" : "empty output");
    if (v < 1 || v > 4LL * N) finish(0, "K out of range [1, 4N]");
    int K = (int)v;
    vector<array<int, 4>> bag(K);
    vector<int> bsz(K, 0);
    vector<int> cntBag(N + 1, 0);
    for (int i = 0; i < K; i++) {
        if (!r.next(v, bad)) finish(0, bad ? "malformed token" : "output ends early (bags)");
        if (v < 0 || v > 4) finish(0, "bag size out of range");
        bsz[i] = (int)v;
        for (int j = 0; j < bsz[i]; j++) {
            if (!r.next(v, bad)) finish(0, bad ? "malformed token" : "output ends early (bags)");
            if (v < 1 || v > N) finish(0, "vertex out of range in a bag");
            for (int k = 0; k < j; k++) if (bag[i][k] == (int)v) finish(0, "duplicate element in a bag");
            bag[i][j] = (int)v;
            cntBag[v]++;
        }
    }
    // tree edges
    vector<int> dsu(K);
    iota(dsu.begin(), dsu.end(), 0);
    function<int(int)> find = [&](int x) { while (dsu[x] != x) { dsu[x] = dsu[dsu[x]]; x = dsu[x]; } return x; };
    vector<int> cntEdge(N + 1, 0);
    for (int e = 0; e < K - 1; e++) {
        long long a, b;
        if (!r.next(a, bad) || !r.next(b, bad)) finish(0, bad ? "malformed token" : "output ends early (edges)");
        if (a < 1 || a > K || b < 1 || b > K || a == b) finish(0, "invalid tree edge");
        int x = find((int)a - 1), y = find((int)b - 1);
        if (x == y) finish(0, "tree edges contain a cycle");
        dsu[x] = y;
        for (int j = 0; j < bsz[a - 1]; j++)
            for (int k = 0; k < bsz[b - 1]; k++)
                if (bag[a - 1][j] == bag[b - 1][k]) cntEdge[bag[a - 1][j]]++;
    }
    if (!r.atEnd()) finish(0, "extra tokens after the tree edges");
    // vertex sets must be non-empty and connected in the new tree
    for (int j = 1; j <= N; j++) {
        if (cntBag[j] == 0) finish(0, "vertex " + to_string(j) + " is in no bag");
        if (cntEdge[j] != cntBag[j] - 1) finish(0, "bags of vertex " + to_string(j) + " are not connected");
    }
    // every road must be inside some bag
    vector<unsigned long long> keys;
    keys.reserve((size_t)K * 6);
    for (int i = 0; i < K; i++)
        for (int a = 0; a < bsz[i]; a++)
            for (int b = a + 1; b < bsz[i]; b++) {
                unsigned long long x = bag[i][a], y = bag[i][b];
                if (x > y) swap(x, y);
                keys.push_back(x * (unsigned long long)(N + 1) + y);
            }
    sort(keys.begin(), keys.end());
    keys.erase(unique(keys.begin(), keys.end()), keys.end());
    for (auto& e : ge) {
        unsigned long long x = e.first, y = e.second;
        if (x > y) swap(x, y);
        if (!binary_search(keys.begin(), keys.end(), x * (unsigned long long)(N + 1) + y))
            finish(0, "road (" + to_string(e.first) + "," + to_string(e.second) + ") is not contained in any bag");
    }
    double x = K, a = 3.0 * N, L = 60.0 * max(0.0, (5.0 * N - x) / (2.0 * N)), P;
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(a / x));
    char msg[100];
    snprintf(msg, sizeof msg, "K=%d N=%d", K, N);
    finish(P, msg);
}
