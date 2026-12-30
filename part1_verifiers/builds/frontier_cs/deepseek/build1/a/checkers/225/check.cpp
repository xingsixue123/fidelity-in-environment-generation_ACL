#include <bits/stdc++.h>
using namespace std;

static void pts(long double p) {
    if (!isfinite((double)p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    cout.setf(ios::fixed);
    cout << setprecision(10) << "POINTS " << (double)p << "\n";
}

static long long fileSize(const char* path) {
    ifstream f(path, ios::binary | ios::ate);
    if (!f) return -1;
    return (long long)f.tellg();
}

struct FastInput {
    static constexpr int BUF = 1 << 20;
    FILE* f = nullptr;
    char buf[BUF];
    int pos = 0, len = 0;
    FastInput() = default;
    explicit FastInput(const char* name) { f = fopen(name, "rb"); }
    ~FastInput() { if (f) fclose(f); }
    bool ok() const { return f != nullptr; }
    int get() {
        if (pos >= len) {
            len = (int)fread(buf, 1, BUF, f);
            pos = 0;
            if (len <= 0) return EOF;
        }
        return (unsigned char)buf[pos++];
    }
    bool readInt(long long &x) {
        int c = get();
        while (c != EOF && c <= ' ') c = get();
        if (c == EOF) return false;
        int sg = 1;
        if (c == '-') { sg = -1; c = get(); }
        if (c < '0' || c > '9') return false;
        long long v = 0;
        while (c >= '0' && c <= '9') {
            if (v < (1LL << 58)) v = v * 10 + (c - '0');
            c = get();
        }
        x = sg * v;
        return true;
    }
    bool hasMore() {
        int c = get();
        while (c != EOF && c <= ' ') c = get();
        if (c == EOF) return false;
        // Caller only needs to know whether trailing non-whitespace exists.
        return true;
    }
};

struct Node {
    unsigned long long h1 = 0, h2 = 0;
    int mn = 0, mx = 0, cnt = 0;
    unsigned int sumv = 0;
};

static inline uint64_t splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    if (argc < 3) { pts(0); return 0; }
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 128'000'000) { pts(0); return 0; }
    FastInput in(argv[1]), out(argv[2]);
    if (!in.ok() || !out.ok()) { pts(0); return 0; }
    long long nll, qll;
    if (!in.readInt(nll) || !in.readInt(qll) || nll < 1 || qll < 1 ||
        nll > 4096 || qll > 65536) { pts(0); return 0; }
    int n = (int)nll, q = (int)qll;
    vector<int> a(n + 1);
    for (int i = 1; i <= n; ++i) {
        long long v;
        if (!in.readInt(v) || v < 1 || v > n) { pts(0); return 0; }
        a[i] = (int)v;
    }

    vector<unsigned long long> rnd1(n + 1), rnd2(n + 1);
    uint64_t seed = 0x123456789abcdef0ULL ^ (uint64_t)n ^ ((uint64_t)q << 32);
    for (int i = 1; i <= n; ++i) {
        rnd1[i] = splitmix64(seed + (uint64_t)i * 0x9e3779b97f4a7c15ULL);
        rnd2[i] = splitmix64(seed ^ ((uint64_t)i * 0xd1b54a32d192ed03ULL));
    }
    vector<int> ql(q), qr(q);
    for (int i = 0; i < q; ++i) {
        long long l, r;
        if (!in.readInt(l) || !in.readInt(r) || l < 1 || r < l || r > n) {
            pts(0); return 0;
        }
        ql[i] = (int)l; qr[i] = (int)r;
    }

    long long cntE;
    if (!out.readInt(cntE) || cntE < n || cntE > 2200000LL) { pts(0); return 0; }
    vector<Node> st((size_t)cntE + 1);
    for (int i = 1; i <= n; ++i) {
        int val = a[i];
        st[i].h1 = rnd1[val];
        st[i].h2 = rnd2[val];
        st[i].mn = st[i].mx = val;
        st[i].cnt = 1;
        st[i].sumv = (unsigned int)val;
    }

    for (long long id = n + 1; id <= cntE; ++id) {
        long long u, v;
        if (!out.readInt(u) || !out.readInt(v)) { pts(0); return 0; }
        if (u < 1 || v < 1 || u >= id || v >= id) { pts(0); return 0; }
        Node &A = st[(size_t)u], &B = st[(size_t)v], &C = st[(size_t)id];
        if (A.mx >= B.mn) { pts(0); return 0; }
        C.h1 = A.h1 ^ B.h1;
        C.h2 = A.h2 ^ B.h2;
        C.mn = A.mn;
        C.mx = B.mx;
        C.cnt = A.cnt + B.cnt;
        C.sumv = A.sumv + B.sumv;
    }

    // Prefix hashes for the required index intervals.
    vector<unsigned long long> p1(n + 1, 0), p2(n + 1, 0);
    vector<unsigned int> ps(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        int val = a[i];
        p1[i] = p1[i - 1] ^ rnd1[val];
        p2[i] = p2[i - 1] ^ rnd2[val];
        ps[i] = ps[i - 1] + (unsigned int)val;
    }
    for (int i = 0; i < q; ++i) {
        long long k;
        if (!out.readInt(k) || k < 1 || k > cntE) { pts(0); return 0; }
        int l = ql[i], r = qr[i];
        const Node &now = st[(size_t)k];
        unsigned long long h1 = p1[r] ^ p1[l - 1];
        unsigned long long h2 = p2[r] ^ p2[l - 1];
        unsigned int sv = ps[r] - ps[l - 1];
        int mn = n + 1, mx = 0;
        for (int j = l; j <= r; ++j) {
            mn = min(mn, a[j]);
            mx = max(mx, a[j]);
        }
        if (now.h1 != h1 || now.h2 != h2 || now.sumv != sv ||
            now.cnt != r - l + 1 || now.mn != mn || now.mx != mx) {
            pts(0); return 0;
        }
    }
    if (out.hasMore()) { pts(0); return 0; }

    long double c = (long double)cntE;
    long double P;
    if (cntE == 0) {
        P = 100;
    } else {
        long double low = 100.0L * (1.0L - c / 2200000.0L);
        if (low <= 60.0L) {
            P = max((long double)0, low);
        } else {
            long double r = 880000.0L / c;
            P = min((long double)100, 60.0L + logl(r));
        }
    }
    pts(P);
    return 0;
}
