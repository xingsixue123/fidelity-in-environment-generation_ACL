#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    FILE* f;
    int c;
    bool bad = false;
    Scanner(FILE* f_) : f(f_), c(-2) {}
    int get() {
        if (c == -2) c = fgetc(f);
        int r = c;
        c = fgetc(f);
        return r;
    }
    bool nextInt(long long &v) {
        int ch;
        do { ch = get(); } while (ch != EOF && isspace(ch));
        if (ch == EOF) return false;
        int sign = 1;
        if (ch == '-') { sign = -1; ch = get(); }
        else if (ch == '+') { ch = get(); }
        if (ch < '0' || ch > '9') return false;
        long long x = 0;
        int digits = 0;
        while (ch >= '0' && ch <= '9') {
            if (++digits > 18) return false;
            x = x * 10 + (ch - '0');
            ch = get();
        }
        if (ch != EOF && !isspace(ch)) bad = true;
        v = sign * x;
        return true;
    }
    bool allWhitespace() {
        if (bad) return false;
        while (c != EOF) {
            if (!isspace(c)) return false;
            c = fgetc(f);
        }
        return true;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    FILE* fi = fopen(argv[1], "rb");
    FILE* fo = fopen(argv[2], "rb");
    if (!fi || !fo) { printf("POINTS 0\n"); return 0; }

    Scanner in(fi), out(fo);
    long long T;
    if (!in.nextInt(T) || T < 0) { printf("POINTS 0\n"); return 0; }
    vector<long long> Ns(T), Ms(T);
    vector<vector<pair<int,int>>> edges(T);
    for (long long tc = 0; tc < T; ++tc) {
        long long N, M;
        if (!in.nextInt(N) || !in.nextInt(M) || N < 1 || N > 40 || M < 0) { printf("POINTS 0\n"); return 0; }
        Ns[tc] = N; Ms[tc] = M;
        edges[tc].reserve((size_t)M);
        for (long long i = 0; i < M; ++i) {
            long long a, b;
            if (!in.nextInt(a) || !in.nextInt(b)) { printf("POINTS 0\n"); return 0; }
            if (a < 1 || b < 1 || a > N || b > N || a >= b) { printf("POINTS 0\n"); return 0; }
            edges[tc].push_back({(int)a, (int)b});
        }
    }

    double totalScore = 0.0;
    for (long long tc = 0; tc < T; ++tc) {
        int N = (int)Ns[tc];
        long long K;
        if (!out.nextInt(K) || K < 1 || K > 240) { printf("POINTS 0\n"); return 0; }
        vector<long long> q((size_t)K);
        for (long long i = 0; i < K; ++i) {
            if (!out.nextInt(q[(size_t)i]) || q[(size_t)i] != K) { printf("POINTS 0\n"); return 0; }
        }
        vector<int> grid((size_t)(K * K));
        for (long long i = 0; i < K * K; ++i) {
            long long v;
            if (!out.nextInt(v) || v < 1 || v > N) { printf("POINTS 0\n"); return 0; }
            grid[(size_t)i] = (int)v;
        }

        vector<char> present(N + 1, 0);
        for (int v : grid) present[v] = 1;
        for (int v = 1; v <= N; ++v) if (!present[v]) { printf("POINTS 0\n"); return 0; }

        auto enc = [&](int a, int b) -> long long {
            if (a > b) swap(a, b);
            return (long long)a * 64 + b;
        };
        unordered_set<long long> required;
        required.reserve(edges[tc].size() * 2 + 1);
        for (auto &e : edges[tc]) required.insert(enc(e.first, e.second));
        unordered_set<long long> covered;
        covered.reserve((size_t)K * K * 2 + 1);

        auto at = [&](int r, int c) -> int { return grid[(size_t)r * K + c]; };
        for (int r = 0; r < K; ++r) {
            for (int c = 0; c < K; ++c) {
                int col = at(r, c);
                if (c + 1 < K) {
                    int col2 = at(r, c + 1);
                    if (col != col2) {
                        long long key = enc(col, col2);
                        if (!required.count(key)) { printf("POINTS 0\n"); return 0; }
                        covered.insert(key);
                    }
                }
                if (r + 1 < K) {
                    int col2 = at(r + 1, c);
                    if (col != col2) {
                        long long key = enc(col, col2);
                        if (!required.count(key)) { printf("POINTS 0\n"); return 0; }
                        covered.insert(key);
                    }
                }
            }
        }
        for (long long key : required) {
            if (!covered.count(key)) { printf("POINTS 0\n"); return 0; }
        }

        double a = 1.5 * N;
        double L = 60.0 * max(0.0, (6.0 - (double)K / N) / 4.5);
        double P;
        if (K == 0) P = 100.0;
        else if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(a / (double)K));
        if (!isfinite(P)) P = 0.0;
        P = max(0.0, min(100.0, P));
        totalScore += P;
    }

    if (!out.allWhitespace()) { printf("POINTS 0\n"); return 0; }
    double ans = T > 0 ? totalScore / (double)T : 0.0;
    printf("POINTS %.10f\n", ans);
    return 0;
}
