#include <bits/stdc++.h>
using namespace std;

static uint64_t splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    int n, q;
    if (!(in >> n >> q)) { cout << "POINTS 0\n"; return 0; }
    if (n < 1 || q < 1) { cout << "POINTS 0\n"; return 0; }
    vector<int> a(n + 1);
    vector<char> seenVal(n + 1, 0);
    for (int i = 1; i <= n; i++) {
        if (!(in >> a[i])) { cout << "POINTS 0\n"; return 0; }
        if (a[i] < 1 || a[i] > n || seenVal[a[i]]) { cout << "POINTS 0\n"; return 0; }
        seenVal[a[i]] = 1;
    }
    vector<pair<int,int>> queries(q);
    for (int i = 0; i < q; i++) {
        if (!(in >> queries[i].first >> queries[i].second)) { cout << "POINTS 0\n"; return 0; }
        if (queries[i].first < 1 || queries[i].second > n || queries[i].first > queries[i].second) {
            cout << "POINTS 0\n"; return 0;
        }
    }

    vector<uint64_t> hv1(n + 1), hv2(n + 1);
    for (int v = 1; v <= n; v++) {
        hv1[v] = splitmix64(0x123456789abcdefULL ^ (uint64_t)v);
        hv2[v] = splitmix64(0xfedcba9876543210ULL + (uint64_t)v * 0x9e3779b97f4a7c15ULL);
    }
    vector<uint64_t> pref1(n + 1, 0), pref2(n + 1, 0);
    for (int i = 1; i <= n; i++) {
        pref1[i] = pref1[i-1] ^ hv1[a[i]];
        pref2[i] = pref2[i-1] ^ hv2[a[i]];
    }

    int LOG = 1;
    while ((1 << LOG) <= n) LOG++;
    vector<vector<int>> stMin(LOG, vector<int>(n + 1)), stMax(LOG, vector<int>(n + 1));
    for (int i = 1; i <= n; i++) stMin[0][i] = stMax[0][i] = a[i];
    for (int k = 1; k < LOG; k++) {
        int len = 1 << k, half = len >> 1;
        for (int i = 1; i + len - 1 <= n; i++) {
            stMin[k][i] = min(stMin[k-1][i], stMin[k-1][i + half]);
            stMax[k][i] = max(stMax[k-1][i], stMax[k-1][i + half]);
        }
    }
    vector<int> lg(n + 2, 0);
    for (int i = 2; i <= n + 1; i++) lg[i] = lg[i/2] + 1;
    auto rangeMin = [&](int l, int r) {
        int k = lg[r - l + 1];
        return min(stMin[k][l], stMin[k][r - (1 << k) + 1]);
    };
    auto rangeMax = [&](int l, int r) {
        int k = lg[r - l + 1];
        return max(stMax[k][l], stMax[k][r - (1 << k) + 1]);
    };

    ifstream out(argv[2]);
    if (!out) { cout << "POINTS 0\n"; return 0; }
    {
        out.seekg(0, ios::end);
        streamoff sz = out.tellg();
        out.seekg(0, ios::beg);
        if (sz < 0 || sz > 100000000LL) { cout << "POINTS 0\n"; return 0; }
    }
    long long cntLL;
    if (!(out >> cntLL)) { cout << "POINTS 0\n"; return 0; }
    const long long CAP = 2200000LL;
    if (cntLL < n || cntLL > CAP) { cout << "POINTS 0\n"; return 0; }
    int cnt = (int)cntLL;
    vector<int> mn(cnt + 1), mx(cnt + 1), sz(cnt + 1);
    vector<uint64_t> h1(cnt + 1), h2(cnt + 1);
    for (int i = 1; i <= n; i++) {
        int v = a[i];
        mn[i] = mx[i] = v;
        sz[i] = 1;
        h1[i] = hv1[v];
        h2[i] = hv2[v];
    }
    long long ops = cntLL - n;
    for (long long op = 0; op < ops; op++) {
        long long uLL, vLL;
        if (!(out >> uLL >> vLL)) { cout << "POINTS 0\n"; return 0; }
        int curCnt = n + (int)op;
        if (uLL < 1 || uLL > curCnt || vLL < 1 || vLL > curCnt) { cout << "POINTS 0\n"; return 0; }
        int u = (int)uLL, v = (int)vLL;
        if (!(mx[u] < mn[v])) { cout << "POINTS 0\n"; return 0; }
        int id = curCnt + 1;
        mn[id] = mn[u];
        mx[id] = mx[v];
        sz[id] = sz[u] + sz[v];
        h1[id] = h1[u] ^ h1[v];
        h2[id] = h2[u] ^ h2[v];
    }
    for (int i = 0; i < q; i++) {
        long long kLL;
        if (!(out >> kLL)) { cout << "POINTS 0\n"; return 0; }
        if (kLL < 1 || kLL > cnt) { cout << "POINTS 0\n"; return 0; }
        int k = (int)kLL;
        int l = queries[i].first, r = queries[i].second;
        uint64_t needH1 = pref1[r] ^ pref1[l-1];
        uint64_t needH2 = pref2[r] ^ pref2[l-1];
        if (sz[k] != r - l + 1 || h1[k] != needH1 || h2[k] != needH2 ||
            mn[k] != rangeMin(l, r) || mx[k] != rangeMax(l, r)) {
            cout << "POINTS 0\n"; return 0;
        }
    }

    double x = (double)cnt;
    double P;
    if (cnt == 0) P = 100.0;
    else {
        double Plow = 100.0 * (1.0 - x / 2200000.0);
        if (Plow <= 60.0) P = max(0.0, Plow);
        else {
            double r = 880000.0 / x;
            P = min(100.0, 60.0 + log(r));
        }
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << P << "\n";
    return 0;
}
