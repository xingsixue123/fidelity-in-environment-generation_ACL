#include <bits/stdc++.h>
using namespace std;
static bool number(const string &s, long double &v) {
    try {
        size_t used = 0; v = stold(s, &used);
        return used == s.size() && isfinite(v);
    } catch (...) { return false; }
}
int main(int argc, char **argv) {
    ios::sync_with_stdio(false); cin.tie(nullptr);
    try {
        if (argc < 4) { cout << "POINTS 0\n"; return 0; }
        ifstream in(argv[1]), ref(argv[3]);
        int n; if (!(in >> n) || n < 2 || n > 1000) throw 1;
        long double R; if (!(ref >> R) || !(R > 0) || !isfinite(R)) { cout << "POINTS 0\n"; return 0; }
        ifstream out(argv[2]);
        string token; long double claimed;
        if (!(out >> token) || !number(token, claimed) || claimed < 0) { cout << "POINTS 0\n"; return 0; }
        vector<array<long double,3>> p(n);
        for (auto &pt : p) for (int j = 0; j < 3; ++j) {
            if (!(out >> token) || !number(token, pt[j])) { cout << "POINTS 0\n"; return 0; }
        }
        if (out >> token) { cout << "POINTS 0\n"; return 0; }
        for (auto &pt : p) {
            long double norm = pt[0]*pt[0] + pt[1]*pt[1] + pt[2]*pt[2];
            if (norm > 1 + 1e-9L) { cout << "POINTS 0\n"; return 0; }
        }
        long double best = numeric_limits<long double>::infinity();
        for (int i = 0; i < n; ++i) for (int j = 0; j < i; ++j) {
            long double d = 0;
            for (int z = 0; z < 3; ++z) d += (p[i][z]-p[j][z])*(p[i][z]-p[j][z]);
            best = min(best, d);
        }
        long double actual = sqrtl(best);
        if (fabsl(claimed - actual) > 1e-6L * max(1.0L, fabsl(actual))) { cout << "POINTS 0\n"; return 0; }
        long double low = 60 * claimed / R;
        long double points = low <= 60 ? low : min(100.0L, 60 + logl(claimed / R));
        cout << fixed << setprecision(10) << "POINTS " << double(points) << '\n';
    } catch (...) { cout << "POINTS 0\n"; }
}
