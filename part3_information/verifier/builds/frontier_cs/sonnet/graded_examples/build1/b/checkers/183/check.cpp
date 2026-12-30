// Checker for problem 183: Maximum Independent Set Challenge
// usage: check <input> <output> <reference>; reference file = one positive integer R (stored reference size).
#include <bits/stdc++.h>
using namespace std;

static void finish(double p) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    printf("POINTS %.6f\n", p);
    exit(0);
}
static void fail(const char* why) {
    printf("invalid: %s\n", why);
    finish(0);
}
static bool readFile(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    static char buf[1 << 16];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + r > cap) { s.append(buf, cap - s.size()); fclose(f); return true; }
        s.append(buf, r);
    }
    fclose(f);
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    string in;
    readFile(argv[1], in, 1u << 28);
    // parse input
    const char* p = in.c_str();
    auto nextInt = [&](long long& v) -> bool {
        while (*p && isspace((unsigned char)*p)) p++;
        if (!*p) return false;
        bool neg = false;
        if (*p == '-') { neg = true; p++; }
        if (!isdigit((unsigned char)*p)) return false;
        long long x = 0;
        while (isdigit((unsigned char)*p)) { x = x * 10 + (*p - '0'); p++; }
        v = neg ? -x : x;
        return true;
    };
    long long N, M;
    if (!nextInt(N) || !nextInt(M)) fail("bad input");
    vector<int> eu(M), ev(M);
    for (long long i = 0; i < M; i++) {
        long long u, v;
        if (!nextInt(u) || !nextInt(v)) fail("bad input edges");
        eu[i] = (int)u - 1;
        ev[i] = (int)v - 1;
    }
    long long R = 0;
    if (argc >= 4) {
        string rs;
        readFile(argv[3], rs, 1 << 16);
        R = atoll(rs.c_str());
    }
    if (R <= 0) {
        // fallback reference: greedy minimum-degree independent set
        vector<int> deg(N, 0);
        vector<vector<int>> adj(N);
        for (long long i = 0; i < M; i++) { adj[eu[i]].push_back(ev[i]); adj[ev[i]].push_back(eu[i]); }
        vector<char> removed(N, 0);
        vector<int> d(N);
        for (int i = 0; i < N; i++) d[i] = adj[i].size();
        set<pair<int,int>> pq;
        for (int i = 0; i < N; i++) pq.insert({d[i], i});
        R = 0;
        while (!pq.empty()) {
            int v = pq.begin()->second;
            pq.erase(pq.begin());
            R++;
            removed[v] = 1;
            vector<int> rem;
            for (int w : adj[v]) if (!removed[w]) rem.push_back(w);
            for (int w : rem) {
                if (removed[w]) continue;
                pq.erase({d[w], w});
                removed[w] = 1;
                for (int x : adj[w]) if (!removed[x]) {
                    pq.erase({d[x], x});
                    d[x]--;
                    pq.insert({d[x], x});
                }
            }
        }
    }
    // contestant output
    string out;
    if (!readFile(argv[2], out, 1u << 24)) fail("cannot open output");
    vector<char> x(N, 0);
    long long cnt = 0, K = 0;
    {
        size_t i = 0, S = out.size();
        while (i < S) {
            while (i < S && isspace((unsigned char)out[i])) i++;
            if (i >= S) break;
            size_t j = i;
            while (j < S && !isspace((unsigned char)out[j])) j++;
            if (j - i != 1 || (out[i] != '0' && out[i] != '1')) fail("token is not 0/1");
            if (cnt >= N) fail("too many tokens");
            x[cnt++] = out[i] - '0';
            K += x[cnt - 1];
            i = j;
        }
    }
    if (cnt != N) fail("wrong number of tokens");
    for (long long i = 0; i < M; i++)
        if (x[eu[i]] && x[ev[i]]) fail("edge inside the set");
    double Kd = (double)K, Rd = (double)R;
    double L = 60.0 * Kd / Rd, P;
    if (L <= 60.0) P = max(0.0, L);
    else P = min(100.0, 60.0 + log(Kd / Rd));
    printf("valid K=%lld R=%lld\n", K, R);
    finish(P);
}
