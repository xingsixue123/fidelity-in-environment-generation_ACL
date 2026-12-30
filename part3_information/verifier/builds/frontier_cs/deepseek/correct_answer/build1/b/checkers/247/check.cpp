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
        while (c >= 0 && !isspace(c)) { if ((int)s.size() < maxlen) s.push_back((char)c); else over = true; c = getChar(); }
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
    long long N64;
    if (!in.nextLong(N64) || N64 < 2 || N64 > 100) { printf("POINTS 0\n"); return 0; }
    int N = (int)N64;
    vector<long long> A(N), B(N);
    long long sumA = 0, sumB = 0;
    for (int i = 0; i < N; i++) {
        if (!in.nextLong(A[i]) || A[i] < 1 || A[i] > 1000000000LL) { printf("POINTS 0\n"); return 0; }
        sumA += A[i];
    }
    for (int i = 0; i < N; i++) {
        if (!in.nextLong(B[i]) || B[i] < 1 || B[i] > 1000000000LL) { printf("POINTS 0\n"); return 0; }
        sumB += B[i];
    }

    bool reachable;
    if (N == 2) {
        reachable = (A[0] == B[0] && A[1] == B[1]) ||
                    (B[0] == A[1] - 1 && B[1] == A[0] + 1);
    } else {
        reachable = (sumA == sumB);
    }

    Scanner out(argv[2]);
    string first;
    if (!out.nextToken(first, 32)) { printf("POINTS 0\n"); return 0; }
    string low;
    for (char c : first) low.push_back((char)tolower((unsigned char)c));

    if (low == "no") {
        if (out.hasExtra()) { printf("POINTS 0\n"); return 0; }
        printf("POINTS %.10f\n", reachable ? 0.0 : 100.0);
        return 0;
    }
    if (low != "yes") { printf("POINTS 0\n"); return 0; }
    if (!reachable) { printf("POINTS 0\n"); return 0; }

    long long M;
    if (!out.nextLong(M) || M < 0) { printf("POINTS 0\n"); return 0; }
    const long long CAP = 10000000LL;
    if (M > CAP) { printf("POINTS 0\n"); return 0; }

    vector<long long> arr = A;
    bool ok = true;
    for (long long k = 0; k < M; k++) {
        long long i, j;
        if (!out.nextLong(i) || !out.nextLong(j)) { ok = false; break; }
        if (i < 1 || j < 1 || i > N || j > N || i >= j) { ok = false; break; }
        long long x = arr[(size_t)(i - 1)];
        long long y = arr[(size_t)(j - 1)];
        arr[(size_t)(i - 1)] = y - 1;
        arr[(size_t)(j - 1)] = x + 1;
    }
    if (ok && out.hasExtra()) ok = false;
    if (!ok) { printf("POINTS 0\n"); return 0; }
    for (int i = 0; i < N; i++) if (arr[i] != B[i]) { ok = false; break; }
    if (!ok) { printf("POINTS 0\n"); return 0; }

    long long m_std = -1;
    Scanner ref(argc >= 4 ? argv[3] : "/dev/null");
    long long flag, ms;
    if (ref.nextLong(flag) && ref.nextLong(ms)) {
        if (flag == 1) m_std = ms;
        else m_std = 0; // unreachable marker; not used
    }
    if (m_std < 0) m_std = (M > 0 ? M : 0);

    double P;
    if (M == 0) {
        P = 100.0;
    } else if (m_std == 0) {
        P = 0.0;
    } else {
        long double Plow = 60.0L * max((long double)0.0, (2.0L * (long double)m_std - (long double)M) / (long double)m_std);
        if (Plow <= 60.0L) {
            P = (double)Plow;
        } else {
            long double r = (long double)m_std / (long double)M;
            P = (double)min((long double)100.0L, 60.0L + logl(r));
        }
    }
    if (P > 100.0) P = 100.0;
    if (P < 0.0) P = 0.0;
    printf("POINTS %.10f\n", P);
    return 0;
}
