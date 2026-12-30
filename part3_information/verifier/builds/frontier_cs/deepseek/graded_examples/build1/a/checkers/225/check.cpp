#include <bits/stdc++.h>
#include <fcntl.h>
#include <unistd.h>
using namespace std;

struct FastInput {
    static const int B = 1 << 20;
    int fd = -1;
    size_t pos = 0, len = 0;
    char buf[B];
    bool openFile(const char* name) { fd = ::open(name, O_RDONLY); return fd >= 0; }
    ~FastInput() { if (fd >= 0) ::close(fd); }
    int get() {
        if (pos == len) {
            ssize_t z = ::read(fd, buf, B);
            if (z <= 0) return -1;
            pos = 0; len = (size_t)z;
        }
        return (unsigned char)buf[pos++];
    }
    bool nextLong(long long &x) {
        int c = get();
        while (c >= 0 && c <= ' ') c = get();
        if (c < 0) return false;
        int sign = 1;
        if (c == '-' || c == '+') { if (c == '-') sign = -1; c = get(); }
        if (c < '0' || c > '9') return false;
        long long v = 0;
        while (c >= '0' && c <= '9') { v = v * 10 + (c - '0'); c = get(); }
        x = sign * v; return true;
    }
    bool hasExtra() {
        int c = get();
        while (c >= 0 && c <= ' ') c = get();
        return c >= 0;
    }
};

static uint64_t splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

int main(int argc, char** argv) {
    if (argc != 4) { puts("POINTS 0"); return 0; }
    FastInput fi, fo;
    if (!fi.openFile(argv[1]) || !fo.openFile(argv[2])) { puts("POINTS 0"); return 0; }
    long long nll, qll;
    if (!fi.nextLong(nll) || !fi.nextLong(qll) || nll < 1 || qll < 1) { puts("POINTS 0"); return 0; }
    int n = (int)nll, q = (int)qll;
    if (n > 4096 || q > 65536) { puts("POINTS 0"); return 0; }
    vector<int> a(n + 1);
    vector<uint64_t> val1(n + 1), val2(n + 1);
    for (int i = 1; i <= n; ++i) {
        long long x;
        if (!fi.nextLong(x) || x < 1 || x > n) { puts("POINTS 0"); return 0; }
        a[i] = (int)x;
        val1[i] = splitmix64((uint64_t)x * 0x123456789abcdefULL + 0x9e3779b97f4a7c15ULL);
        val2[i] = splitmix64((uint64_t)x * 0xfedcba987654321ULL + 0xdeadbeef12345678ULL);
    }
    vector<int> ql(q), qr(q);
    for (int i = 0; i < q; ++i) {
        long long l, r;
        if (!fi.nextLong(l) || !fi.nextLong(r) || l < 1 || r < l || r > n) {
            puts("POINTS 0"); return 0;
        }
        ql[i] = (int)l; qr[i] = (int)r;
    }
    vector<uint64_t> pref1(n + 1, 0), pref2(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        pref1[i] = pref1[i - 1] + val1[a[i]];
        pref2[i] = pref2[i - 1] + val2[a[i]];
    }
    int LOG = 1;
    while ((1 << LOG) <= n) ++LOG;
    vector<vector<int>> stMin(LOG, vector<int>(n + 1)), stMax(LOG, vector<int>(n + 1));
    for (int i = 1; i <= n; ++i) stMin[0][i] = stMax[0][i] = a[i];
    for (int k = 1; k < LOG; ++k) {
        int len = 1 << (k - 1);
        for (int i = 1; i + (1 << k) - 1 <= n; ++i) {
            stMin[k][i] = min(stMin[k - 1][i], stMin[k - 1][i + len]);
            stMax[k][i] = max(stMax[k - 1][i], stMax[k - 1][i + len]);
        }
    }
    auto rangeMin = [&](int l, int r) {
        int k = 31 - __builtin_clz((unsigned)(r - l + 1));
        return min(stMin[k][l], stMin[k][r - (1 << k) + 1]);
    };
    auto rangeMax = [&](int l, int r) {
        int k = 31 - __builtin_clz((unsigned)(r - l + 1));
        return max(stMax[k][l], stMax[k][r - (1 << k) + 1]);
    };

    long long cntll;
    if (!fo.nextLong(cntll) || cntll < n || cntll > 2200000LL) { puts("POINTS 0"); return 0; }
    int cnt = (int)cntll;
    vector<int> mn(cnt + 1), mx(cnt + 1), sz(cnt + 1);
    vector<uint64_t> h1(cnt + 1), h2(cnt + 1);
    for (int i = 1; i <= n; ++i) {
        mn[i] = mx[i] = a[i]; sz[i] = 1;
        h1[i] = val1[a[i]]; h2[i] = val2[a[i]];
    }
    for (int cur = n + 1; cur <= cnt; ++cur) {
        long long uu, vv;
        if (!fo.nextLong(uu) || !fo.nextLong(vv) || uu < 1 || vv < 1 || uu >= cur || vv >= cur) {
            puts("POINTS 0"); return 0;
        }
        int u = (int)uu, v = (int)vv;
        if (!(mx[u] < mn[v])) { puts("POINTS 0"); return 0; }
        mn[cur] = mn[u]; mx[cur] = mx[v];
        sz[cur] = sz[u] + sz[v];
        h1[cur] = h1[u] + h1[v];
        h2[cur] = h2[u] + h2[v];
    }
    vector<int> need(q);
    for (int i = 0; i < q; ++i) {
        long long x;
        if (!fo.nextLong(x) || x < 1 || x > cnt) { puts("POINTS 0"); return 0; }
        need[i] = (int)x;
    }
    if (fo.hasExtra()) { puts("POINTS 0"); return 0; }
    for (int i = 0; i < q; ++i) {
        int id = need[i], l = ql[i], r = qr[i];
        if (sz[id] != r - l + 1) { puts("POINTS 0"); return 0; }
        if (h1[id] != pref1[r] - pref1[l - 1] || h2[id] != pref2[r] - pref2[l - 1]) {
            puts("POINTS 0"); return 0;
        }
        if (mn[id] != rangeMin(l, r) || mx[id] != rangeMax(l, r)) { puts("POINTS 0"); return 0; }
    }
    double low = 100.0 * (1.0 - (double)cnt / 2200000.0);
    double score;
    if (low <= 60.0) score = max(0.0, low);
    else score = min(100.0, 60.0 + log(880000.0 / (double)cnt));
    cout << fixed << setprecision(10) << "POINTS " << score << "\n";
    return 0;
}
