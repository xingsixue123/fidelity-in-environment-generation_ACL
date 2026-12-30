// Checker for problem 183: maximum independent set. Output: exactly N tokens, each 0 or 1. Score by |S| vs stored reference size R.
#include "tok.h"
#include <vector>
#include <algorithm>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
    exit(0);
}
static void bad(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0);
    FILE* fi = fopen(argv[1], "r");
    if (!fi) { printf("cannot open input\n"); finish(0); }
    int n, m;
    if (fscanf(fi, "%d %d", &n, &m) != 2) { printf("bad input\n"); finish(0); }
    vector<int> eu(m), ev(m);
    for (int i = 0; i < m; i++)
        if (fscanf(fi, "%d %d", &eu[i], &ev[i]) != 2) { printf("bad input\n"); finish(0); }
    fclose(fi);

    long long R = 0;
    if (argc >= 4) {
        FILE* fr = fopen(argv[3], "r");
        if (fr) { long long v; if (fscanf(fr, "%lld", &v) == 1) R = v; fclose(fr); }
    }
    if (R < 1) {
        // fallback reference (no ref file): min-degree greedy independent set
        vector<vector<int>> adj(n + 1);
        for (int i = 0; i < m; i++) { adj[eu[i]].push_back(ev[i]); adj[ev[i]].push_back(eu[i]); }
        vector<int> ord(n);
        for (int i = 0; i < n; i++) ord[i] = i + 1;
        sort(ord.begin(), ord.end(), [&](int a, int b) { return adj[a].size() < adj[b].size(); });
        vector<char> blocked(n + 1, 0);
        R = 0;
        for (int v : ord) if (!blocked[v]) { R++; blocked[v] = 1; for (int u : adj[v]) blocked[u] = 1; }
        if (R < 1) R = 1;
    }

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) bad("cannot open output");
    Tok tk(fo);
    string s;
    vector<char> x(n + 1, 0);
    for (int i = 1; i <= n; i++) {
        if (!tk.next(s, 8)) bad("fewer than N tokens");
        if (s.size() != 1 || (s[0] != '0' && s[0] != '1')) bad("token is not 0/1");
        x[i] = s[0] - '0';
    }
    if (tk.has_more()) bad("more than N tokens");
    for (int i = 0; i < m; i++)
        if (eu[i] != ev[i] && x[eu[i]] && x[ev[i]]) bad("two selected vertices are adjacent");
    long long K = 0;
    for (int i = 1; i <= n; i++) K += x[i];
    long double Pl = 60.0L * K / R, P;
    if (Pl <= 60.0L) P = max((long double)0, Pl);
    else P = min((long double)100, 60.0L + logl((long double)K / R));
    printf("K=%lld R=%lld\n", K, R);
    finish((double)P);
}
