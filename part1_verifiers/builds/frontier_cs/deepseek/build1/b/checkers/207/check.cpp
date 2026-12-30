#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    try {
        error_code ec; auto szf = filesystem::file_size(argv[2], ec);
        if (!ec && szf > 64ull * 1024 * 1024) { cout << "POINTS 0\n"; return 0; }
    } catch (...) {}

    ifstream in(argv[1]);
    int n;
    if (!(in >> n) || n < 1) { cout << "POINTS 0\n"; return 0; }
    vector<int> a(n);
    for (int i = 0; i < n; ++i) if (!(in >> a[i])) { cout << "POINTS 0\n"; return 0; }
    int m;
    if (!(in >> m) || m < 0) { cout << "POINTS 0\n"; return 0; }
    vector<pair<int,int>> jerry(m);
    for (int i = 0; i < m; ++i) {
        if (!(in >> jerry[i].first >> jerry[i].second)) { cout << "POINTS 0\n"; return 0; }
    }

    ifstream out(argv[2]);
    long long R;
    if (!(out >> R) || R < 0 || R > m) { cout << "POINTS 0\n"; return 0; }
    long long sumCost = 0;
    for (long long k = 0; k < R; ++k) {
        int x = jerry[(size_t)k].first, y = jerry[(size_t)k].second;
        if (x < 0 || x >= n || y < 0 || y >= n) { cout << "POINTS 0\n"; return 0; }
        swap(a[x], a[y]);
        long long u, v;
        if (!(out >> u >> v) || u < 0 || u >= n || v < 0 || v >= n) {
            cout << "POINTS 0\n"; return 0;
        }
        swap(a[(size_t)u], a[(size_t)v]);
        sumCost += llabs(u - v);
    }
    long long reportedV;
    if (!(out >> reportedV) || reportedV < 0) { cout << "POINTS 0\n"; return 0; }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }
    for (int i = 0; i < n; ++i) if (a[i] != i) { cout << "POINTS 0\n"; return 0; }
    __int128 calcV = (__int128)R * sumCost;
    if ((__int128)reportedV != calcV) { cout << "POINTS 0\n"; return 0; }

    long double V = (long double)calcV;
    if (V == 0.0L) { cout << "POINTS 100\n"; return 0; }

    // Reference file: B H.  With the official answer file unavailable, the
    // supplied references are a conservative universal upper bracket.
    long double B = 2e17L, H = 1e17L;
    ifstream rf(argv[3]);
    long double rb, rh;
    if (rf >> rb >> rh) { B = rb; H = rh; }
    if (!(B > H) || !(H > 0)) { cout << "POINTS 0\n"; return 0; }

    long double low = 60.0L * max((long double)0.0, (B - V) / (B - H));
    long double P;
    if (low <= 60.0L) P = low;
    else {
        long double r = H / V;
        P = min((long double)100.0, 60.0L + logl(r));
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
