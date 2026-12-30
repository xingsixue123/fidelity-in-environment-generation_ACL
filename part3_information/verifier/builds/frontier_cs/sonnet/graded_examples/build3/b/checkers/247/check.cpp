// Checker for problem 247: transform A into B with operations (i,j): A_i <- A_j - 1, A_j <- A_i + 1  (i<j).
// usage: check <input> <output> <ref>
//   ref file: one integer m_std (reference operation count; here a rigorous-style lower bound, see DECISIONS.md).
//   If the ref file is missing/invalid, the same bound is recomputed internally (assignment relaxation).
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

// ---- reference bound: assignment relaxation (token model), see DECISIONS.md ----
static vector<int> hungarian(const vector<vector<ll>>& a, ll& total) {
    int n = a.size();
    const ll INF = (ll)1e18;
    vector<ll> u(n + 1), v(n + 1);
    vector<int> p(n + 1), way(n + 1);
    for (int i = 1; i <= n; i++) {
        p[0] = i; int j0 = 0;
        vector<ll> minv(n + 1, INF); vector<char> used(n + 1, false);
        do {
            used[j0] = true; int i0 = p[j0], j1 = 0; ll delta = INF;
            for (int j = 1; j <= n; j++) if (!used[j]) {
                ll cur = a[i0 - 1][j - 1] - u[i0] - v[j];
                if (cur < minv[j]) { minv[j] = cur; way[j] = j0; }
                if (minv[j] < delta) { delta = minv[j]; j1 = j; }
            }
            for (int j = 0; j <= n; j++) { if (used[j]) { u[p[j]] += delta; v[j] -= delta; } else minv[j] -= delta; }
            j0 = j1;
        } while (p[j0] != 0);
        do { int j1 = way[j0]; p[j0] = p[j1]; j0 = j1; } while (j0);
    }
    vector<int> ans(n);
    for (int j = 1; j <= n; j++) ans[p[j] - 1] = j - 1;
    total = 0;
    for (int i = 0; i < n; i++) total += a[i][ans[i]];
    return ans;
}
static ll referenceBound(const vector<ll>& A, const vector<ll>& B) {
    int N = A.size();
    if (A == B) return 0;
    auto cost = [&](int t, int q) -> ll {
        int p = t; ll d = B[q] - A[t];
        if (d > 0) { if (q > p && q - p >= d) return d; return d + 1; }
        if (d < 0) { if (q < p && p - q >= -d) return 0; return 1; }
        return q == p ? 0 : 1;
    };
    vector<vector<ll>> c(N, vector<ll>(N));
    for (int t = 0; t < N; t++) for (int q = 0; q < N; q++) c[t][q] = cost(t, q);
    ll C; auto s = hungarian(c, C);
    int cyc = 0; vector<char> seen(N, 0);
    for (int i = 0; i < N; i++) if (!seen[i]) { cyc++; int j = i; while (!seen[j]) { seen[j] = 1; j = s[j]; } }
    int par = (N - cyc) & 1;
    if ((C & 1) != par) {
        bool fixedIt = false;
        for (int a = 0; a < N && !fixedIt; a++)
            for (int b = a + 1; b < N && !fixedIt; b++)
                if (c[a][s[b]] + c[b][s[a]] - c[a][s[a]] - c[b][s[b]] == 0) fixedIt = true;
        if (!fixedIt) C++;
    }
    return C;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ll N;
    vector<ll> A, B;
    {
        string in;
        if (!readAll(argv[1], in, 1 << 22)) finish(0, "cannot read input");
        istringstream is(in);
        if (!(is >> N) || N < 2) finish(0, "bad input");
        A.resize(N); B.resize(N);
        for (auto& x : A) if (!(is >> x)) finish(0, "bad input");
        for (auto& x : B) if (!(is >> x)) finish(0, "bad input");
    }
    ll sa = 0, sb = 0;
    for (ll i = 0; i < N; i++) { sa += A[i]; sb += B[i]; }
    bool feasible;
    if (sa != sb) feasible = false;
    else if (N == 2) feasible = (A == B) || (B[0] == A[1] - 1 && B[1] == A[0] + 1);
    else feasible = true;       // for N>=3 the sum is the only obstruction (verified by exhaustive search for N=3,4)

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
            if (tok.size() > 2100000) finish(0, "too many tokens");
        }
    }
    if (tok.empty()) finish(0, "empty output");
    if (tok[0] == "No") {
        if (tok.size() != 1) finish(0, "extra tokens after No");
        if (feasible) finish(0, "answered No but the goal is achievable");
        finish(100, "correct No");
    }
    if (tok[0] != "Yes") finish(0, "first token must be Yes or No");
    if (tok.size() < 2) finish(0, "missing M");
    ll M;
    if (!parseInt(tok[1], M) || M < 0 || M > 1000000) finish(0, "bad M");
    if ((ll)tok.size() != 2 + 2 * M) finish(0, "token count does not match M");
    vector<ll> cur = A;
    for (ll k = 0; k < M; k++) {
        ll i, j;
        if (!parseInt(tok[2 + 2 * k], i) || !parseInt(tok[3 + 2 * k], j)) finish(0, "bad integer in operation");
        if (i < 1 || j > N || i >= j) {
            char msg[100]; snprintf(msg, sizeof msg, "invalid operation %lld: (%lld,%lld)", k + 1, i, j);
            finish(0, msg);
        }
        ll a = cur[i - 1], b = cur[j - 1];
        cur[i - 1] = b - 1;
        cur[j - 1] = a + 1;
    }
    if (cur != B) finish(0, "final sequence differs from B");
    // reference
    ll mstd = -1;
    if (argc >= 4) {
        FILE* f = fopen(argv[3], "r");
        ll v;
        if (f) { if (fscanf(f, "%lld", &v) == 1 && v >= 0) mstd = v; fclose(f); }
    }
    if (mstd < 0) mstd = referenceBound(A, B);
    double P;
    if (mstd == 0) P = (M == 0) ? 100.0 : 0.0;
    else if (M == 0) P = 100.0;
    else {
        double ms = (double)mstd, m = (double)M;
        double Pl = 60.0 * max(0.0, (2 * ms - m) / ms);
        if (Pl <= 60.0) P = Pl;
        else P = min(100.0, 60.0 + log(ms / m));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: m=%lld m_std=%lld", M, mstd);
    finish(P, msg);
}
