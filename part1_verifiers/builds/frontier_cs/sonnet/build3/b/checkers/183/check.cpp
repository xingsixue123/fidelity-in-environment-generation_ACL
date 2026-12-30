// Problem 183: maximum independent set. Usage: check <input> <output> <ref>
#include "common.h"

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    int n, m;
    vector<int> eu, ev;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%d %d", &n, &m) != 2) finish(0, "bad input file");
        eu.resize(m); ev.resize(m);
        for (int i = 0; i < m; ++i)
            if (fscanf(f, "%d %d", &eu[i], &ev[i]) != 2) finish(0, "bad input file (edges)");
        fclose(f);
    }
    long long R = 0;
    if (argc >= 4) {
        vector<string> rt;
        if (readRefTokens(argv[3], rt)) { long long v; if (parseInt(rt[0], v) && v > 0) R = v; }
    }
    if (R <= 0) {   // fallback reference: greedy minimum-degree independent set
        vector<vector<int>> adj(n + 1);
        for (int i = 0; i < m; ++i) { adj[eu[i]].push_back(ev[i]); adj[ev[i]].push_back(eu[i]); }
        vector<int> deg(n + 1);
        for (int v = 1; v <= n; ++v) deg[v] = adj[v].size();
        vector<char> dead(n + 1, 0);
        set<pair<int, int>> pq;
        for (int v = 1; v <= n; ++v) pq.insert({deg[v], v});
        long long cnt = 0;
        while (!pq.empty()) {
            int v = pq.begin()->second; pq.erase(pq.begin());
            dead[v] = 1; ++cnt;
            for (int u : adj[v]) if (!dead[u]) {
                pq.erase({deg[u], u}); dead[u] = 1;
                for (int w : adj[u]) if (!dead[w]) { pq.erase({deg[w], w}); deg[w]--; pq.insert({deg[w], w}); }
            }
        }
        R = max(1LL, cnt);
    }

    Buf ob = readFile(argv[2], 64u << 20);
    if (!ob.ok) fail("cannot open output");
    if (ob.tooBig) fail("output too large");
    Toks tk(ob);
    string_view t;
    vector<char> x(n + 1, 0);
    long long K = 0;
    for (int i = 1; i <= n; ++i) {
        if (!tk.next(t)) fail("fewer than N values");
        if (t == "0") x[i] = 0;
        else if (t == "1") { x[i] = 1; ++K; }
        else fail("value is not 0/1");
    }
    if (!tk.atEnd()) fail("extra tokens after N values");
    for (int i = 0; i < m; ++i)
        if (x[eu[i]] && x[ev[i]]) fail("edge inside the selected set");
    double P;
    if (K <= 0) P = 0;
    else {
        double L = 60.0 * (double)K / (double)R;
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log((double)K / (double)R));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: K=%lld R=%lld", K, R);
    finish(P, msg);
}
