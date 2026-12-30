// Checker for problem 183: maximum independent set.
// usage: check <input> <output> <ref>
//   ref file: one integer R = stored reference independent-set size.
//   (if missing, a min-degree greedy independent set is used as fallback reference)
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.9f\n", msg.c_str(), pts);
    exit(0);
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    int n; ll m;
    vector<pair<int,int>> edges;
    {
        FILE* f = fopen(argv[1], "r");
        if (!f || fscanf(f, "%d %lld", &n, &m) != 2 || n < 1) finish(0, "bad input");
        edges.reserve(m);
        for (ll i = 0; i < m; i++) {
            int u, v;
            if (fscanf(f, "%d %d", &u, &v) != 2) finish(0, "bad input edges");
            edges.push_back({u - 1, v - 1});
        }
        fclose(f);
    }
    // parse output: exactly n tokens, each "0" or "1"
    vector<char> x(n, 0);
    {
        FILE* f = fopen(argv[2], "rb");
        if (!f) finish(0, "cannot open output");
        string cur;
        int ch;
        ll cnt = 0;
        bool bad = false;
        auto flush = [&]() {
            if (cur.empty()) return;
            if (cnt >= n) bad = true;
            else if (cur == "0") x[cnt++] = 0;
            else if (cur == "1") x[cnt++] = 1;
            else bad = true;
            cur.clear();
        };
        while (!bad && (ch = fgetc(f)) != EOF) {
            if (isspace(ch)) flush();
            else { cur.push_back((char)ch); if (cur.size() > 20) bad = true; }
        }
        if (!bad) flush();
        fclose(f);
        if (bad) finish(0, "malformed output (token not 0/1 or too many tokens)");
        if (cnt != n) finish(0, "wrong number of values");
    }
    for (auto& e : edges)
        if (x[e.first] && x[e.second] && e.first != e.second) finish(0, "not an independent set");
    ll K = 0;
    for (int i = 0; i < n; i++) K += x[i];
    // reference
    ll R = -1;
    if (argc >= 4) {
        FILE* f = fopen(argv[3], "r");
        ll v;
        if (f) { if (fscanf(f, "%lld", &v) == 1 && v > 0) R = v; fclose(f); }
    }
    if (R < 0) {
        // fallback: min-degree greedy
        vector<vector<int>> adj(n);
        for (auto& e : edges) if (e.first != e.second) { adj[e.first].push_back(e.second); adj[e.second].push_back(e.first); }
        vector<int> deg(n);
        for (int i = 0; i < n; i++) { sort(adj[i].begin(), adj[i].end()); adj[i].erase(unique(adj[i].begin(), adj[i].end()), adj[i].end()); deg[i] = adj[i].size(); }
        vector<char> alive(n, 1);
        set<pair<int,int>> pq;
        for (int i = 0; i < n; i++) pq.insert({deg[i], i});
        ll cnt = 0;
        while (!pq.empty()) {
            int v = pq.begin()->second;
            pq.erase(pq.begin());
            if (!alive[v]) continue;
            cnt++;
            alive[v] = 0;
            for (int u : adj[v]) if (alive[u]) {
                alive[u] = 0; pq.erase({deg[u], u});
                for (int w : adj[u]) if (alive[w]) { pq.erase({deg[w], w}); deg[w]--; pq.insert({deg[w], w}); }
            }
        }
        R = cnt;
    }
    double P;
    if (K <= 0) P = 0;
    else {
        double Pl = 60.0 * (double)K / (double)R;
        if (Pl <= 60.0) P = Pl;
        else P = min(100.0, 60.0 + log((double)K / (double)R));
    }
    char msg[200];
    snprintf(msg, sizeof msg, "valid: K=%lld R=%lld", K, R);
    finish(P, msg);
}
