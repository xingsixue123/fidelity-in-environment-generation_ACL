// Deterministic generator of A=B test strings from Tid.
// type = Tid % 100 selects the test family, the rest of Tid seeds a splitmix64 PRNG.
#pragma once
#include <string>
#include <vector>
#include <cstdint>

namespace abgen {

struct Rng {
    uint64_t s;
    explicit Rng(uint64_t seed) : s(seed ^ 0x9E3779B97F4A7C15ULL) {}
    uint64_t next() {
        uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31);
    }
    long long range(long long lo, long long hi) {  // inclusive
        return lo + (long long)(next() % (uint64_t)(hi - lo + 1));
    }
    double unit() { return (next() >> 11) * (1.0 / 9007199254740992.0); }
};

struct Case { std::string input; int answer; };

inline std::string randStr(Rng &r, int n, int alpha) {
    std::string s(n, 'a');
    for (auto &c : s) c = (char)('a' + r.range(0, alpha - 1));
    return s;
}
// low-entropy string: mostly 'a', occasional other letters
inline std::string sparseStr(Rng &r, int n, double p) {
    std::string s(n, 'a');
    for (auto &c : s) if (r.unit() < p) c = (char)('b' + r.range(0, 1));
    return s;
}

// Builds one case of total length L with |t| = lt (|s| = L-1-lt), using content style `style`.
inline Case makeCase(Rng &r, int L, int lt, int style) {
    int ls = L - 1 - lt;
    std::string s, t;
    switch (style) {
    case 0:  // uniform random s, t a substring of s
        s = randStr(r, ls, 3);
        if (lt <= ls) { int p = (int)r.range(0, ls - lt); t = s.substr(p, lt); }
        else t = randStr(r, lt, 3);
        break;
    case 1:  // uniform random s and t
        s = randStr(r, ls, 3); t = randStr(r, lt, 3);
        break;
    case 2:  // near miss: substring with one character changed
        s = randStr(r, ls, 3);
        if (lt <= ls) { int p = (int)r.range(0, ls - lt); t = s.substr(p, lt); }
        else t = randStr(r, lt, 3);
        { int q = (int)r.range(0, lt - 1); t[q] = (char)('a' + (t[q] - 'a' + r.range(1, 2)) % 3); }
        break;
    case 3: {  // low entropy (worst case for naive matching): s mostly 'a', t = a..a + x or substring
        double p = r.unit() < 0.5 ? 0.0 : 0.02;
        s = sparseStr(r, ls, p);
        if (r.unit() < 0.5) { t = std::string(lt, 'a'); t[lt - 1] = (char)('b' + r.range(0, 1)); }
        else if (lt <= ls) { int q = (int)r.range(0, ls - lt); t = s.substr(q, lt); }
        else t = sparseStr(r, lt, 0.02);
        if (r.unit() < 0.3 && lt <= ls) {  // place t at the very end of s
            s = s.substr(0, ls - lt) + t;
        }
        break;
    }
    default: {  // two-letter alphabet, periodic-ish
        s = randStr(r, ls, 2); t = randStr(r, lt, 2);
        if (r.unit() < 0.5 && lt <= ls) { int q = (int)r.range(0, ls - lt); t = s.substr(q, lt); }
        break;
    }
    }
    Case c;
    c.input = s + "S" + t;
    c.answer = s.find(t) != std::string::npos ? 1 : 0;
    return c;
}

// pick |t| for a string of total length L; if allowLonger, |t| may exceed |s|
inline int pickT(Rng &r, int L, bool allowLonger) {
    int maxT = allowLonger ? L - 2 : (L - 1) / 2;
    if (maxT < 1) maxT = 1;
    double u = r.unit();
    if (u < 0.25) return (int)r.range(1, std::min(maxT, 3));
    return (int)r.range(1, maxT);
}

struct Spec { int count; int lmin, lmax; bool longerT; };

inline std::vector<Case> generate(long long tid) {
    int type = (int)(tid % 100);
    Rng r((uint64_t)tid * 0x2545F4914F6CDD1DULL + 12345);
    std::vector<Case> out;
    // fixed edge cases present in every test
    const char *fixed[] = {"aSa", "aSb", "abSb", "abSc", "abcSabc", "abcSbca", "aaaSaa", "ababSbb"};
    for (const char *f : fixed) {
        std::string in = f;
        size_t p = in.find('S');
        std::string s = in.substr(0, p), t = in.substr(p + 1);
        out.push_back({in, s.find(t) != std::string::npos ? 1 : 0});
    }
    // families of random cases
    std::vector<Spec> specs;
    bool longer = (type == 3 || type == 4 || type == 7 || type == 8 || type == 9 || type == 10);
    if (type == 1 || type == 2 || type == 3 || type == 4) {
        specs = {{300, 3, 12, longer}, {60, 13, 60, longer}, {4, 200, 1000, longer}};
    } else if (type == 5 || type == 6) {
        specs = {{6, 3, 12, false}, {24, 30, 300, false}, {10, 300, 1000, false}};
    } else if (type >= 7 && type <= 10) {
        specs = {{150, 3, 12, true}, {40, 13, 200, true}, {6, 400, 1000, true}};
    } else {  // 11..16 and anything else
        specs = {{800, 3, 10, false}, {20, 13, 100, false}, {2, 900, 1000, false}};
    }
    for (auto &sp : specs) {
        for (int i = 0; i < sp.count; i++) {
            int L = (int)r.range(sp.lmin, sp.lmax);
            int lt = pickT(r, L, sp.longerT);
            int style = (int)r.range(0, 4);
            out.push_back(makeCase(r, L, lt, style));
        }
    }
    if (longer) {  // guarantee some |t| > |s| strings
        for (int i = 0; i < 6; i++) {
            int L = (int)r.range(4, i < 3 ? 12 : 300);
            int lt = (int)r.range(L / 2 + 1, L - 2);
            out.push_back(makeCase(r, L, lt, (int)r.range(0, 4)));
        }
    }
    return out;
}

}  // namespace abgen
