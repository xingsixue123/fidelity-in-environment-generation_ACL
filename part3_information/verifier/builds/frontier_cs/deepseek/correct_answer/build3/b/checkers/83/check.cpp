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
    if (!(in >> n) || n < 1 || n > 5000000) { done(0); return 0; }
    vector<int> f(n + 1);
    for (int i = 1; i <= n; ++i) {
        int v;
        if (!(out >> v) || (v != 1 && v != -1)) { done(0); return 0; }
        f[i] = v;
    }
    string extra;
    if (out >> extra) { done(0); return 0; }
    if (f[1] != 1) { done(0); return 0; }

    vector<int> spf(n + 1);
    for (int i = 1; i <= n; ++i) spf[i] = i;
    for (long long i = 2; i * i <= n; ++i) {
        if (spf[i] == i) {
            for (long long j = i * i; j <= n; j += i)
                if (spf[j] == j) spf[j] = (int)i;
        }
    }
    for (int i = 2; i <= n; ++i) {
        if (spf[i] != i) {
            if (f[i] != f[spf[i]] * f[i / spf[i]]) { done(0); return 0; }
        }
    }

    long long pref = 0, M = 0;
    for (int i = 1; i <= n; ++i) {
        pref += f[i];
        M = max(M, llabs(pref));
    }
    if (M == 0) { done(100.0); return 0; }

    double R = 1.0;
    if (ref) {
        if (!(ref >> R) || !(R > 0)) R = 1.0;
    }
    double ratio = R / (double)M;
    double low = 60.0 * ratio;
    double p;
    if (low <= 60.0) p = low;
    else p = 60.0 + log(ratio);
    done(p);
    return 0;
}
