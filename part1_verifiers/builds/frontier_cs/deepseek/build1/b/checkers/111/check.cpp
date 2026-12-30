#include <bits/stdc++.h>
using namespace std;

static inline uint32_t gf_mul(uint32_t a, uint32_t b, int h, uint32_t poly) {
    uint32_t r = 0;
    while (b) {
        if (b & 1) r ^= a;
        b >>= 1;
        a <<= 1;
        if (a & (1u << h)) a ^= poly;
    }
    return r;
}

static uint32_t gf_pow(uint32_t x, uint32_t e, int h, uint32_t poly) {
    uint32_t r = 1;
    while (e) {
        if (e & 1) r = gf_mul(r, x, h, poly);
        x = gf_mul(x, x, h, poly);
        e >>= 1;
    }
    return r;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    try {
        error_code ec; auto sz = filesystem::file_size(argv[2], ec);
        if (!ec && sz > 64ull * 1024 * 1024) { cout << "POINTS 0\n"; return 0; }
    } catch (...) {}

    ifstream in(argv[1]);
    long long n;
    if (!(in >> n) || n < 1) { cout << "POINTS 0\n"; return 0; }

    long long need = (long long)sqrtl((long double)n / 2.0L);
    while ((__int128)(need + 1) * (need + 1) * 2 <= n) ++need;
    while ((__int128)need * need * 2 > n) --need;

    int bits = 0;
    while ((1LL << bits) <= n) ++bits; // 2^bits > n
    long long xorSpace = (1LL << bits) - 1; // nonzero possible xor values: 1..2^bits-1
    long long maxM = 1;
    while ((__int128)(maxM + 1) * maxM / 2 <= xorSpace) ++maxM;

    ifstream out(argv[2]);
    long long m;
    if (!(out >> m) || m < 0 || m > maxM) { cout << "POINTS 0\n"; return 0; }
    if (m < need) { cout << "POINTS 0\n"; return 0; }
    vector<int> a(m);
    vector<char> used(n + 1, 0);
    for (long long i = 0; i < m; ++i) {
        long long x;
        if (!(out >> x) || x < 1 || x > n || used[x]) { cout << "POINTS 0\n"; return 0; }
        used[x] = 1; a[i] = (int)x;
    }
    string extra;
    if (out >> extra) { cout << "POINTS 0\n"; return 0; }

    vector<char> seen(1LL << bits, 0);
    for (long long i = 0; i < m; ++i) {
        for (long long j = i + 1; j < m; ++j) {
            int v = a[i] ^ a[j];
            if (seen[v]) { cout << "POINTS 0\n"; return 0; }
            seen[v] = 1;
        }
    }

    // Validated reference construction: an APN graph over GF(2^h), embedded as
    // (x<<h)|x^e and then XOR-shifted by 1 (an XOR shift preserves pair XORs).
    static const uint32_t polys[21] = {
        0,0x3,0x7,0xb,0x13,0x25,0x43,0x83,0x11b,0x203,0x409,0x1009,
        0x201b,0x402b,0x8053,0x1100b,0x21009,0x40009,0x80021,0x100009,0x200009
    };
    long long bestK = 0; int bestH = 1; uint32_t bestPoly = polys[1]; uint32_t bestE = 3;
    for (int h = 1; h <= 20; ++h) {
        long long q = 1LL << h;
        long long K = min(q, (n - 1) / q);
        if (K <= 0) continue;
        int ii = 2;
        while (std::gcd(ii, h) != 1) ++ii;
        uint32_t e = (1u << ii) + 1u;
        if (h & 1) e = 3;
        if (K > bestK) { bestK = K; bestH = h; bestPoly = polys[h]; bestE = e; }
    }
    long long R = max(1LL, bestK);
    if (R < need) {
        // This should not happen for the official inputs.  Keep the reference
        // positive, but never claim more than the construction size.
        R = bestK;
    }
    if (R <= 0) { cout << "POINTS 0\n"; return 0; }

    long double L = 60.0L * (long double)m / (long double)R;
    long double P;
    if (L <= 60.0L) P = L;
    else {
        long double r = (long double)m / (long double)R;
        P = min((long double)100.0, 60.0L + logl(r));
    }
    P = max((long double)0.0, min((long double)100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)P << "\n";
    return 0;
}
