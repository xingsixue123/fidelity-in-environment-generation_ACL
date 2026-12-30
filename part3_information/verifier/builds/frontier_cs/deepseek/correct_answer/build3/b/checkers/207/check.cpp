#include <bits/stdc++.h>
using namespace std;

static void done(double p) {
    if (!isfinite(p)) p = 0;
    p = max(0.0, min(100.0, p));
    cout << "POINTS " << fixed << setprecision(12) << p << "\n";
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { done(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    ifstream ref(argc >= 4 ? argv[3] : "");
    int N, M;
    if (!(in >> N) || N < 1) { done(0); return 0; }
    vector<int> S(N);
    for (auto &v : S) if (!(in >> v)) { done(0); return 0; }
    if (!(in >> M) || M < 0) { done(0); return 0; }
    vector<int> X(M), Y(M);
    for (int i = 0; i < M; ++i) {
        if (!(in >> X[i] >> Y[i])) { done(0); return 0; }
        if (X[i] < 0 || X[i] >= N || Y[i] < 0 || Y[i] >= N) { done(0); return 0; }
    }

    long double B = 0, H = 0;
    bool haveRef = false;
    if (ref) {
        long double b, h;
        if (ref >> b >> h) { B = b; H = h; haveRef = true; }
    }
    if (!haveRef) { B = 1; H = 1; }

    long long R;
    if (!(out >> R) || R < 0 || R > M) { done(0); return 0; }
    vector<int> A = S;
    long long sumDist = 0;
    for (long long k = 0; k < R; ++k) {
        long long u, v;
        if (!(out >> u >> v) || u < 0 || v < 0 || u >= N || v >= N) { done(0); return 0; }
        int a = X[(size_t)k], b = Y[(size_t)k];
        swap(A[a], A[b]);
        sumDist += llabs(u - v);
        swap(A[(size_t)u], A[(size_t)v]);
    }
    long long declared;
    if (!(out >> declared)) { done(0); return 0; }
    string extra;
    if (out >> extra) { done(0); return 0; }

    for (int i = 0; i < N; ++i) if (A[i] != i) { done(0); return 0; }
    __int128 calc128 = (__int128)R * (__int128)sumDist;
    if (calc128 != (__int128)declared) { done(0); return 0; }
    long double V = (long double)calc128;

    if (V == 0) { done(100.0); return 0; }
    if (!(H > 0)) { done(0); return 0; }
    long double p;
    if (B > H + 1e-30L) {
        long double low = 60.0L * max((long double)0.0, (B - V) / (B - H));
        if (low <= 60.0L) p = max((long double)0.0, low);
        else p = 60.0L + logl(H / V);
    } else {
        if (V > H) p = 0;
        else p = 60.0L + logl(H / V);
    }
    done((double)p);
    return 0;
}
