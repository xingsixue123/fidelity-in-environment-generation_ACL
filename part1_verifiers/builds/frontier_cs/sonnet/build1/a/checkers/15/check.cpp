// Checker for 15: sort a permutation by "swap prefix and suffix" operations (at most 4n of them).
// usage: check <input> <output> <reference>   (reference unused)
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
// parse all whitespace separated tokens as non-negative-or-negative integers; returns false on a non-integer token
static bool parseInts(const string& s, vector<long long>& v, bool& tooMany, size_t maxTok) {
    size_t i = 0, n = s.size();
    tooMany = false;
    while (i < n) {
        while (i < n && isspace((unsigned char)s[i])) i++;
        if (i >= n) break;
        size_t j = i;
        bool neg = false;
        if (s[j] == '-' ) { neg = true; j++; }
        else if (s[j] == '+') j++;
        size_t d0 = j;
        long long val = 0;
        while (j < n && s[j] >= '0' && s[j] <= '9') {
            if (val < (long long)4e17) val = val * 10 + (s[j] - '0');
            j++;
        }
        if (j == d0 || (j < n && !isspace((unsigned char)s[j]))) return false;
        if (j - d0 > 18) val = (long long)4e17;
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
    parseInts(in, iv, tm, 10000000);
    if (iv.empty()) finish(0, "bad input");
    int n = (int)iv[0];
    if ((int)iv.size() < 1 + n) finish(0, "bad input");
    vector<int> p(n);
    for (int i = 0; i < n; i++) p[i] = (int)iv[1 + i];

    if (!readAll(argv[2], out, 64u << 20) || out.size() > (64u << 20)) finish(0, "unreadable or too large output");
    vector<long long> ov;
    bool bad = false;
    {
        bool ok = parseInts(out, ov, tm, (size_t)(8LL * n + 16));
        if (!ok) finish(0, "non-integer token in output");
        if (tm) finish(0, "output too long");
        (void)bad;
    }
    if (ov.empty()) finish(0, "empty output");
    long long m = ov[0];
    if (m < 0 || m > 4LL * n) finish(0, "operation count out of range");
    if ((long long)ov.size() != 1 + 2 * m) finish(0, "token count does not match the operation count");

    // target permutation: lexicographically smallest reachable within 4n operations
    vector<int> target(n);
    iota(target.begin(), target.end(), 1);
    if (n <= 8) {
        // exact BFS over reachable permutations (depth <= 4n)
        map<vector<int>, int> dist;
        deque<vector<int>> dq;
        dist[p] = 0; dq.push_back(p);
        vector<int> best = p;
        while (!dq.empty()) {
            auto q = dq.front(); dq.pop_front();
            int d = dist[q];
            if (q < best) best = q;
            if (d >= 4 * n) continue;
            for (int x = 1; x < n; x++)
                for (int y = 1; x + y < n; y++) {
                    vector<int> r;
                    r.insert(r.end(), q.end() - y, q.end());
                    r.insert(r.end(), q.begin() + x, q.end() - y);
                    r.insert(r.end(), q.begin(), q.begin() + x);
                    if (!dist.count(r)) { dist[r] = d + 1; dq.push_back(r); }
                }
        }
        target = best;
    }

    vector<int> cur = p, tmp(n);
    for (long long i = 0; i < m; i++) {
        long long x = ov[1 + 2 * i], y = ov[2 + 2 * i];
        if (x <= 0 || y <= 0 || x + y >= n) finish(0, "invalid operation #" + to_string(i + 1));
        int xi = (int)x, yi = (int)y;
        int k = 0;
        for (int j = n - yi; j < n; j++) tmp[k++] = cur[j];
        for (int j = xi; j < n - yi; j++) tmp[k++] = cur[j];
        for (int j = 0; j < xi; j++) tmp[k++] = cur[j];
        cur.swap(tmp);
    }
    if (cur != target) finish(0, "final permutation is not the lexicographically smallest reachable one");
    double P;
    if (m == 0) P = 100;
    else {
        double L = 60.0 * max(0.0, (4.0 * n - (double)m) / (2.0 * n - 1.0));
        if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log((2.0 * n + 1.0) / (double)m));
    }
    char msg[100];
    snprintf(msg, sizeof msg, "ops=%lld n=%d", m, n);
    finish(P, msg);
}
