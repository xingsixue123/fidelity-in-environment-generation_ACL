// Checker for problem 207: Efficient Sorting (game against Jerry).
// usage: check <input> <output> <ref>
//   ref file: "B H" -- baseline and target (best) efficiency values (integers), see DECISIONS.md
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
// token scanner over an in-memory buffer
struct Scanner {
    const string& s; size_t i = 0;
    Scanner(const string& str) : s(str) {}
    // returns 0 = eof, 1 = ok, -1 = malformed
    int next(ll& v) {
        while (i < s.size() && isspace((unsigned char)s[i])) i++;
        if (i >= s.size()) return 0;
        size_t j = i;
        bool neg = false;
        if (s[j] == '-' || s[j] == '+') { neg = s[j] == '-'; j++; }
        if (j >= s.size() || !isdigit((unsigned char)s[j])) return -1;
        ll r = 0; int digits = 0;
        while (j < s.size() && isdigit((unsigned char)s[j])) {
            r = r * 10 + (s[j] - '0'); j++;
            if (++digits > 18) return -1;
        }
        if (j < s.size() && !isspace((unsigned char)s[j])) return -1;
        v = neg ? -r : r;
        i = j;
        return 1;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    ll N, M;
    vector<int> S, X, Y;
    {
        string in;
        if (!readAll(argv[1], in, 256u << 20)) finish(0, "cannot read input");
        Scanner sc(in);
        ll v;
        if (sc.next(v) != 1) finish(0, "bad input");
        N = v;
        S.resize(N);
        for (auto& x : S) { if (sc.next(v) != 1) finish(0, "bad input"); x = (int)v; }
        if (sc.next(v) != 1) finish(0, "bad input");
        M = v;
        X.resize(M); Y.resize(M);
        for (ll i = 0; i < M; i++) {
            ll a, b;
            if (sc.next(a) != 1 || sc.next(b) != 1) finish(0, "bad input");
            X[i] = (int)a; Y[i] = (int)b;
        }
    }
    double B = -1, H = -1;
    if (argc >= 4) {
        FILE* f = fopen(argv[3], "r");
        if (f) { double b, h; if (fscanf(f, "%lf %lf", &b, &h) == 2 && b > 0 && h >= 0) { B = b; H = h; } fclose(f); }
    }
    if (B < 0) { B = 3.3e15; H = 1.1e15; }   // fallback for the official size class (200000 / 600000)

    string out;
    if (!readAll(argv[2], out, 128u << 20)) finish(0, "output unreadable or too large");
    Scanner sc(out);
    ll R;
    {
        int st = sc.next(R);
        if (st != 1) finish(0, "bad R");
    }
    if (R < 0 || R > M) finish(0, "R out of range");
    vector<int> U(R), W(R);
    for (ll k = 0; k < R; k++) {
        ll u, v;
        if (sc.next(u) != 1 || sc.next(v) != 1) finish(0, "bad swap line");
        if (u < 0 || u >= N || v < 0 || v >= N) finish(0, "index out of range");
        U[k] = (int)u; W[k] = (int)v;
    }
    ll claimed;
    if (sc.next(claimed) != 1) finish(0, "missing V");
    ll dummy;
    if (sc.next(dummy) != 0) finish(0, "extra tokens after V");
    // simulate (validate Jerry's indices on the fly: they come from the input)
    ll sum = 0;
    for (ll k = 0; k < R; k++) {
        int a = X[k], b = Y[k];
        if (a < 0 || a >= N || b < 0 || b >= N) finish(0, "bad input swap");
        swap(S[a], S[b]);
        swap(S[U[k]], S[W[k]]);
        sum += llabs((ll)U[k] - W[k]);
    }
    for (ll i = 0; i < N; i++) if (S[i] != i) finish(0, "array not sorted after R rounds");
    __int128 Vb = (__int128)R * sum;
    if (Vb > (__int128)4000000000000000000LL) finish(0, "V overflow");
    ll V = (ll)Vb;
    if (claimed != V) {
        char msg[200];
        snprintf(msg, sizeof msg, "claimed V %lld != actual %lld", claimed, V);
        finish(0, msg);
    }
    double P;
    if (V == 0) P = 100;
    else {
        double v = (double)V;
        double Pl;
        if (B - H > 0) Pl = 60.0 * max(0.0, (B - v) / (B - H));
        else Pl = (v <= H) ? 60.0 : 0.0;
        if (Pl <= 60.0 && !(B - H <= 0 && v <= H)) P = Pl;
        else {
            if (H <= 0) P = 100;
            else P = min(100.0, 60.0 + log(H / v));
        }
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: R=%lld V=%lld B=%.0f H=%.0f", R, V, B, H);
    finish(P, msg);
}
