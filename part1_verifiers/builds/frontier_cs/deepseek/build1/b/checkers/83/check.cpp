#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    try {
        error_code ec; auto sz = filesystem::file_size(argv[2], ec);
        if (!ec && sz > 64ull * 1024 * 1024) { cout << "POINTS 0\n"; return 0; }
    } catch (...) {}

    ifstream in(argv[1]);
    int n;
    if (!(in >> n) || n < 1) { cout << "POINTS 0\n"; return 0; }
    ifstream out(argv[2]);
    vector<int> f(n + 1);
    for (int i = 1; i <= n; ++i) {
        long long v;
        if (!(out >> v) || (v != 1 && v != -1)) { cout << "POINTS 0\n"; return 0; }
        f[i] = (int)v;
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }
    if (f[1] != 1) { cout << "POINTS 0\n"; return 0; }

    vector<int> spf(n + 1, 0);
    for (int i = 2; i <= n; ++i) if (!spf[i]) {
        spf[i] = i;
        if (1LL * i * i <= n)
            for (long long j = 1LL * i * i; j <= n; j += i)
                if (!spf[j]) spf[j] = i;
    }
    for (int i = 2; i <= n; ++i) {
        int p = spf[i];
        if (f[i] != f[p] * f[i / p]) { cout << "POINTS 0\n"; return 0; }
    }

    long long s = 0, mx = 0;
    for (int i = 1; i <= n; ++i) {
        s += f[i];
        mx = max(mx, llabs(s));
    }
    if (mx <= 0) mx = 1;

    long double R = 7.0L;
    ifstream rf(argv[3]);
    long double tmp;
    if (rf >> tmp) R = tmp;
    if (!(R > 0)) { cout << "POINTS 0\n"; return 0; }

    long double L = 60.0L * R / (long double)mx;
    long double P;
    if (L <= 60.0L) P = L;
    else {
        long double r = R / (long double)mx;
        P = min((long double)100.0, 60.0L + logl(r));
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
