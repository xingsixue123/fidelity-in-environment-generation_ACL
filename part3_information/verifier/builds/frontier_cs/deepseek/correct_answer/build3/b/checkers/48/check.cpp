#include <bits/stdc++.h>
using namespace std;

static void done(double p) {
    if (!isfinite(p)) p = 0;
    p = max(0.0, min(100.0, p));
    cout << "POINTS " << fixed << setprecision(12) << p << "\n";
}

static bool readDouble(ifstream &f, double &v) {
    string s;
    if (!(f >> s)) return false;
    char *end = nullptr;
    errno = 0;
    v = strtod(s.c_str(), &end);
    return end != s.c_str() && *end == '\0' && isfinite(v);
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { done(0); return 0; }
    ifstream in(argv[1]), out(argv[2]), ref(argc >= 4 ? argv[3] : "");
    int n;
    if (!(in >> n) || n < 1 || n > 20000) { done(0); return 0; }

    vector<array<double,3>> p(n);
    const double TOL = 1e-12;
    for (int i = 0; i < n; ++i) {
        for (int k = 0; k < 3; ++k) {
            double v;
            if (!readDouble(out, v)) { done(0); return 0; }
            if (v < -TOL || v > 1.0 + TOL) { done(0); return 0; }
            p[i][k] = max(0.0, min(1.0, v));
        }
    }
    string extra;
    if (out >> extra) { done(0); return 0; }

    double minBoundary = 1.0;
    for (auto &q : p) {
        minBoundary = min({minBoundary, q[0], q[1], q[2], 1.0 - q[0], 1.0 - q[1], 1.0 - q[2]});
    }
    double minD2 = 1e100;
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            double dx = p[i][0] - p[j][0];
            double dy = p[i][1] - p[j][1];
            double dz = p[i][2] - p[j][2];
            double d2 = dx*dx + dy*dy + dz*dz;
            if (d2 < minD2) minD2 = d2;
        }
    }
    double rho = minBoundary;
    if (n >= 2) rho = min(rho, 0.5 * sqrt(minD2));

    double B = 0.0, R = 0.0;
    bool haveRef = false;
    if (ref) {
        double b, r;
        if (readDouble(ref, b) && readDouble(ref, r)) { B = b; R = r; haveRef = true; }
    }
    if (!haveRef) { B = 0.0; R = 1.0; }

    double score;
    if (R <= B + 1e-15) {
        score = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double low = 60.0 * max(0.0, (rho - B) / (R - B));
        if (low <= 60.0) score = max(0.0, low);
        else score = 60.0 + log(rho / R);
    }
    done(score);
    return 0;
}
