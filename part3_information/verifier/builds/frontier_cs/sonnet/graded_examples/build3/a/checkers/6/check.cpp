// Checker for problem 6 (worldmap, IOI 2025). Output per scenario: K, then K row lengths, then K*K colours.
#include <bits/stdc++.h>
using namespace std;

static const size_t MAXBYTES = 32u << 20;  // 240*240 numbers per scenario is ~ 200 KB
static bool readFile(const char* path, string& s, bool& tooBig) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    tooBig = false;
    if (fseek(f, 0, SEEK_END) == 0) {
        long sz = ftell(f);
        if (sz >= 0) {
            if ((unsigned long)sz > MAXBYTES) { tooBig = true; fclose(f); return true; }
            s.resize((size_t)sz);
            rewind(f);
            size_t got = sz ? fread(&s[0], 1, (size_t)sz, f) : 0;
            s.resize(got);
            fclose(f);
            return true;
        }
        rewind(f);
    }
    char buf[1 << 16];
    size_t n;
    while ((n = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + n > MAXBYTES) { tooBig = true; break; }
        s.append(buf, n);
    }
    fclose(f);
    return true;
}
struct Tok {
    const string& s;
    size_t p = 0;
    explicit Tok(const string& str) : s(str) {}
    bool nextInt(long long& v) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        bool neg = false;
        size_t q = p;
        if (s[q] == '-' || s[q] == '+') { neg = s[q] == '-'; q++; }
        if (q >= s.size() || !isdigit((unsigned char)s[q])) return false;
        long long x = 0;
        int digs = 0;
        while (q < s.size() && isdigit((unsigned char)s[q])) {
            x = x * 10 + (s[q] - '0');
            if (++digs > 15) return false;
            q++;
        }
        if (q < s.size() && !isspace((unsigned char)s[q])) return false;
        p = q;
        v = neg ? -x : x;
        return true;
    }
    bool atEnd() {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        return p >= s.size();
    }
};
static void fin(double pts, const string& why) {
    fprintf(stderr, "%s\n", why.c_str());
    printf("POINTS %.6f\n", pts);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) fin(0, "usage");
    ifstream in(argv[1]);
    int T;
    if (!(in >> T)) fin(0, "bad input");
    struct Sc { int N, M; vector<int> A, B; };
    vector<Sc> sc(T);
    for (auto& s : sc) {
        in >> s.N >> s.M;
        s.A.resize(s.M);
        s.B.resize(s.M);
        for (int i = 0; i < s.M; i++) in >> s.A[i] >> s.B[i];
    }
    string out;
    bool big;
    if (!readFile(argv[2], out, big)) fin(0, "cannot open output");
    if (big) fin(0, "output too large");
    Tok t(out);
    double total = 0;
    for (int si = 0; si < T; si++) {
        const Sc& s = sc[si];
        int N = s.N;
        long long K;
        if (!t.nextInt(K)) fin(0, "missing K");
        if (K < 1 || K > 240) fin(0, "K out of range");
        for (long long i = 0; i < K; i++) {
            long long q;
            if (!t.nextInt(q)) fin(0, "missing row length");
            if (q != K) fin(0, "row length != K");
        }
        vector<vector<int>> C(K, vector<int>(K));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                long long v;
                if (!t.nextInt(v)) fin(0, "missing cell");
                if (v < 1 || v > N) fin(0, "colour out of range");
                C[i][j] = (int)v;
            }
        vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < s.M; i++) adj[s.A[i]][s.B[i]] = adj[s.B[i]][s.A[i]] = 1;
        vector<char> present(N + 1, 0);
        vector<vector<char>> seen(N + 1, vector<char>(N + 1, 0));
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                present[C[i][j]] = 1;
                if (i + 1 < K) {
                    int a = C[i][j], b = C[i + 1][j];
                    if (a != b) { if (!adj[a][b]) fin(0, "forbidden adjacency"); seen[a][b] = seen[b][a] = 1; }
                }
                if (j + 1 < K) {
                    int a = C[i][j], b = C[i][j + 1];
                    if (a != b) { if (!adj[a][b]) fin(0, "forbidden adjacency"); seen[a][b] = seen[b][a] = 1; }
                }
            }
        for (int c = 1; c <= N; c++)
            if (!present[c]) fin(0, "colour missing");
        for (int i = 0; i < s.M; i++)
            if (!seen[s.A[i]][s.B[i]]) fin(0, "required adjacency missing");
        double x = (double)K, n = N;
        double L = 60.0 * max(0.0, (6.0 - x / n) / 4.5), P;
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(1.5 * n / x));
        fprintf(stderr, "scenario %d: N=%d K=%lld P=%.6f\n", si, N, K, P);
        total += P;
    }
    if (!t.atEnd()) fin(0, "trailing tokens");
    printf("POINTS %.6f\n", total / T);
    return 0;
}
