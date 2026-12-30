#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f = nullptr;
    static const int BUF = 1 << 16;
    vector<char> buf;
    int idx = 0, sz = 0;
    Scanner(const char* path) { f = fopen(path, "rb"); buf.resize(BUF); }
    ~Scanner() { if (f) fclose(f); }
    int getChar() {
        if (!f) return -1;
        if (idx >= sz) { sz = (int)fread(buf.data(), 1, BUF, f); idx = 0; if (sz <= 0) return -1; }
        return (unsigned char)buf[idx++];
    }
    bool nextToken(string& s, int maxlen = 256) {
        s.clear(); int c;
        do { c = getChar(); if (c < 0) return false; } while (isspace(c));
        bool over = false;
        while (c >= 0 && !isspace(c)) {
            if ((int)s.size() < maxlen) s.push_back((char)c); else over = true;
            c = getChar();
        }
        if (over) s.push_back('!');
        return true;
    }
    bool nextLong(long long& v) {
        string s; if (!nextToken(s, 80)) return false;
        errno = 0; char* e = nullptr; v = strtoll(s.c_str(), &e, 10);
        return !errno && e == s.c_str() + s.size() && !s.empty();
    }
    bool nextDouble(double& v) {
        string s; if (!nextToken(s, 256)) return false;
        errno = 0; char* e = nullptr; v = strtod(s.c_str(), &e);
        return !errno && e == s.c_str() + s.size() && !s.empty() && isfinite(v);
    }
    bool hasExtra() { string s; return nextToken(s, 256); }
};

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    Scanner in(argv[1]);
    long long n64;
    if (!in.nextLong(n64) || n64 < 1 || n64 > 1000000) { printf("POINTS 0\n"); return 0; }
    int n = (int)n64;
    Scanner out(argv[2]);
    vector<double> X(n), Y(n), Z(n);
    bool ok = true;
    for (int i = 0; i < n; i++) {
        if (!out.nextDouble(X[i]) || !out.nextDouble(Y[i]) || !out.nextDouble(Z[i])) { ok = false; break; }
        const double tol = 1e-12;
        if (X[i] < -tol || X[i] > 1.0 + tol || Y[i] < -tol || Y[i] > 1.0 + tol || Z[i] < -tol || Z[i] > 1.0 + tol) { ok = false; break; }
    }
    if (ok && out.hasExtra()) ok = false;
    if (!ok) { printf("POINTS 0\n"); return 0; }
    for (int i = 0; i < n; i++) {
        X[i] = min(1.0, max(0.0, X[i]));
        Y[i] = min(1.0, max(0.0, Y[i]));
        Z[i] = min(1.0, max(0.0, Z[i]));
    }

    double mind2 = 1e300;
    for (int i = 0; i < n; i++) {
        for (int j = i + 1; j < n; j++) {
            double dx = X[i] - X[j], dy = Y[i] - Y[j], dz = Z[i] - Z[j];
            double d2 = dx*dx + dy*dy + dz*dz;
            if (d2 < mind2) mind2 = d2;
        }
    }
    double rb = 1e300;
    for (int i = 0; i < n; i++) {
        double d = min(min(X[i], 1.0 - X[i]), min(min(Y[i], 1.0 - Y[i]), min(Z[i], 1.0 - Z[i])));
        if (d < rb) rb = d;
    }
    double rho = (n == 1) ? rb : min(0.5 * sqrt(mind2), rb);

    // Baseline grid diameter d: smallest d with d^3 >= n.
    long long d = 1;
    while (d * d * d < (long long)n) d++;
    double B = 1.0 / (2.0 * (double)d);
    double R = B;

    Scanner ref(argc >= 4 ? argv[3] : "/dev/null");
    double rb_in, rr_in;
    if (ref.nextDouble(rb_in) && ref.nextDouble(rr_in)) {
        B = rb_in;
        R = rr_in;
    }

    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * max(0.0, (rho - B) / (R - B));
        if (L <= 60.0) {
            P = L;
        } else {
            double r = rho / R;
            P = 60.0 + log(r);
        }
    }
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
