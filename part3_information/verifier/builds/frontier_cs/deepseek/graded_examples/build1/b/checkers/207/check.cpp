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

static bool readNums(const string &path, vector<long double> &out, size_t maxCount) {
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
        long double v = strtold(tok.c_str(), &end);
        if (errno != 0 || end == tok.c_str() || *end != '\0') return false;
        out.push_back(v);
        tok.clear();
        return true;
    };
    while ((nread = fread(buf, 1, sizeof(buf), f)) > 0) {
        for (size_t i = 0; i < nread; ++i) {
            unsigned char c = (unsigned char)buf[i];
            if (isspace(c)) { if (!flush()) { fclose(f); return false; } }
            else { if (tok.size() > 80) { fclose(f); return false; } tok.push_back((char)c); }
        }
    }
    bool ok = flush();
    fclose(f);
    return ok;
}

int main(int argc, char **argv) {
    if (argc < 4) { printf("POINTS 0\n"); return 0; }
    vector<long long> in;
    if (!readInts(argv[1], in, 2000000) || in.size() < 2) { printf("POINTS 0\n"); return 0; }
    long long N = in[0];
    if (N < 1 || N > 200000) { printf("POINTS 0\n"); return 0; }
    if ((long long)in.size() < 1 + N + 1) { printf("POINTS 0\n"); return 0; }
    vector<int> S((size_t)N);
    for (long long i = 0; i < N; ++i) {
        long long v = in[1 + i];
        if (v < 0 || v >= N) { printf("POINTS 0\n"); return 0; }
        S[(size_t)i] = (int)v;
    }
    long long M = in[1 + N];
    if (M < 0 || M > 600000) { printf("POINTS 0\n"); return 0; }
    if ((long long)in.size() < 2 + N + 2 * M) { printf("POINTS 0\n"); return 0; }
    vector<pair<int,int>> js((size_t)M);
    for (long long k = 0; k < M; ++k) {
        long long a = in[2 + N + 2*k], b = in[3 + N + 2*k];
        if (a < 0 || a >= N || b < 0 || b >= N) { printf("POINTS 0\n"); return 0; }
        js[(size_t)k] = {(int)a,(int)b};
    }

    vector<long double> ref;
    long double B = 0, H = 0;
    if (!readNums(argv[3], ref, 2) || ref.size() < 2) { printf("POINTS 0\n"); return 0; }
    B = ref[0]; H = ref[1];
    if (!(isfinite((double)B)) || !(isfinite((double)H)) || B <= 0 || H <= 0 || B <= H)
        { printf("POINTS 0\n"); return 0; }

    vector<long long> out;
    size_t maxOut = (size_t)(1 + 2 * M + 1);
    if (!readInts(argv[2], out, maxOut)) { printf("POINTS 0\n"); return 0; }
    if (out.empty()) { printf("POINTS 0\n"); return 0; }
    long long R = out[0];
    if (R < 0 || R > M) { printf("POINTS 0\n"); return 0; }
    if (out.size() != (size_t)(2 + 2 * R)) { printf("POINTS 0\n"); return 0; }
    long long printedV = out[1 + 2 * R];

    vector<int> arr = S;
    long long sumDist = 0;
    for (long long k = 0; k < R; ++k) {
        int a = js[(size_t)k].first, b = js[(size_t)k].second;
        swap(arr[(size_t)a], arr[(size_t)b]);
        long long u = out[1 + 2*k], v = out[2 + 2*k];
        if (u < 0 || u >= N || v < 0 || v >= N) { printf("POINTS 0\n"); return 0; }
        sumDist += llabs(u - v);
        swap(arr[(size_t)u], arr[(size_t)v]);
    }
    for (long long i = 0; i < N; ++i)
        if (arr[(size_t)i] != i) { printf("POINTS 0\n"); return 0; }
    __int128 V = (__int128)R * (__int128)sumDist;
    if ((__int128)printedV != V) { printf("POINTS 0\n"); return 0; }

    long double P;
    if (V == 0) P = 100.0L;
    else {
        long double low = 60.0L * max((long double)0.0L, (B - (long double)V) / (B - H));
        if (low <= 60.0L) P = max((long double)0.0L, low);
        else {
            long double r = H / (long double)V;
            P = min((long double)100.0L, 60.0L + logl(r));
        }
    }
    if (!(P >= 0.0L)) P = 0.0L;
    if (P > 100.0L) P = 100.0L;
    printf("POINTS %.10f\n", (double)P);
    return 0;
}
