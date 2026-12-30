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

    ifstream in(argv[1]);
    ifstream out(argv[2]);
    ifstream ref(argc >= 4 ? argv[3] : "");
    long long n = 0;
    if (!(in >> n) || n < 1 || n > 10000000LL) { done(0); return 0; }

    long long R = 1;
    if (ref) {
        if (!(ref >> R) || R <= 0) R = 1;
    }

    long long m = -1;
    if (!(out >> m) || m < 0) { done(0); return 0; }

    long long threshold = 0;
    while ((threshold + 1) * (threshold + 1) * 2 <= n) ++threshold;
    if (m > n || m < threshold) { done(0); return 0; }

    int bits = 1;
    while ((1LL << bits) <= n) ++bits;
    if (bits > 30) { done(0); return 0; }
    unsigned long long xormax = (1ULL << bits) - 1ULL;
    unsigned long long pairs = (unsigned long long)m * (unsigned long long)(m - 1) / 2ULL;
    if (pairs > xormax) { done(0); return 0; }

    vector<long long> s;
    s.reserve((size_t)m);
    for (long long i = 0; i < m; ++i) {
        long long x;
        if (!(out >> x) || x < 1 || x > n) { done(0); return 0; }
        s.push_back(x);
    }
    string extra;
    if (out >> extra) { done(0); return 0; }

    sort(s.begin(), s.end());
    for (long long i = 1; i < m; ++i) {
        if (s[i] == s[i - 1]) { done(0); return 0; }
    }

    vector<unsigned char> seen((size_t)xormax + 1, 0);
    for (long long i = 0; i < m; ++i) {
        for (long long j = i + 1; j < m; ++j) {
            unsigned long long v = (unsigned long long)(s[i] ^ s[j]);
            if (v > xormax || seen[(size_t)v]) { done(0); return 0; }
            seen[(size_t)v] = 1;
        }
    }

    long long X = m;
    if (X == 0) { done(0); return 0; }
    double ratio = (double)X / (double)R;
    double low = 60.0 * ratio;
    double p;
    if (low <= 60.0) p = low;
    else p = 60.0 + log(ratio);
    done(p);
    return 0;
}
