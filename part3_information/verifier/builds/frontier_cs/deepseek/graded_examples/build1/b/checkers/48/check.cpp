#include <bits/stdc++.h>
using namespace std;

static bool readNumbers(const string &path, vector<double> &out, size_t maxCount) {
    FILE *f = fopen(path.c_str(), "rb");
    if (!f) return false;
    out.clear();
    char buf[1 << 16];
    size_t nread;
    string tok;
    auto flush = [&]() -> bool {
        if (tok.empty()) return true;
        if (out.size() >= maxCount) return false;
        char *end = nullptr;
        errno = 0;
        double v = strtod(tok.c_str(), &end);
        if (errno != 0 || end == tok.c_str() || *end != '\0') return false;
        out.push_back(v);
        tok.clear();
        return true;
    };
    while ((nread = fread(buf, 1, sizeof(buf), f)) > 0) {
        for (size_t i = 0; i < nread; ++i) {
            unsigned char c = (unsigned char)buf[i];
            if (isspace(c)) { if (!flush()) { fclose(f); return false; } }
            else { if (tok.size() > 200) { fclose(f); return false; } tok.push_back((char)c); }
        }
    }
    bool ok = flush();
    fclose(f);
    return ok;
}

static bool readLongLong(const string &path, long long &v) {
    vector<double> t;
    if (!readNumbers(path, t, 1) || t.empty()) return false;
    if (!isfinite(t[0])) return false;
    v = (long long)llround(t[0]);
    return true;
}

int main(int argc, char **argv) {
    if (argc < 4) { printf("POINTS 0\n"); return 0; }
    long long n;
    if (!readLongLong(argv[1], n)) { printf("POINTS 0\n"); return 0; }
    if (n < 2 || n > 200000) { printf("POINTS 0\n"); return 0; }

    vector<double> out;
    if (!readNumbers(argv[2], out, (size_t)(3 * n))) { printf("POINTS 0\n"); return 0; }
    if ((long long)out.size() != 3 * n) { printf("POINTS 0\n"); return 0; }
    vector<array<double,3>> c((size_t)n);
    for (long long i = 0; i < n; ++i) {
        double x = out[(size_t)(3*i)], y = out[(size_t)(3*i+1)], z = out[(size_t)(3*i+2)];
        if (!isfinite(x) || !isfinite(y) || !isfinite(z)) { printf("POINTS 0\n"); return 0; }
        if (x < -1e-12 || x > 1+1e-12 || y < -1e-12 || y > 1+1e-12 || z < -1e-12 || z > 1+1e-12)
            { printf("POINTS 0\n"); return 0; }
        c[(size_t)i] = {x,y,z};
    }

    double bound = 1e300;
    for (auto &p : c) {
        double m = min(min(p[0], 1.0-p[0]), min(min(p[1],1.0-p[1]), min(p[2],1.0-p[2])));
        bound = min(bound, m);
    }
    double mind2 = 1e300;
    for (long long i = 0; i < n; ++i) {
        double x = c[(size_t)i][0], y = c[(size_t)i][1], z = c[(size_t)i][2];
        for (long long j = i + 1; j < n; ++j) {
            double dx = x - c[(size_t)j][0];
            double dy = y - c[(size_t)j][1];
            double dz = z - c[(size_t)j][2];
            double d2 = dx*dx + dy*dy + dz*dz;
            if (d2 < mind2) mind2 = d2;
        }
    }
    double rho = bound;
    if (mind2 < 1e299) rho = min(rho, 0.5 * sqrt(mind2));

    long long k = 0;
    while ((k + 1) * (k + 1) * (k + 1) < n) ++k;
    if (k * k * k < n) ++k;
    double B = 1.0 / (2.0 * (double)k);
    double R = cbrt(1.0 / (4.0 * sqrt(2.0) * (double)n));

    double P;
    if (R <= B + 1e-15) {
        P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
    } else {
        double L = 60.0 * max(0.0, (rho - B) / (R - B));
        if (L <= 60.0) P = L;
        else if (rho <= 0.0) P = 0.0;
        else P = min(100.0, 60.0 + log(rho / R));
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
