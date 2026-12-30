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
    vector<double> x(n), y(n), z(n);
    for (int i = 0; i < n; ++i) {
        double a, b, c;
        if (!(out >> a >> b >> c)) { cout << "POINTS 0\n"; return 0; }
        if (!isfinite(a) || !isfinite(b) || !isfinite(c)) { cout << "POINTS 0\n"; return 0; }
        if (a < -1e-12 || a > 1.0 + 1e-12 ||
            b < -1e-12 || b > 1.0 + 1e-12 ||
            c < -1e-12 || c > 1.0 + 1e-12) {
            cout << "POINTS 0\n"; return 0;
        }
        x[i] = min(1.0, max(0.0, a));
        y[i] = min(1.0, max(0.0, b));
        z[i] = min(1.0, max(0.0, c));
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }

    // The official test set has n <= 4096.  Avoid an accidental quadratic blowup
    // on a malicious huge input while not affecting normal cases.
    if (n > 30000) { cout << "POINTS 0\n"; return 0; }

    double rho = 1e100;
    for (int i = 0; i < n; ++i) {
        rho = min(rho, min({x[i], 1.0 - x[i], y[i], 1.0 - y[i], z[i], 1.0 - z[i]}));
    }
    double mind2 = 1e100;
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < mind2) mind2 = d2;
        }
    }
    if (n >= 2) rho = min(rho, 0.5 * sqrt(max(0.0, mind2)));
    if (rho < 0 && rho > -1e-14) rho = 0;
    if (!(rho >= 0)) { cout << "POINTS 0\n"; return 0; }

    long double B = 0.0L, R = 0.0L;
    ifstream rf(argv[3]);
    if (!(rf >> B >> R)) { cout << "POINTS 0\n"; return 0; }

    long double P;
    if (R <= B + 1e-15L) {
        P = ((long double)rho + 1e-18L >= R ? 60.0L : 0.0L);
    } else {
        long double low = 60.0L * max((long double)0.0,
                             ((long double)rho - B) / (R - B));
        if (low <= 60.0L) P = low;
        else {
            long double r = (long double)rho / R;
            P = min((long double)100.0, 60.0L + logl(r));
        }
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
