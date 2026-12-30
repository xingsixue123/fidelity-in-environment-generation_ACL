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
            if (isspace(c)) {
                if (!flush()) { fclose(f); return false; }
            } else {
                if (tok.size() > 40) { fclose(f); return false; }
                tok.push_back((char)c);
            }
        }
    }
    bool ok = flush();
    fclose(f);
    return ok;
}

int main(int argc, char **argv) {
    if (argc < 4) { printf("POINTS 0\n"); return 0; }
    vector<long long> in;
    if (!readInts(argv[1], in, 2) || in.size() < 1) { printf("POINTS 0\n"); return 0; }
    long long n = in[0];
    if (n < 1 || n > 10000000LL) { printf("POINTS 0\n"); return 0; }

    // Reference size R.  The reference construction has block size
    // B = largest power of two with B^2 <= 2n, and R = min(B, floor(n/B)).
    vector<long long> ref;
    long long R = -1;
    if (readInts(argv[3], ref, 1) && !ref.empty()) R = ref[0];
    if (R <= 0) {
        long long B = 1;
        while (B <= 20000000LL && B * B <= 2 * n) B <<= 1;
        B >>= 1;
        R = min(B, n / B);
    }
    if (R <= 0) { printf("POINTS 0\n"); return 0; }

    // A valid set has at most about sqrt(2^(bits+1)) elements.
    // For n <= 1e7 that is < 6000, so this also protects against huge outputs.
    vector<long long> vals;
    if (!readInts(argv[2], vals, 200001)) { printf("POINTS 0\n"); return 0; }
    if (vals.empty()) { printf("POINTS 0\n"); return 0; }
    long long m = vals[0];
    if (m < 0 || m > 100000) { printf("POINTS 0\n"); return 0; }

    long long minSize = 0;
    while ((minSize + 1) * (minSize + 1) * 2 <= n) ++minSize;
    if (m < minSize) { printf("POINTS 0\n"); return 0; }
    if ((long long)vals.size() != m + 1) { printf("POINTS 0\n"); return 0; }

    // Bound on m from the number of possible XOR values.
    int bits = 0;
    while ((1LL << bits) <= n) ++bits;
    if (bits > 26) { printf("POINTS 0\n"); return 0; }
    long long limit = 7000; // 7000*7000/2 < 2^25
    if (m > limit) { printf("POINTS 0\n"); return 0; }

    unordered_set<long long> present;
    present.reserve((size_t)m * 2 + 10);
    for (long long i = 0; i < m; ++i) {
        long long v = vals[i + 1];
        if (v < 1 || v > n) { printf("POINTS 0\n"); return 0; }
        if (!present.insert(v).second) { printf("POINTS 0\n"); return 0; }
    }

    size_t seenSize = ((size_t)1) << bits;
    vector<unsigned char> seen(seenSize, 0);
    for (long long i = 0; i < m; ++i) {
        long long a = vals[i + 1];
        for (long long j = i + 1; j < m; ++j) {
            long long x = a ^ vals[j + 1];
            if (seen[(size_t)x]) { printf("POINTS 0\n"); return 0; }
            seen[(size_t)x] = 1;
        }
    }

    double X = (double)m;
    double ratio = X / (double)R;
    double low = 60.0 * ratio;
    double P;
    if (low <= 60.0) P = low;
    else P = min(100.0, 60.0 + log(ratio));
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
