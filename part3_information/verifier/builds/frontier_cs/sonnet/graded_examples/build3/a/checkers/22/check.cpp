// Checker for problem 22 (A+B Problem, KOI): tree decomposition of (tree + outer ring) with bags <= 4, K <= 4N.
#include <bits/stdc++.h>
using namespace std;

static const size_t MAXBYTES = 64u << 20;
static bool readFile(const char* path, string& s, bool& tooBig) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    tooBig = false;
    if (fseek(f, 0, SEEK_END) == 0) {
        long sz = ftell(f);
        if (sz >= 0) {
            if ((unsigned long)sz > MAXBYTES) { tooBig = true; fclose(f); return true; }
            s.resize((size_t)sz);
            rewind(f);
            size_t got = sz ? fread(&s[0], 1, (size_t)sz, f) : 0;
            s.resize(got);
            fclose(f);
            return true;
        }
        rewind(f);
    }
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + n > MAXBYTES) { tooBig = true; break; }
        s.append(buf, n);
    }
    fclose(f);
    return true;
}
struct Tok {
    const string& s;
    size_t p = 0;
    explicit Tok(const string& str) : s(str) {}
    bool nextInt(long long& v) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        bool neg = false;
        size_t q = p;
        if (s[q] == '-' || s[q] == '+') { neg = s[q] == '-'; q++; }
        if (q >= s.size() || !isdigit((unsigned char)s[q])) return false;
        long long x = 0;
        int digs = 0;
        while (q < s.size() && isdigit((unsigned char)s[q])) {
            x = x * 10 + (s[q] - '0');
            if (++digs > 15) return false;
            q++;
        }
        if (q < s.size() && !isspace((unsigned char)s[q])) return false;
        p = q;
        v = neg ? -x : x;
        return true;
    }
    bool atEnd() {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        return p >= s.size();
    }
};
static void fin(double pts, const string& why) {
    fprintf(stderr, "%s\n", why.c_str());
    printf("POINTS %.6f\n", pts);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) fin(0, "usage");
    FILE* fi = fopen(argv[1], "r");
    if (!fi) fin(0, "cannot open input");
    int N;
    if (fscanf(fi, "%d", &N) != 1) fin(0, "bad input");
    vector<int> par(N + 1, 0), deg(N + 1, 0);
    for (int i = 2; i <= N; i++) {
        if (fscanf(fi, "%d", &par[i]) != 1) fin(0, "bad input");
        deg[i]++;
        deg[par[i]]++;
    }
    fclose(fi);
    // original edges
    vector<pair<int, int>> E;
    for (int i = 2; i <= N; i++) E.push_back({par[i], i});
    vector<int> leaves;
    for (int v = 1; v <= N; v++)
        if (deg[v] == 1) leaves.push_back(v);
    int k = leaves.size();
    for (int i = 0; i < k; i++) {
        int a = leaves[i], b = leaves[(i + 1) % k];
        if (a != b) E.push_back({a, b});
    }

    string out;
    bool big;
    if (!readFile(argv[2], out, big)) fin(0, "cannot open output");
    if (big) fin(0, "output too large");
    Tok t(out);
    long long K;
    if (!t.nextInt(K)) fin(0, "missing K");
    if (K < 1 || K > 4LL * N) fin(0, "K out of range");
    vector<int> bagStart(K + 1, 0);
    vector<int> elems;
    elems.reserve(K * 4);
    vector<int> occ(N + 1, 0);
    for (long long i = 0; i < K; i++) {
        long long s;
        if (!t.nextInt(s)) fin(0, "missing bag size");
        if (s < 0 || s > 4) fin(0, "bag size out of range");
        int st = elems.size();
        for (long long j = 0; j < s; j++) {
            long long v;
            if (!t.nextInt(v)) fin(0, "missing bag element");
            if (v < 1 || v > N) fin(0, "bag element out of range");
            for (int q = st; q < (int)elems.size(); q++)
                if (elems[q] == v) fin(0, "duplicate element in bag");
            elems.push_back((int)v);
        }
        sort(elems.begin() + st, elems.end());
        for (int q = st; q < (int)elems.size(); q++) occ[elems[q]]++;
        bagStart[i + 1] = elems.size();
    }
    // tree edges
    vector<pair<int, int>> TE(K - 1);
    vector<int> dsu(K);
    iota(dsu.begin(), dsu.end(), 0);
    function<int(int)> find = [&](int x) {
        while (dsu[x] != x) { dsu[x] = dsu[dsu[x]]; x = dsu[x]; }
        return x;
    };
    for (long long i = 0; i + 1 < K; i++) {
        long long a, b;
        if (!t.nextInt(a) || !t.nextInt(b)) fin(0, "missing tree edge");
        if (a < 1 || a > K || b < 1 || b > K || a == b) fin(0, "bad tree edge");
        a--; b--;
        int ra = find(a), rb = find(b);
        if (ra == rb) fin(0, "new graph has a cycle / repeated edge");
        dsu[ra] = rb;
        TE[i] = {(int)a, (int)b};
    }
    if (!t.atEnd()) fin(0, "trailing tokens");
    // (K-1 edges without a cycle => spanning tree)

    // every vertex appears in some bag
    for (int v = 1; v <= N; v++)
        if (occ[v] == 0) fin(0, "vertex " + to_string(v) + " not in any bag");
    // connectivity of S_j: number of tree edges whose both endpoints contain j == occ[j]-1
    vector<int> ecnt(N + 1, 0);
    for (auto& e : TE) {
        int a = e.first, b = e.second;
        int pa = bagStart[a], ea = bagStart[a + 1], pb = bagStart[b], eb = bagStart[b + 1];
        while (pa < ea && pb < eb) {
            if (elems[pa] == elems[pb]) { ecnt[elems[pa]]++; pa++; pb++; }
            else if (elems[pa] < elems[pb]) pa++;
            else pb++;
        }
    }
    for (int v = 1; v <= N; v++)
        if (ecnt[v] != occ[v] - 1) fin(0, "vertex " + to_string(v) + " does not induce a connected subtree");
    // edge coverage
    vector<unsigned long long> keys;
    keys.reserve(K * 6);
    for (long long i = 0; i < K; i++) {
        int st = bagStart[i], en = bagStart[i + 1];
        for (int a = st; a < en; a++)
            for (int b = a + 1; b < en; b++)
                keys.push_back((unsigned long long)elems[a] * (N + 1) + elems[b]);  // sorted within bag => elems[a]<elems[b]
    }
    sort(keys.begin(), keys.end());
    keys.erase(unique(keys.begin(), keys.end()), keys.end());
    for (auto& e : E) {
        int u = min(e.first, e.second), v = max(e.first, e.second);
        unsigned long long key = (unsigned long long)u * (N + 1) + v;
        if (!binary_search(keys.begin(), keys.end(), key)) fin(0, "edge (" + to_string(u) + "," + to_string(v) + ") not covered");
    }
    double x = (double)K, n = N, P;
    double L = 60.0 * max(0.0, (5.0 * n - x) / (2.0 * n));
    if (L <= 60.0) P = L;
    else P = min(100.0, 60.0 + log(3.0 * n / x));
    fprintf(stderr, "N=%d K=%lld\n", N, K);
    printf("POINTS %.6f\n", P);
    return 0;
}
