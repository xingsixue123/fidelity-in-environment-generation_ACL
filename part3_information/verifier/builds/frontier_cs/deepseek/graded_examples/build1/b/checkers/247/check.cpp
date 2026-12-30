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

// Reads one token; returns false on I/O error.  An empty token at EOF means end.
static bool nextToken(FILE *f, string &tok) {
    tok.clear();
    int c;
    while ((c = fgetc(f)) != EOF && isspace((unsigned char)c)) {}
    if (c == EOF) return false;
    do {
        if (tok.size() > 200) return false;
        tok.push_back((char)c);
        c = fgetc(f);
    } while (c != EOF && !isspace((unsigned char)c));
    return true;
}

static bool parseLL(const string &s, long long &v) {
    if (s.empty()) return false;
    char *end = nullptr;
    errno = 0;
    v = strtoll(s.c_str(), &end, 10);
    return errno == 0 && end != s.c_str() && *end == '\0';
}

static long long readRefMstd(const string &path) {
    FILE *f = fopen(path.c_str(), "rb");
    if (!f) return -1;
    string tok;
    long long v = -1;
    if (nextToken(f, tok) && parseLL(tok, v) && v >= 0) { fclose(f); return v; }
    fclose(f);
    return -1;
}

int main(int argc, char **argv) {
    if (argc < 4) { printf("POINTS 0\n"); return 0; }
    vector<long long> in;
    if (!readInts(argv[1], in, 300) || in.size() < 3) { printf("POINTS 0\n"); return 0; }
    long long N = in[0];
    if (N < 2 || N > 100) { printf("POINTS 0\n"); return 0; }
    if ((long long)in.size() < 1 + 2 * N) { printf("POINTS 0\n"); return 0; }
    vector<long long> A((size_t)N), B((size_t)N);
    for (long long i = 0; i < N; ++i) {
        A[(size_t)i] = in[1 + i];
        B[(size_t)i] = in[1 + N + i];
        if (A[(size_t)i] < 1 || A[(size_t)i] > 1000000 || B[(size_t)i] < 1 || B[(size_t)i] > 1000000)
            { printf("POINTS 0\n"); return 0; }
    }
    long long sumA = 0, sumB = 0;
    for (long long x : A) sumA += x;
    for (long long x : B) sumB += x;

    bool possible = false;
    if (sumA == sumB) {
        if (N >= 3) possible = true;
        else {
            bool same = (A[0] == B[0] && A[1] == B[1]);
            bool one = (B[0] == A[1] - 1 && B[1] == A[0] + 1);
            possible = same || one;
        }
    }

    FILE *f = fopen(argv[2], "rb");
    if (!f) { printf("POINTS 0\n"); return 0; }
    string tok;
    if (!nextToken(f, tok)) { fclose(f); printf("POINTS 0\n"); return 0; }
    if (tok == "No") {
        string extra;
        if (nextToken(f, extra)) { fclose(f); printf("POINTS 0\n"); return 0; }
        fclose(f);
        printf("POINTS %.10f\n", possible ? 0.0 : 100.0);
        return 0;
    }
    if (tok != "Yes") { fclose(f); printf("POINTS 0\n"); return 0; }
    if (!nextToken(f, tok)) { fclose(f); printf("POINTS 0\n"); return 0; }
    long long M;
    if (!parseLL(tok, M) || M < 0 || M > 5000000) { fclose(f); printf("POINTS 0\n"); return 0; }
    if (M == 0) {
        string extra;
        if (nextToken(f, extra)) { fclose(f); printf("POINTS 0\n"); return 0; }
        fclose(f);
        bool same = (A == B);
        if (!possible || !same) { printf("POINTS 0\n"); return 0; }
        printf("POINTS 100\n");
        return 0;
    }
    if (M > 0 && A == B) {
        // A positive operation count is worth zero when the baseline is zero.
        fclose(f);
        printf("POINTS 0\n");
        return 0;
    }
    vector<long long> arr = A;
    for (long long k = 0; k < M; ++k) {
        string si, sj;
        if (!nextToken(f, si) || !nextToken(f, sj)) { fclose(f); printf("POINTS 0\n"); return 0; }
        long long i, j;
        if (!parseLL(si, i) || !parseLL(sj, j)) { fclose(f); printf("POINTS 0\n"); return 0; }
        if (i < 1 || j < 1 || i > N || j > N || i >= j) { fclose(f); printf("POINTS 0\n"); return 0; }
        --i; --j;
        long long ai = arr[(size_t)i], aj = arr[(size_t)j];
        arr[(size_t)i] = aj - 1;
        arr[(size_t)j] = ai + 1;
    }
    string extra;
    if (nextToken(f, extra)) { fclose(f); printf("POINTS 0\n"); return 0; }
    fclose(f);
    if (!possible || arr != B) { printf("POINTS 0\n"); return 0; }

    // Reference operation count.  Prefer the stored standard-solution count;
    // if none is present, use a constructive feasible length.
    long long mstd = readRefMstd(argv[3]);
    if (mstd < 0) {
        if (N == 2) {
            mstd = (A == B) ? 0 : 1;
        } else {
            long long pos = 0;
            for (long long i = 0; i < N; ++i) pos += max(0LL, B[(size_t)i] - A[(size_t)i]);
            mstd = 4 * pos;
        }
    }
    if (mstd <= 0) { printf("POINTS 0\n"); return 0; }

    double low = 60.0 * max(0.0, (2.0 * (double)mstd - (double)M) / (double)mstd);
    double P;
    if (low <= 60.0) P = max(0.0, low);
    else P = min(100.0, 60.0 + log((double)mstd / (double)M));
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
