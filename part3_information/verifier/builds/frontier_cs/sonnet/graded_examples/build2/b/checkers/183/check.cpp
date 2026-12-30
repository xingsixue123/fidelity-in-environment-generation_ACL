// Checker for 183: maximum independent set
#include "tok.h"
#include <vector>
#include <algorithm>

int main(int argc, char** argv) {
    if (argc < 3) { printf("usage\nPOINTS 0\n"); return 0; }
    FILE* f = fopen(argv[1], "r");
    int N, M;
    if (!f || fscanf(f, "%d %d", &N, &M) != 2) { printf("bad input\nPOINTS 0\n"); return 0; }
    std::vector<int> eu(M), ev(M);
    for (int i = 0; i < M; i++)
        if (fscanf(f, "%d %d", &eu[i], &ev[i]) != 2) { printf("bad input\nPOINTS 0\n"); return 0; }
    fclose(f);
    double R = 0;
    if (argc >= 4) {
        FILE* g = fopen(argv[3], "r");
        if (g) {
            double v;
            if (fscanf(g, "%lf", &v) == 1 && v > 0) R = v;
            fclose(g);
        }
    }
    Tok t;
    if (!t.open(argv[2])) fail("cannot open output");
    std::vector<char> x(N + 1, 0);
    char b[32];
    long long K = 0;
    for (int i = 1; i <= N; i++) {
        if (t.next(b, sizeof b) != 1) fail("too few values / malformed token");
        long long v;
        if (!parseLL(b, v) || (v != 0 && v != 1)) fail("value is not 0/1");
        x[i] = (char)v;
        K += v;
    }
    if (!t.atEof()) fail("extra tokens after N values");
    for (int i = 0; i < M; i++)
        if (x[eu[i]] && x[ev[i]]) fail("selected vertices are adjacent");
    if (R <= 0) {
        // no stored reference: fall back to a greedy (min-degree) independent set size
        std::vector<std::vector<int>> adj(N + 1);
        for (int i = 0; i < M; i++) { adj[eu[i]].push_back(ev[i]); adj[ev[i]].push_back(eu[i]); }
        std::vector<int> deg(N + 1);
        for (int i = 1; i <= N; i++) deg[i] = adj[i].size();
        std::vector<char> dead(N + 1, 0);
        std::vector<int> ord(N);
        for (int i = 0; i < N; i++) ord[i] = i + 1;
        std::sort(ord.begin(), ord.end(), [&](int a, int c) { return deg[a] < deg[c]; });
        long long cnt = 0;
        for (int v : ord) {
            if (dead[v]) continue;
            cnt++;
            dead[v] = 1;
            for (int w : adj[v]) dead[w] = 1;
        }
        R = (double)cnt;
    }
    double k = (double)K;
    double Pl = 60.0 * k / R;
    double P = (Pl <= 60.0) ? std::max(0.0, Pl) : std::min(100.0, 60.0 + log(k / R));
    printf("K=%lld R=%g\n", K, R);
    emit(P);
    return 0;
}
