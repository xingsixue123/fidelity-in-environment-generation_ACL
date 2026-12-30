#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    ios::sync_with_stdio(false); cin.tie(nullptr);
    try {
        if (argc < 3) { cout << "POINTS 0\n"; return 0; }
        ifstream in(argv[1]), out(argv[2]);
        int n; if (!(in >> n) || n < 3 || n > 1000) throw 1;
        vector<int> p(n); for (int &v : p) if (!(in >> v)) throw 1;
        long long m; if (!(out >> m) || m < 0 || m > 4LL * n) { cout << "POINTS 0\n"; return 0; }
        for (long long i = 0; i < m; ++i) {
            int x, y; if (!(out >> x >> y) || x <= 0 || y <= 0 || x + y >= n) { cout << "POINTS 0\n"; return 0; }
            vector<int> next;
            next.reserve(n);
            next.insert(next.end(), p.end() - y, p.end());
            next.insert(next.end(), p.begin() + x, p.end() - y);
            next.insert(next.end(), p.begin(), p.begin() + x);
            p.swap(next);
        }
        string extra; if (out >> extra) { cout << "POINTS 0\n"; return 0; }
        if (n >= 4) {
            for (int i = 0; i < n; ++i) if (p[i] != i + 1) { cout << "POINTS 0\n"; return 0; }
        } else {
            in.clear(); in.seekg(0);
            int nn; in >> nn; vector<int> original(nn); for (int &v : original) in >> v;
            if (p[1] != original[1] || min(p[0], p[2]) != min(original[0], original[2]) ||
                max(p[0], p[2]) != max(original[0], original[2]) || p[0] > p[2]) {
                cout << "POINTS 0\n"; return 0;
            }
        }
        double points;
        if (m == 0) points = 100;
        else {
            double low = 60.0 * max(0.0, (4.0 * n - m) / (2.0 * n - 1));
            points = low <= 60 ? low : min(100.0, 60.0 + log((2.0 * n + 1) / m));
        }
        cout << fixed << setprecision(10) << "POINTS " << points << '\n';
    } catch (...) { cout << "POINTS 0\n"; }
}
