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
    int n;
    long long x;
    if (!(in >> n >> x) || n < 1) { done(0); return 0; }
    vector<long long> t(n);
    for (auto &v : t) if (!(in >> v)) { done(0); return 0; }

    long long claimed;
    if (!(out >> claimed)) { done(0); return 0; }
    vector<long long> diff(n + 1, 0);
    for (int k = 0; k < 10; ++k) {
        long long l, r, d;
        if (!(out >> l >> r >> d)) { done(0); return 0; }
        if (l < 1 || l > n || r < l || r > n || d < -x || d > x) { done(0); return 0; }
        diff[l - 1] += d;
        diff[r] -= d;
    }
    string extra;
    if (out >> extra) { done(0); return 0; }

    vector<long long> tails;
    tails.reserve(n);
    long long add = 0;
    for (int i = 0; i < n; ++i) {
        add += diff[i];
        long long v = t[i] + add;
        auto it = lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long len = (long long)tails.size();
    if (claimed != len) { done(0); return 0; }

    double p;
    if (len == 0) p = 0;
    else {
        double low = 100.0 * (double)len / (double)n;
        if (low <= 60.0) p = low;
        else {
            double a = 0.6 * (double)n;
            double r = (double)len / a;
            p = 60.0 + log(r);
        }
    }
    done(p);
    return 0;
}
