// Deterministic regeneration of the A=B test strings from Tid (family = Tid % 100,
// seed = Tid / 100), following the environment owner's description of the families.
#pragma once
#include <cstdint>
#include <string>
#include <utility>
#include <vector>

namespace gen23 {

struct Rng {
    uint64_t s;
    explicit Rng(uint64_t seed) : s(seed * 0x9E3779B97F4A7C15ULL + 0xABCDEFULL) {}
    uint64_t next() {
        uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31);
    }
    int range(int lo, int hi) { return lo + (int)(next() % (uint64_t)(hi - lo + 1)); }  // inclusive
    double unit() { return (double)(next() >> 11) * (1.0 / 9007199254740992.0); }
    std::string word(int n) {
        std::string w(n, 'a');
        for (auto& c : w) c = (char)('a' + range(0, 2));
        return w;
    }
};

inline std::string rep(char c, int n) { return std::string(n, c); }

// All a/b/c strings of length 1..6, ordered by length, then lexicographically.
inline std::vector<std::string> all_small() {
    std::vector<std::string> v;
    for (int L = 1; L <= 6; ++L) {
        int total = 1;
        for (int i = 0; i < L; ++i) total *= 3;
        for (int x = 0; x < total; ++x) {
            std::string w(L, 'a');
            int y = x;
            for (int i = L - 1; i >= 0; --i) { w[i] = (char)('a' + y % 3); y /= 3; }
            v.push_back(w);
        }
    }
    return v;
}

// Returns false for an unknown family.
inline bool generate(long long tid, std::vector<std::pair<std::string, std::string>>& out) {
    out.clear();
    int fam = (int)(tid % 100);
    Rng rng((uint64_t)(tid / 100));
    switch (fam) {
        case 1:  // four hand-picked pairs (two with answer 1)
            out.push_back({"abcabcabcab", "cabcab"});
            out.push_back({"cba", "cba"});
            out.push_back({"ab", "abc"});
            out.push_back({"abababababab", "abba"});
            return true;
        case 2:  // |s| = 10, t = slice of s, mutated 60% of the time
            for (int i = 0; i < 100; ++i) {
                std::string s = rng.word(10);
                int l = rng.range(0, 9), r = rng.range(0, 9);
                if (l > r) std::swap(l, r);
                std::string t = s.substr(l, r - l + 1);
                if (rng.unit() < 0.6) {
                    int p = rng.range(0, (int)t.size() - 1);
                    t[p] = (char)('a' + (t[p] - 'a' + rng.range(1, 2)) % 3);
                }
                out.push_back({s, t});
            }
            return true;
        case 3:  // suffix pairs of a random 10-letter string
            for (int i = 0; i < 100; ++i) {
                std::string w = rng.word(10);
                int a = rng.range(0, 9), b = rng.range(0, 9);
                out.push_back({w.substr(a), w.substr(b)});
            }
            return true;
        case 4:  // prefix pairs of a random 10-letter string
            for (int i = 0; i < 100; ++i) {
                std::string w = rng.word(10);
                int a = rng.range(1, 10), b = rng.range(1, 10);
                out.push_back({w.substr(0, a), w.substr(0, b)});
            }
            return true;
        case 5:  // periodic near-misses
            out.push_back({rep('c', 99) + "a", rep('c', 9) + "b"});  // L = 111, answer 0
            out.push_back({rep('c', 89) + "a", rep('c', 9) + "a"});  // L = 101, answer 1
            return true;
        case 6: {  // long strings
            out.push_back({rep('c', 599) + "a", rep('c', 99) + "b"});  // L = 701, answer 0
            std::string s = rng.word(500);
            out.push_back({s, s.substr(125, 250)});  // L = 751, answer 1
            return true;
        }
        default:
            if (fam >= 7 && fam <= 16) {  // block (fam-7) of all ordered pairs, s outer
                std::vector<std::string> w = all_small();
                long long N = (long long)w.size();
                long long tot = N * N;
                long long b = fam - 7;
                long long lo = b * tot / 10, hi = (b + 1) * tot / 10;
                out.reserve((size_t)(hi - lo));
                for (long long idx = lo; idx < hi; ++idx) out.push_back({w[idx / N], w[idx % N]});
                return true;
            }
            return false;
    }
}

}  // namespace gen23
