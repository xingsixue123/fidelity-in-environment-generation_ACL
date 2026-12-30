#include <bits/stdc++.h>
using namespace std;

static bool close_enough(long double a, long double b, long double tolerance) {
    return fabsl(a-b) <= tolerance * max((long double)1.0, max(fabsl(a),fabsl(b)));
}

int main(int argc, char **argv) {
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    int n;
    if (!(in >> n) || n < 2 || n > 1000) { cout << "POINTS 0\n"; return 0; }
    ifstream ref(argv[3]);
    long double reference;
    if (!(ref >> reference) || !isfinite(reference) || reference <= 0) { cout << "POINTS 0\n"; return 0; }
    ifstream out(argv[2]);
    string token;
    if (!(out >> token)) { cout << "POINTS 0\n"; return 0; }
    char *end = nullptr;
    errno = 0;
    long double claimed = strtold(token.c_str(), &end);
    if (errno || !end || *end || !isfinite(claimed)) { cout << "POINTS 0\n"; return 0; }
    vector<array<long double,3>> p(n);
    for (int i = 0; i < n; ++i) for (int d = 0; d < 3; ++d) {
        if (!(out >> token)) { cout << "POINTS 0\n"; return 0; }
        end = nullptr; errno = 0;
        p[i][d] = strtold(token.c_str(), &end);
        if (errno || !end || *end || !isfinite(p[i][d])) { cout << "POINTS 0\n"; return 0; }
    }
    if (out >> token) { cout << "POINTS 0\n"; return 0; }
    for (auto &v : p) {
        long double norm = sqrtl(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]);
        if (!close_enough(norm,1.0L,1e-9L) && norm > 1) { cout << "POINTS 0\n"; return 0; }
    }
    long double best = 4;
    for (int i = 0; i < n; ++i) for (int j = 0; j < i; ++j) {
        long double d2 = 0;
        for (int d = 0; d < 3; ++d) d2 += (p[i][d]-p[j][d])*(p[i][d]-p[j][d]);
        best = min(best,d2);
    }
    long double actual = sqrtl(max((long double)0,best));
    if (!close_enough(claimed,actual,1e-6L)) { cout << "POINTS 0\n"; return 0; }
    long double low = 60*claimed/reference;
    long double points = low <= 60 ? max((long double)0,low) : min((long double)100,60+logl(claimed/reference));
    cout << setprecision(12) << "POINTS " << double(points) << '\n';
}
