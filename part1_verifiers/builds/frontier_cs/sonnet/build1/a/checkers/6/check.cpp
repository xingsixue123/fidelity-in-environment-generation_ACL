// Checker for 6 "worldmap" (IOI 2024 Day 1). Input: T scenarios (N M + M pairs). Output: for each scenario "P / Q... / P rows".
// usage: check <input> <output> <reference>   (reference unused: score is a function of K and N only)
#include <bits/stdc++.h>
using namespace std;

static void finish(double pts, const string& msg) {
    if (!(pts >= 0)) pts = 0;
    if (pts > 100) pts = 100;
    printf("%s\nPOINTS %.6f\n", msg.c_str(), pts);
    exit(0);
}
static bool readAll(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t k;
    while ((k = fread(buf, 1, sizeof buf, f)) > 0) {
        if (s.size() + k > cap) { s.append(buf, min(k, cap + 1 - s.size())); fclose(f); return true; }
        s.append(buf, k);
    }
    fclose(f);
    return true;
}
static bool parseInts(const string& s, vector<long long>& v, size_t maxTok, bool& tooMany) {
    size_t i = 0, n = s.size();
    tooMany = false;
    while (i < n) {
        while (i < n && isspace((unsigned char)s[i])) i++;
        if (i >= n) break;
        size_t j = i;
        bool neg = false;
        if (s[j] == '-') { neg = true; j++; }
        else if (s[j] == '+') j++;
        size_t d0 = j;
        long long val = 0;
        while (j < n && s[j] >= '0' && s[j] <= '9') {
            if (val < (long long)4e17) val = val * 10 + (s[j] - '0');
            j++;
        }
        if (j == d0 || (j < n && !isspace((unsigned char)s[j]))) return false;
        v.push_back(neg ? -val : val);
        if (v.size() > maxTok) { tooMany = true; return true; }
        i = j;
    }
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) { printf("POINTS 0\n"); return 0; }
    string in, out;
    readAll(argv[1], in, 1 << 24);
    vector<long long> iv; bool tm;
    parseInts(in, iv, 10000000, tm);
    size_t ip = 0;
    if (iv.empty()) finish(0, "bad input");
    int T = (int)iv[ip++];
    struct Sc { int N, M; vector<pair<int, int>> E; };
    vector<Sc> sc(T);
    for (int t = 0; t < T; t++) {
        if (ip + 2 > iv.size()) finish(0, "bad input");
        sc[t].N = (int)iv[ip++]; sc[t].M = (int)iv[ip++];
        for (int i = 0; i < sc[t].M; i++) {
            if (ip + 2 > iv.size()) finish(0, "bad input");
            int a = (int)iv[ip++], b = (int)iv[ip++];
            sc[t].E.push_back({a, b});
        }
    }
    if (!readAll(argv[2], out, 32u << 20) || out.size() > (32u << 20)) finish(0, "unreadable or too large output");
    vector<long long> ov;
    if (!parseInts(out, ov, (size_t)T * (1 + 240 + 240 * 240) + 16, tm)) finish(0, "non-integer token in output");
    if (tm) finish(0, "output too long");
    size_t op = 0;
    double total = 0;
    string info;
    for (int t = 0; t < T; t++) {
        if (op >= ov.size()) finish(0, "output ends early");
        long long P = ov[op++];
        if (P < 1 || P > 240) finish(0, "K out of range [1,240]");
        int K = (int)P;
        bool hasQ;
        size_t rem = ov.size() - op;
        if (T == 1) {
            if (rem == (size_t)K + (size_t)K * K) hasQ = true;
            else if (rem == (size_t)K * K) hasQ = false;
            else finish(0, "token count does not match K");
        } else hasQ = true;
        if (hasQ) {
            if (op + K > ov.size()) finish(0, "output ends early");
            for (int i = 0; i < K; i++) if (ov[op + i] != K) finish(0, "map is not square (Q[i] != P)");
            op += K;
        }
        if (op + (size_t)K * K > ov.size()) finish(0, "output ends early");
        int N = sc[t].N;
        vector<int> C(K * K);
        for (int i = 0; i < K * K; i++) {
            long long v = ov[op + i];
            if (v < 1 || v > N) finish(0, "color out of range");
            C[i] = (int)v;
        }
        op += (size_t)K * K;
        // adjacency matrix of the required graph
        vector<vector<char>> adj(N + 1, vector<char>(N + 1, 0)), got(N + 1, vector<char>(N + 1, 0));
        for (auto& e : sc[t].E) {
            if (e.first < 1 || e.first > N || e.second < 1 || e.second > N) finish(0, "bad input");
            adj[e.first][e.second] = adj[e.second][e.first] = 1;
        }
        vector<char> present(N + 1, 0);
        for (int i = 0; i < K; i++)
            for (int j = 0; j < K; j++) {
                int c = C[i * K + j];
                present[c] = 1;
                if (j + 1 < K) {
                    int d = C[i * K + j + 1];
                    if (c != d) { if (!adj[c][d]) finish(0, "adjacent cells with non-adjacent countries"); got[c][d] = got[d][c] = 1; }
                }
                if (i + 1 < K) {
                    int d = C[(i + 1) * K + j];
                    if (c != d) { if (!adj[c][d]) finish(0, "adjacent cells with non-adjacent countries"); got[c][d] = got[d][c] = 1; }
                }
            }
        for (int c = 1; c <= N; c++) if (!present[c]) finish(0, "a country does not appear");
        for (auto& e : sc[t].E) if (!got[e.first][e.second]) finish(0, "an adjacent pair of countries is not realised");
        double L = 60.0 * max(0.0, (6.0 - (double)K / N) / 4.5), Pt;
        if (L <= 60.0) Pt = L;
        else Pt = min(100.0, 60.0 + log(1.5 * N / K));
        total += Pt;
        char b[64];
        snprintf(b, sizeof b, "N=%d K=%d; ", N, K);
        info += b;
    }
    if (op != ov.size()) finish(0, "extra tokens after the last map");
    finish(total / T, info);
}
