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
    if (!readInts(argv[1], in, 300000) || in.size() < 2) { printf("POINTS 0\n"); return 0; }
    long long n = in[0], x = in[1];
    if (n < 1 || n > 200000 || x < 0 || x > 1000000000LL) { printf("POINTS 0\n"); return 0; }
    if ((long long)in.size() < 2 + n) { printf("POINTS 0\n"); return 0; }
    vector<long long> a((size_t)n);
    for (long long i = 0; i < n; ++i) a[(size_t)i] = in[2 + i];

    vector<long long> out;
    if (!readInts(argv[2], out, 31)) { printf("POINTS 0\n"); return 0; }
    if (out.size() != 31) { printf("POINTS 0\n"); return 0; }
    long long claimed = out[0];
    for (int k = 0; k < 10; ++k) {
        long long l = out[1 + 3 * k], r = out[2 + 3 * k], d = out[3 + 3 * k];
        if (l < 1 || r < 1 || l > r || r > n) { printf("POINTS 0\n"); return 0; }
        if (d < -x || d > x) { printf("POINTS 0\n"); return 0; }
        for (long long i = l - 1; i <= r - 1; ++i) a[(size_t)i] += d;
    }

    vector<long long> tails;
    tails.reserve((size_t)n);
    for (long long v : a) {
        auto it = lower_bound(tails.begin(), tails.end(), v);
        if (it == tails.end()) tails.push_back(v);
        else *it = v;
    }
    long long len = (long long)tails.size();
    if (claimed != len) { printf("POINTS 0\n"); return 0; }

    double P;
    double low = 100.0 * (double)len / (double)n;
    if (low <= 60.0) P = max(0.0, low);
    else {
        double aRef = 0.6 * (double)n;
        P = min(100.0, 60.0 + log((double)len / aRef));
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
