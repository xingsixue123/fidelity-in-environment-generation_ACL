#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

using namespace std;

static void fail() {
    cout << "POINTS 0\n";
    exit(0);
}

int main(int argc, char **argv) {
    if (argc != 4) fail();
    ifstream in(argv[1]), out(argv[2]), ref(argv[3]);
    if (!in || !out || !ref) fail();
    int n;
    if (!(in >> n) || n < 2 || n > 1000) fail();
    string extra;
    if (in >> extra) fail();

    long double claimed;
    vector<long double> x(n), y(n), z(n);
    if (!(out >> claimed) || !isfinite((double)claimed) || claimed < 0) fail();
    for (int i = 0; i < n; ++i) {
        if (!(out >> x[i] >> y[i] >> z[i])) fail();
        if (!isfinite((double)x[i]) || !isfinite((double)y[i]) || !isfinite((double)z[i])) fail();
    }
    for (int i = 0; i < n; ++i) {
        long double norm = sqrtl(x[i] * x[i] + y[i] * y[i] + z[i] * z[i]);
        if (norm > 1.0L + 1e-9L) fail();
    }
    long double actualSquared = numeric_limits<long double>::infinity();
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            long double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            actualSquared = min(actualSquared, dx * dx + dy * dy + dz * dz);
        }
    }
    long double actual = sqrtl(actualSquared);
    if (out >> extra) fail();
    if (fabsl(claimed - actual) > 1e-6L * max({1.0L, fabsl(claimed), actual})) fail();

    long double reference;
    if (!(ref >> reference) || !isfinite((double)reference) || reference <= 0) fail();

    long double ratio = claimed / reference, lower = 60.0L * ratio;
    long double points = (lower <= 60.0L) ? lower : min(100.0L, 60.0L + logl(ratio));
    points = max(0.0L, min(100.0L, points));
    cout << "POINTS " << fixed << setprecision(10) << (double)points << '\n';
}
