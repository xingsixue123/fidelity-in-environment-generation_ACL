#include <bits/stdc++.h>
using namespace std;

static const long long MAX_BYTES = 64LL * 1024 * 1024;

static bool readAll(const string& path, string& out) {
    ifstream f(path, ios::binary);
    if (!f) return false;
    f.seekg(0, ios::end);
    long long sz = (long long)f.tellg();
    if (sz < 0 || sz > MAX_BYTES) return false;
    f.seekg(0, ios::beg);
    out.resize((size_t)sz);
    if (sz > 0) f.read(&out[0], sz);
    return (bool)f;
}

static vector<string> splitWs(const string& s, size_t maxTokens) {
    vector<string> r;
    size_t i = 0, n = s.size();
    while (i < n) {
        while (i < n && (unsigned char)s[i] <= ' ') ++i;
        if (i >= n) break;
        size_t j = i;
        while (j < n && (unsigned char)s[j] > ' ') ++j;
        if (r.size() >= maxTokens) return {};
        r.emplace_back(s.substr(i, j - i));
        i = j;
    }
    return r;
}

static bool isIntTok(const string& s) {
    if (s.empty()) return false;
    size_t i = 0;
    if (s[0] == '-') {
        i = 1;
        if (i == s.size()) return false;
        if (s[i] == '0') return false;
    } else if (s[0] == '0') {
        return s.size() == 1;
    }
    for (size_t j = i; j < s.size(); ++j)
        if (s[j] < '0' || s[j] > '9') return false;
    return true;
}

static bool parseInt(const string& s, long long& v) {
    if (!isIntTok(s)) return false;
    bool neg = s[0] == '-';
    size_t i = neg ? 1 : 0;
    unsigned long long x = 0;
    const unsigned long long LIM = neg ? (unsigned long long)LLONG_MAX + 1ULL : (unsigned long long)LLONG_MAX;
    for (; i < s.size(); ++i) {
        unsigned d = (unsigned)(s[i] - '0');
        if (x > (LIM - d) / 10ULL) return false;
        x = x * 10ULL + d;
    }
    if (neg) v = (x == (unsigned long long)LLONG_MAX + 1ULL) ? LLONG_MIN : -(long long)x;
    else v = (long long)x;
    return true;
}

static bool parseReal(const string& s, double& out) {
    size_t i = 0, n = s.size();
    if (n == 0) return false;
    if (s[i] == '+' || s[i] == '-') ++i;
    bool db = false, da = false;
    while (i < n && s[i] >= '0' && s[i] <= '9') { db = true; ++i; }
    if (i < n && s[i] == '.') {
        ++i;
        while (i < n && s[i] >= '0' && s[i] <= '9') { da = true; ++i; }
    }
    if (!db && !da) return false;
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        ++i;
        if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
        bool ed = false;
        while (i < n && s[i] >= '0' && s[i] <= '9') { ed = true; ++i; }
        if (!ed) return false;
    }
    if (i != n) return false;
    char* endp = nullptr;
    errno = 0;
    double v = strtod(s.c_str(), &endp);
    if (endp != s.c_str() + s.size()) return false;
    if (!isfinite(v)) return false;
    out = v;
    return true;
}

static double round12(double v) {
    long double x = (long double)v * 1.0e12L;
    long double r = floorl(x + 0.5L);
    return (double)(r / 1.0e12L);
}

static long long ceilCbrt(long long n) {
    long long k = (long long)llround(cbrt((double)n));
    if (k < 1) k = 1;
    while (k * k * k < n) ++k;
    while ((k - 1) * (k - 1) * (k - 1) >= n) --k;
    return k;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    try {
        if (argc < 3) { printf("POINTS 0.0000000000\n"); return 0; }
        string inpath = argv[1], outpath = argv[2];
        string inData, outData;
        if (!readAll(inpath, inData) || !readAll(outpath, outData)) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        auto it = splitWs(inData, 64);
        if (it.size() != 1) { printf("POINTS 0.0000000000\n"); return 0; }
        long long n;
        if (!parseInt(it[0], n) || n < 1 || n > 1000000) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        auto ot = splitWs(outData, 3000010);
        if (ot.size() != (size_t)(3 * n)) {
            printf("POINTS 0.0000000000\n"); return 0;
        }
        vector<double> X(n), Y(n), Z(n);
        for (long long i = 0; i < n; ++i) {
            double x, y, z;
            if (!parseReal(ot[3 * i], x) ||
                !parseReal(ot[3 * i + 1], y) ||
                !parseReal(ot[3 * i + 2], z)) {
                printf("POINTS 0.0000000000\n"); return 0;
            }
            if (x < -1e-12 || x > 1.0 + 1e-12 ||
                y < -1e-12 || y > 1.0 + 1e-12 ||
                z < -1e-12 || z > 1.0 + 1e-12) {
                printf("POINTS 0.0000000000\n"); return 0;
            }
            X[i] = x; Y[i] = y; Z[i] = z;
        }

        double rho = 1e300;
        for (long long i = 0; i < n; ++i) {
            rho = min(rho, min(min(X[i], 1.0 - X[i]), min(min(Y[i], 1.0 - Y[i]), min(Z[i], 1.0 - Z[i]))));
        }
        for (long long i = 0; i < n; ++i) {
            for (long long j = i + 1; j < n; ++j) {
                double dx = X[i] - X[j], dy = Y[i] - Y[j], dz = Z[i] - Z[j];
                double d = sqrt(dx * dx + dy * dy + dz * dz);
                rho = min(rho, 0.5 * d);
            }
        }

        long long k = ceilCbrt(n);
        double B = round12(1.0 / (2.0 * (double)k));
        double R = round12((double)pow(4.0 * sqrt(2.0) * (double)n, -1.0 / 3.0));

        double P;
        if (R <= B + 1e-15) {
            P = (rho + 1e-18 >= R) ? 60.0 : 0.0;
        } else {
            double low = 60.0 * max(0.0, (rho - B) / (R - B));
            if (low <= 60.0) {
                P = max(0.0, low);
            } else {
                if (!(rho > 0.0)) P = 0.0;
                else P = min(100.0, 60.0 + log(rho / R));
            }
        }
        if (!(P >= 0.0)) P = 0.0;
        if (P > 100.0) P = 100.0;
        printf("POINTS %.10f\n", P);
    } catch (...) {
        printf("POINTS 0.0000000000\n");
    }
    return 0;
}
