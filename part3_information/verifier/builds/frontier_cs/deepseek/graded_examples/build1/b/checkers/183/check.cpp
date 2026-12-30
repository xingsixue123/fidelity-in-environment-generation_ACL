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
    if (!readInts(argv[1], in, 2000000) || in.size() < 3) { printf("POINTS 0\n"); return 0; }
    long long N = in[0], M = in[1];
    if (N < 2 || N > 10000 || M < 0 || M > 500000) { printf("POINTS 0\n"); return 0; }
    if ((long long)in.size() < 2 + 2 * M) { printf("POINTS 0\n"); return 0; }
    // We only need the edge endpoints; ignore anything that followed.
    vector<pair<int,int>> edges;
    edges.reserve((size_t)M);
    for (long long i = 0; i < M; ++i) {
        long long u = in[2 + 2 * i], v = in[3 + 2 * i];
        if (u < 1 || u > N || v < 1 || v > N || u == v) { printf("POINTS 0\n"); return 0; }
        edges.emplace_back((int)(u - 1), (int)(v - 1));
    }

    vector<long long> ref;
    long long R = -1;
    if (readInts(argv[3], ref, 1) && !ref.empty()) R = ref[0];
    if (R <= 0) { printf("POINTS 0\n"); return 0; }

    vector<long long> out;
    if (!readInts(argv[2], out, (size_t)N)) { printf("POINTS 0\n"); return 0; }
    if ((long long)out.size() != N) { printf("POINTS 0\n"); return 0; }
    vector<unsigned char> sel((size_t)N, 0);
    long long K = 0;
    for (long long i = 0; i < N; ++i) {
        if (out[i] != 0 && out[i] != 1) { printf("POINTS 0\n"); return 0; }
        sel[(size_t)i] = (unsigned char)out[i];
        K += out[i];
    }
    for (auto &e : edges) {
        if (sel[e.first] && sel[e.second]) { printf("POINTS 0\n"); return 0; }
    }

    double low = 60.0 * (double)K / (double)R;
    double P;
    if (low <= 60.0) P = max(0.0, low);
    else P = min(100.0, 60.0 + log((double)K / (double)R));
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
