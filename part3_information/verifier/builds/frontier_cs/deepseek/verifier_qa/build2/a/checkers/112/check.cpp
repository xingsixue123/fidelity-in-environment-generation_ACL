#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f; int c;
    Scanner(FILE* f_) : f(f_), c(-2) {}
    int get() { if (c == -2) c = fgetc(f); int r = c; c = fgetc(f); return r; }
    bool nextDouble(double &v) {
        int ch; do { ch = get(); } while (ch != EOF && isspace(ch));
        if (ch == EOF) return false;
        string s;
        while (ch != EOF && !isspace(ch)) {
            s.push_back((char)ch); ch = get();
            if (s.size() > 200) return false;
        }
        char* endp = nullptr;
        v = strtod(s.c_str(), &endp);
        return endp && *endp == '\0';
    }
    bool nextInt(long long &v) {
        double d;
        if (!nextDouble(d) || !isfinite(d)) return false;
        if (d < -9e18 || d > 9e18) return false;
        long long x = (long long)llround(d);
        if (fabs(d - (double)x) > 1e-9) return false;
        v = x; return true;
    }
    bool allWhitespace() {
        while (c != EOF) { if (!isspace(c)) return false; c = fgetc(f); }
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 4) return 1;
    FILE* fi = fopen(argv[1], "rb"); FILE* fo = fopen(argv[2], "rb");
    if (!fi || !fo) { printf("POINTS 0\n"); return 0; }
    Scanner in(fi), out(fo);
    long long n;
    if (!in.nextInt(n) || n < 1 || n > 1000) { printf("POINTS 0\n"); return 0; }
    double X;
    if (!out.nextDouble(X) || !isfinite(X) || X < 0) { printf("POINTS 0\n"); return 0; }
    vector<double> x(n), y(n), z(n);
    for (long long i = 0; i < n; ++i) {
        if (!out.nextDouble(x[i]) || !out.nextDouble(y[i]) || !out.nextDouble(z[i])) { printf("POINTS 0\n"); return 0; }
        if (!isfinite(x[i]) || !isfinite(y[i]) || !isfinite(z[i])) { printf("POINTS 0\n"); return 0; }
        double d2 = x[i] * x[i] + y[i] * y[i] + z[i] * z[i];
        if (d2 > 1.0 + 1e-9) { printf("POINTS 0\n"); return 0; }
    }
    if (!out.allWhitespace()) { printf("POINTS 0\n"); return 0; }

    double actual = 1e300;
    for (long long i = 0; i < n; ++i) {
        for (long long j = i + 1; j < n; ++j) {
            double dx = x[i] - x[j], dy = y[i] - y[j], dz = z[i] - z[j];
            double d2 = dx * dx + dy * dy + dz * dz;
            if (d2 < actual) actual = d2;
        }
    }
    actual = (n >= 2) ? sqrt(max(0.0, actual)) : 0.0;
    double tol = 1e-6 * max(1.0, max(fabs(actual), fabs(X)));
    if (fabs(X - actual) > tol) { printf("POINTS 0\n"); return 0; }

    FILE* fr = fopen(argv[3], "rb");
    if (!fr) { fprintf(stderr, "missing reference file\n"); return 2; }
    Scanner ref(fr);
    double R;
    if (!ref.nextDouble(R) || !isfinite(R) || R <= 0) { fprintf(stderr, "invalid reference value\n"); return 2; }
    fclose(fr);

    double ratio = X / R;
    double P;
    if (X == 0.0) P = 0.0;
    else if (ratio <= 1.0) P = 60.0 * ratio;
    else P = min(100.0, 60.0 + log(ratio));
    if (!isfinite(P)) P = 0.0;
    P = max(0.0, min(100.0, P));
    printf("POINTS %.10f\n", P);
    return 0;
}
