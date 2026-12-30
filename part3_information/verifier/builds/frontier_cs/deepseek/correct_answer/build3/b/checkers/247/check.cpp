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
    int n;
    if (!(in >> n) || n < 2) { done(0); return 0; }
    vector<long long> A(n), B(n);
    for (auto &v : A) if (!(in >> v)) { done(0); return 0; }
    for (auto &v : B) if (!(in >> v)) { done(0); return 0; }

    long long c0 = 0;
    for (int i = 0; i < n; ++i) if (A[i] != B[i]) { c0 = 1; break; }

    bool feasible = false;
    if (n == 2) {
        if (A == B) feasible = true;
        else {
            vector<long long> C = {A[1] - 1, A[0] + 1};
            feasible = (C == B);
        }
    } else {
        __int128 sa = 0, sb = 0;
        for (long long v : A) sa += v;
        for (long long v : B) sb += v;
        feasible = (sa == sb);
    }

    long long mstd = 0;
    if (ref) {
        if (!(ref >> mstd)) mstd = 0;
    }
    if (mstd < 0) mstd = 0;

    string verdict;
    if (!(out >> verdict)) { done(0); return 0; }
    if (verdict == "No") {
        string extra;
        if (out >> extra) { done(0); return 0; }
        done(feasible ? 0.0 : 100.0);
        return 0;
    }
    if (verdict != "Yes" || !feasible) { done(0); return 0; }

    long long M;
    if (!(out >> M) || M < 0) { done(0); return 0; }
    if (mstd == 0) {
        if (M == 0) {
            string extra;
            if (out >> extra) { done(0); return 0; }
            done(100.0);
        } else {
            done(0.0);
        }
        return 0;
    }
    if (M > 2 * mstd) { done(0); return 0; }

    vector<long long> cur = A;
    for (long long k = 0; k < M; ++k) {
        long long i, j;
        if (!(out >> i >> j)) { done(0); return 0; }
        if (i < 1 || j < 1 || i > n || j > n || i >= j) { done(0); return 0; }
        --i; --j;
        long long x = cur[i], y = cur[j];
        cur[i] = y - 1;
        cur[j] = x + 1;
    }
    string extra;
    if (out >> extra) { done(0); return 0; }
    if (cur != B) { done(0); return 0; }

    if (M == 0) { done(100.0); return 0; }
    double p;
    double low = 60.0 * max(0.0, (2.0 * (double)mstd - (double)M) / (double)mstd);
    if (low <= 60.0) p = max(0.0, low);
    else {
        double r = (double)mstd / (double)M;
        p = 60.0 + log(r);
    }
    done(p);
    return 0;
}
