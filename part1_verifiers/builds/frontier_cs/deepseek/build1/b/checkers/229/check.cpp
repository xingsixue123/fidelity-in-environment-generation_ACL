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
    long long n, x;
    if (!(in >> n >> x) || n < 1 || x < 0) { cout << "POINTS 0\n"; return 0; }
    vector<long long> t(n);
    for (long long i = 0; i < n; ++i) if (!(in >> t[i])) { cout << "POINTS 0\n"; return 0; }

    ifstream out(argv[2]);
    long long claimed;
    if (!(out >> claimed)) { cout << "POINTS 0\n"; return 0; }
    vector<long long> diff(n + 2, 0);
    for (int k = 0; k < 10; ++k) {
        long long l, r, d;
        if (!(out >> l >> r >> d)) { cout << "POINTS 0\n"; return 0; }
        if (l < 1 || r < l || r > n || d < -x || d > x) { cout << "POINTS 0\n"; return 0; }
        diff[l - 1] += d;
        diff[r] -= d;
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }

    long long run = 0;
    vector<long long> tails;
    tails.reserve(n);
    for (long long i = 0; i < n; ++i) {
        run += diff[i];
        long long v = t[i] + run;
        auto it = lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long len = (long long)tails.size();
    if (claimed != len) { cout << "POINTS 0\n"; return 0; }

    long double low = 100.0L * (long double)len / (long double)n;
    long double P;
    if (low <= 60.0L) {
        P = max((long double)0.0, low);
    } else {
        long double r = (long double)len / (0.6L * (long double)n);
        P = min((long double)100.0, 60.0L + logl(r));
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
