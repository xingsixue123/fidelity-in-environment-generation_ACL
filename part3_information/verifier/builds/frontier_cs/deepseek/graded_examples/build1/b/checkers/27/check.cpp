#include <bits/stdc++.h>
using namespace std;

static bool readInts(const string &path, vector<long long> &out, size_t maxCount) {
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
        long long v = strtoll(tok.c_str(), &end, 10);
        if (errno != 0 || end == tok.c_str() || *end != '\0') return false;
        out.push_back(v);
        tok.clear();
        return true;
    };
    while ((nread = fread(buf, 1, sizeof(buf), f)) > 0) {
        for (size_t i = 0; i < nread; ++i) {
            unsigned char c = (unsigned char)buf[i];
            if (isspace(c)) { if (!flush()) { fclose(f); return false; } }
            else { if (tok.size() > 40) { fclose(f); return false; } tok.push_back((char)c); }
        }
    }
    bool ok = flush();
    fclose(f);
    return ok;
}

int main(int argc, char **argv) {
    if (argc < 4) { printf("POINTS 0\n"); return 0; }
    vector<long long> in;
    if (!readInts(argv[1], in, 3) || in.size() < 2) { printf("POINTS 0\n"); return 0; }
    long long n = in[0], m = in[1];
    if (n < 1 || m < 1 || n > 1000000000LL || m > 1000000000LL || (__int128)n * m > 100000)
        { printf("POINTS 0\n"); return 0; }

    long long total = n * m;
    vector<long long> out;
    if (!readInts(argv[2], out, (size_t)(1 + 2 * total))) { printf("POINTS 0\n"); return 0; }
    if (out.empty()) { printf("POINTS 0\n"); return 0; }
    long long k = out[0];
    if (k < 0 || k > total) { printf("POINTS 0\n"); return 0; }
    if ((long long)out.size() != 1 + 2 * k) { printf("POINTS 0\n"); return 0; }

    // Work in the orientation with fewer rows, so at most sqrt(1e5) rows.
    bool transposed = n > m;
    long long R = min(n, m), C = max(n, m);
    vector<vector<int>> rows((size_t)R);
    unordered_set<long long> seen;
    seen.reserve((size_t)k * 2 + 10);
    for (long long i = 0; i < k; ++i) {
        long long r = out[1 + 2 * i], c = out[2 + 2 * i];
        if (r < 1 || r > n || c < 1 || c > m) { printf("POINTS 0\n"); return 0; }
        long long rr = transposed ? c : r;
        long long cc = transposed ? r : c;
        long long key = (rr - 1) * C + cc;
        if (!seen.insert(key).second) { printf("POINTS 0\n"); return 0; }
        rows[(size_t)(rr - 1)].push_back((int)cc);
    }
    for (auto &v : rows) {
        sort(v.begin(), v.end());
        for (size_t i = 1; i < v.size(); ++i)
            if (v[i] == v[i - 1]) { printf("POINTS 0\n"); return 0; }
    }
    for (size_t i = 0; i < rows.size(); ++i) {
        for (size_t j = i + 1; j < rows.size(); ++j) {
            const auto &a = rows[i];
            const auto &b = rows[j];
            size_t p = 0, q = 0; int common = 0;
            while (p < a.size() && q < b.size() && common < 2) {
                if (a[p] == b[q]) { ++common; ++p; ++q; }
                else if (a[p] < b[q]) ++p;
                else ++q;
            }
            if (common >= 2) { printf("POINTS 0\n"); return 0; }
        }
    }

    long double nn = n, mm = m;
    long double U = floor(min(min(nn * sqrtl(mm) + mm, mm * sqrtl(nn) + nn), nn * mm));
    double x = (double)k;
    double u = (double)U;
    double P;
    if (u <= 0.0) P = 0.0;
    else {
        double L = 100.0 * min(1.0, max(0.0, x / (1.5 * u)));
        if (L <= 60.0) P = L;
        else {
            double a = 0.9 * u;
            double r = x / a;
            P = min(100.0, 60.0 + log(r));
        }
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
