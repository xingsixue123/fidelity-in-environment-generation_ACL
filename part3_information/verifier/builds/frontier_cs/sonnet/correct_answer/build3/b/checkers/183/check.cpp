// Problem 183: maximum independent set.  Output = N tokens in {0,1}.  Reference R = stored independent-set size
// (ref file, first token).  If the ref file is missing a min-degree greedy size is used as a (weak) fallback.
#include "common.h"

static void run(int argc, char** argv) {
    Reader in; must_load(in, argv[1]);
    ll N, M;
    in.nextInt(N); in.nextInt(M);
    vector<int> eu(M), ev(M);
    for (ll i = 0; i < M; i++) { ll u, v; in.nextInt(u); in.nextInt(v); eu[i] = (int)u - 1; ev[i] = (int)v - 1; }
    Reader out; load_output(out, argv[2]);
    vector<char> x(N, 0);
    ll K = 0;
    for (ll i = 0; i < N; i++) {
        const char* s; size_t len;
        if (!out.token(s, len)) fail("fewer than N values");
        if (len != 1 || (s[0] != '0' && s[0] != '1')) fail("value is not 0/1");
        x[i] = s[0] - '0'; K += x[i];
    }
    if (!out.atEnd()) fail("extra tokens after N values");
    for (ll i = 0; i < M; i++)
        if (x[eu[i]] && x[ev[i]]) fail("edge inside the chosen set");
    ll R = 0;
    if (argc > 3) R = atoll(read_small_file(argv[3]).c_str());
    if (R <= 0) {   // fallback: min-degree greedy
        vector<vector<int>> adj(N);
        for (ll i = 0; i < M; i++) { adj[eu[i]].push_back(ev[i]); adj[ev[i]].push_back(eu[i]); }
        vector<int> deg(N); vector<char> dead(N, 0);
        for (int i = 0; i < N; i++) deg[i] = adj[i].size();
        set<pair<int,int>> pq; for (int i = 0; i < N; i++) pq.insert({deg[i], i});
        ll g = 0;
        while (!pq.empty()) {
            int v = pq.begin()->second; pq.erase(pq.begin()); g++; dead[v] = 1;
            vector<int> kill;
            for (int w : adj[v]) if (!dead[w]) { dead[w] = 1; pq.erase({deg[w], w}); kill.push_back(w); }
            for (int w : kill) for (int z : adj[w]) if (!dead[z]) { pq.erase({deg[z], z}); deg[z]--; pq.insert({deg[z], z}); }
        }
        R = max(1LL, g);
    }
    printf("N=%lld M=%lld K=%lld R=%lld\n", N, M, K, R);
    emit_points(score_max_ratio((double)K, (double)R));
}
CHECKER_MAIN(run)
