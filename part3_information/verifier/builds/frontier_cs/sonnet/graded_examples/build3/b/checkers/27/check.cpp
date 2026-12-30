// Checker for problem 27: rectangle-free point set in an n x m grid.
// usage: check <input> <output> <ref>
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.9f\n", msg.c_str(), pts);
    exit(0);
}
static bool readAll(const char* path, string& s, size_t limit) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        s.append(buf, k);
        if (s.size() > limit) { fclose(f); return false; }
    }
    fclose(f);
    return true;
}
static bool parseInt(const string& t, ll& v) {
    if (t.empty() || t.size() > 18) return false;
    size_t i = 0; bool neg = false;
    if (t[0] == '-' || t[0] == '+') { neg = t[0] == '-'; i = 1; }
    if (i >= t.size()) return false;
    ll r = 0;
    for (; i < t.size(); i++) {
        if (t[i] < '0' || t[i] > '9') return false;
        r = r * 10 + (t[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ll n, m;
    {
        string in;
        if (!readAll(argv[1], in, 1 << 20)) finish(0, "cannot read input");
        istringstream is(in);
        if (!(is >> n >> m) || n < 1 || m < 1) finish(0, "bad input");
    }
    string out;
    if (!readAll(argv[2], out, 64u << 20)) finish(0, "output unreadable or too large");
    vector<string> tok;
    {
        size_t i = 0, L = out.size();
        while (i < L) {
            while (i < L && isspace((unsigned char)out[i])) i++;
            if (i >= L) break;
            size_t j = i;
            while (j < L && !isspace((unsigned char)out[j])) j++;
            tok.push_back(out.substr(i, j - i));
            i = j;
            if (tok.size() > 2 * n * m + 8) finish(0, "too many tokens");
        }
    }
    if (tok.empty()) finish(0, "empty output");
    ll K;
    if (!parseInt(tok[0], K) || K < 0 || K > n * m) finish(0, "bad k");
    if ((ll)tok.size() != 2 * K + 1) finish(0, "token count does not match k");
    vector<pair<int,int>> pts(K);
    for (ll i = 0; i < K; i++) {
        ll r, c;
        if (!parseInt(tok[1 + 2 * i], r) || !parseInt(tok[2 + 2 * i], c)) finish(0, "bad integer");
        if (r < 1 || r > n || c < 1 || c > m) finish(0, "point out of range");
        pts[i] = {(int)r - 1, (int)c - 1};
    }
    {
        vector<pair<int,int>> b = pts;
        sort(b.begin(), b.end());
        for (size_t i = 1; i < b.size(); i++)
            if (b[i] == b[i - 1]) finish(0, "duplicate point");
    }
    // rectangle test: group points along the longer dimension, enumerate pairs of
    // indices along the shorter one (<= C(s,2)+1 pairs before pigeonhole triggers).
    bool swapDim = n > m;          // make "s" (pair-space dimension) the smaller one
    ll s = min(n, m), t = max(n, m);
    vector<vector<int>> lines(t);
    for (auto& p : pts) {
        int a = swapDim ? p.second : p.first;   // index in the small dimension
        int b = swapDim ? p.first : p.second;   // index in the large dimension (the "line")
        lines[b].push_back(a);
    }
    vector<bool> seen((size_t)(s * s), false);
    ll budget = s * (s - 1) / 2, used = 0;
    for (ll b = 0; b < t; b++) {
        auto& v = lines[b];
        sort(v.begin(), v.end());
        for (size_t x = 0; x < v.size(); x++)
            for (size_t y = x + 1; y < v.size(); y++) {
                if (++used > budget) finish(0, "rectangle exists (pigeonhole)");
                size_t id = (size_t)v[x] * s + v[y];
                if (seen[id]) finish(0, "rectangle exists");
                seen[id] = true;
            }
    }
    double N = (double)n, M = (double)m;
    double U = floor(min(min(N * sqrt(M) + M, M * sqrt(N) + N), N * M));
    if (U <= 0) U = 1;
    double a = 0.9 * U, x = (double)K;
    double Lx = 100.0 * min(1.0, max(0.0, x / (1.5 * U)));
    double P;
    if (Lx <= 60.0) P = Lx;
    else P = min(100.0, 60.0 + log(x / a));
    char msg[200];
    snprintf(msg, sizeof msg, "valid: k=%lld U=%.0f", K, U);
    finish(P, msg);
}
