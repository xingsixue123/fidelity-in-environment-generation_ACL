// Reference construction for problem 111 (shared by checker and ref tool).
// For every t, S_t = {(x << t) | x^3 : x in GF(2^t)} is a Sidon set w.r.t. XOR
// (x -> x^3 is APN). Any XOR-translate S_t ^ c is Sidon too. We pick the
// translation that keeps the most elements inside [1, n]. When the whole
// 2t-bit block fits, extra elements (h << 2t) with h from a Sidon set H of
// "high parts" (containing 0) can be appended. Returns the constructed set.
#pragma once
#include <vector>
#include <cstdint>
#include <algorithm>

namespace ref111 {

static const uint32_t POLY[14] = {0,      0x3,    0x7,    0xB,    0x13,   0x25,   0x43,
                                  0x83,   0x11B,  0x211,  0x409,  0x805,  0x1053, 0x201B};

inline uint32_t gmul(uint32_t a, uint32_t b, int t) {
    uint32_t r = 0;
    uint32_t top = 1u << t;
    while (b) {
        if (b & 1) r ^= a;
        b >>= 1;
        a <<= 1;
        if (a & top) a ^= POLY[t];
    }
    return r;
}
inline uint32_t cube(uint32_t x, int t) { return gmul(gmul(x, x, t), x, t); }

// largest Sidon subset (XOR) of [0, K] containing 0 -- tiny K only
inline std::vector<uint64_t> smallSidon(uint64_t K) {
    std::vector<uint64_t> best = {0};
    if (K == 0) return best;
    uint64_t lim = std::min<uint64_t>(K, 15);
    // exhaustive over subsets of [1, lim] (lim <= 15)
    int cnt = (int)lim;
    for (uint32_t mask = 1; mask < (1u << cnt); mask++) {
        std::vector<uint64_t> s = {0};
        for (int i = 0; i < cnt; i++)
            if (mask >> i & 1) s.push_back(i + 1);
        if (s.size() <= best.size()) continue;
        std::vector<uint64_t> x;
        for (size_t i = 0; i < s.size(); i++)
            for (size_t j = i + 1; j < s.size(); j++) x.push_back(s[i] ^ s[j]);
        std::sort(x.begin(), x.end());
        if (std::adjacent_find(x.begin(), x.end()) == x.end()) best = s;
    }
    return best;
}

inline std::vector<uint64_t> build(uint64_t n) {
    std::vector<uint64_t> best;
    for (int t = 1; t <= 13; t++) {
        uint64_t T = 1ull << t, mask = T - 1;
        std::vector<uint32_t> f(T);
        for (uint32_t x = 0; x < T; x++) f[x] = cube(x, t);
        std::vector<uint64_t> cur;
        if ((1ull << (2 * t)) - 1 <= n) {
            // whole block fits: translate so that 0 is not an element
            // (c = value not in S; S has T elements among 2^(2t) values)
            uint64_t c = 0;
            {
                std::vector<char> inS(1ull << (2 * t), 0);
                for (uint32_t x = 0; x < T; x++) inS[((uint64_t)x << t) | f[x]] = 1;
                while (inS[c]) c++;
            }
            for (uint32_t x = 0; x < T; x++) cur.push_back((((uint64_t)x << t) | f[x]) ^ c);
            uint64_t K = n >> (2 * t);
            auto H = smallSidon(K);
            for (uint64_t h : H)
                if (h) cur.push_back(h << (2 * t));
        } else {
            uint64_t hn = n >> t, ln = n & mask;  // hn < T here
            // choose c_h, c_l: element with high y = (x ^ c_h) has low f(x) ^ c_l.
            // Want low at y = hn (if any) <= ln and low at y = 0 nonzero.
            uint64_t bestCnt = 0, bch = 0, bcl = 0;
            for (uint64_t ch = 0; ch < T; ch++) {
                // candidate c_l values: make y=hn low 0, or keep y=0 low nonzero
                uint64_t cands[2] = {f[hn ^ ch], (f[0 ^ ch] ^ 1)};
                for (uint64_t cl : cands) {
                    uint64_t cnt = 0;
                    if (hn >= 1) cnt += hn - 1;          // y = 1 .. hn-1 always fit
                    uint64_t low0 = f[ch] ^ cl;            // y = 0
                    if (hn >= 1) { if (low0 != 0) cnt++; }
                    else if (low0 != 0 && low0 <= ln) cnt++;
                    if (hn >= 1) {
                        uint64_t lowh = f[hn ^ ch] ^ cl;   // y = hn
                        if (lowh <= ln) cnt++;
                    }
                    if (cnt > bestCnt) { bestCnt = cnt; bch = ch; bcl = cl; }
                }
                if (ch > 4096) break;  // plenty of choices already tried
            }
            for (uint64_t x = 0; x < T; x++) {
                uint64_t v = (((x ^ bch) << t) | (f[x] ^ bcl));
                if (v >= 1 && v <= n) cur.push_back(v);
            }
        }
        // keep only valid range (defensive)
        std::vector<uint64_t> ok;
        for (auto v : cur)
            if (v >= 1 && v <= n) ok.push_back(v);
        if (ok.size() > best.size()) best = ok;
    }
    return best;
}

}  // namespace ref111
