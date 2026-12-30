#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    try {
        error_code ec; auto sz = filesystem::file_size(argv[2], ec);
        if (!ec && sz > 32ull * 1024 * 1024) { cout << "POINTS 0\n"; return 0; }
    } catch (...) {}

    ifstream in(argv[1]);
    int n, m;
    if (!(in >> n >> m) || n < 0 || m < 0) { cout << "POINTS 0\n"; return 0; }
    vector<pair<int,int>> edges(m);
    for (int i = 0; i < m; ++i) {
        int u, v;
        if (!(in >> u >> v) || u < 1 || u > n || v < 1 || v > n) {
            cout << "POINTS 0\n"; return 0;
        }
        edges[i] = {u - 1, v - 1};
    }

    ifstream out(argv[2]);
    vector<char> sel(n, 0);
    long long K = 0;
    for (int i = 0; i < n; ++i) {
        int x;
        if (!(out >> x) || (x != 0 && x != 1)) { cout << "POINTS 0\n"; return 0; }
        sel[i] = (char)x; K += x;
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }
    for (auto [u, v] : edges) if (sel[u] && sel[v]) { cout << "POINTS 0\n"; return 0; }

    long double R = 1.0L;
    ifstream rf(argv[3]);
    long double tmp;
    if (rf >> tmp) R = tmp;
    if (!(R > 0)) { cout << "POINTS 0\n"; return 0; }

    long double low = 60.0L * (long double)K / R;
    long double P;
    if (low <= 60.0L) P = max((long double)0.0, low);
    else {
        long double r = (long double)K / R;
        P = min((long double)100.0, 60.0L + logl(r));
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
