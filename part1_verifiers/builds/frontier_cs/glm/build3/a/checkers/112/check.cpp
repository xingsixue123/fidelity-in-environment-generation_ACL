#include <bits/stdc++.h>
using namespace std;

static bool parseReal(const string &s, long double &x) {
    if (s.empty() || s.size() > 40) return false;
    const char *c = s.c_str();
    char *end = nullptr;
    x = strtold(c, &end);
    if (end == c || *end != '\0') return false;
    return isfinite(x);
}

static void print_points(double p) {
    p = max(0.0, min(100.0, p));
    cout << fixed << setprecision(6) << p << std::endl;
    cout.flush();
}

int main(int argc, char **argv) {
    if (argc != 4) { print_points(0); return 0; }
    ifstream in(argv[1]), out(argv[2]), ref(argv[3]);
    if (!in || !out || !ref) { print_points(0); return 0; }
    long long n;
    if (!(in >> n) || n < 2 || n > 1000) { print_points(0); return 0; }
    string token;
    if (!(out >> token)) { print_points(0); return 0; }
    long double claimed;
    if (!parseReal(token, claimed) || claimed < 0 || claimed > 2.1L) { print_points(0); return 0; }
    vector<array<long double,3>> pts(n);
    for (int i = 0; i < n; i++) {
        for (int j = 0; j < 3; j++) {
            if (!(out >> token)) { print_points(0); return 0; }
            if (!parseReal(token, pts[i][j]) || fabsl(pts[i][j]) > 1.1L) { print_points(0); return 0; }
        }
    }
    if (out >> token) { print_points(0); return 0; }

    const long double tolNorm = 1e-9L;
    for (auto &p : pts) {
        long double norm2 = p[0]*p[0] + p[1]*p[1] + p[2]*p[2];
        if (norm2 > 1.0L + tolNorm && sqrtl(norm2) > 1.0L + tolNorm) { print_points(0); return 0; }
    }
    long double actual = 10.0L;
    for (int i = 0; i < n; i++) for (int j = i + 1; j < n; j++) {
        long double dx = pts[i][0] - pts[j][0];
        long double dy = pts[i][1] - pts[j][1];
        long double dz = pts[i][2] - pts[j][2];
        actual = min(actual, sqrtl(dx*dx + dy*dy + dz*dz));
    }
    long double diff = fabsl(claimed - actual);
    long double tol = 1e-6L * max({1.0L, fabsl(claimed), fabsl(actual)});
    if (diff > tol) { print_points(0); return 0; }

    long double R;
    if (!(ref >> R) || R <= 0.0L) { print_points(0); return 0; }
    long double L = 60.0L * claimed / R;
    double points;
    if (L <= 60.0L) points = (double)L;
    else points = min(100.0, 60.0 + (double)logl(claimed / R));
    print_points(points);
    return 0;
}
