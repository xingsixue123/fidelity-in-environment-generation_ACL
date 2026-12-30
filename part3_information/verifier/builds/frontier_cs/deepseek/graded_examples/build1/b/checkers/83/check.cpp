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
    if (!readInts(argv[1], in, 2) || in.empty()) { printf("POINTS 0\n"); return 0; }
    long long n = in[0];
    if (n < 1 || n > 1000000) { printf("POINTS 0\n"); return 0; }

    vector<long long> ref;
    long long R = 7;
    if (readInts(argv[3], ref, 1) && !ref.empty()) R = ref[0];
    if (R <= 0) { printf("POINTS 0\n"); return 0; }

    vector<long long> f;
    if (!readInts(argv[2], f, (size_t)n)) { printf("POINTS 0\n"); return 0; }
    if ((long long)f.size() != n) { printf("POINTS 0\n"); return 0; }
    for (long long v : f) if (v != 1 && v != -1) { printf("POINTS 0\n"); return 0; }
    if (f[0] != 1) { printf("POINTS 0\n"); return 0; }

    // smallest prime factor sieve
    vector<int> spf((size_t)n + 1, 0);
    for (int i = 2; (long long)i * i <= n; ++i) {
        if (spf[i] == 0) {
            for (long long j = (long long)i * i; j <= n; j += i)
                if (spf[(size_t)j] == 0) spf[(size_t)j] = i;
        }
    }
    for (long long i = 2; i <= n; ++i) {
        int p = spf[(size_t)i];
        if (p == 0) p = (int)i; // prime
        long long j = i / p;
        if (f[(size_t)(i - 1)] != f[(size_t)(p - 1)] * f[(size_t)(j - 1)]) {
            printf("POINTS 0\n");
            return 0;
        }
    }

    long long pref = 0, M = 0;
    for (long long v : f) { pref += v; M = max(M, llabs(pref)); }
    if (M == 0) { printf("POINTS 100\n"); return 0; }

    double low = 60.0 * (double)R / (double)M;
    double P;
    if (low <= 60.0) P = max(0.0, low);
    else P = min(100.0, 60.0 + log((double)R / (double)M));
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
