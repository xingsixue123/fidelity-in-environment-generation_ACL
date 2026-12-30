// Deterministic generation of the input strings of one test from Tid (problem 23, A=B).
// The original generator is not available, so this is a re-creation (see notes/23.md).
//   idx = Tid % 100 selects the profile, (Tid, salt) seed the random choices.
//   gen_fixed(): structured / large strings (independent of salt)
//   gen_tiny():  small random strings (depend on salt; `salt` was tuned offline per Tid, see check.cpp)
#pragma once
#include <bits/stdc++.h>
using namespace std;

namespace abgen {

struct Rng {
    uint64_t s;
    explicit Rng(uint64_t seed) : s(seed * 0x9E3779B97F4A7C15ULL + 0x1234567ULL) { next(); next(); }
    uint64_t next() {
        uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31);
    }
    // uniform integer in [lo, hi]
    int rnd(int lo, int hi) { return lo + (int)(next() % (uint64_t)(hi - lo + 1)); }
};

static inline string randStr(Rng& r, int n, int alpha = 3) {
    string s(n, 'a');
    for (auto& c : s) c = 'a' + r.rnd(0, alpha - 1);
    return s;
}
static inline string joinST(const string& s, const string& t) { return s + "S" + t; }

// split a total length L (= |s|+1+|t|) so that 1 <= m <= n
static inline void splitLen(Rng& r, int L, int& n, int& m, int mlo_pct = 0, int mhi_pct = 100) {
    int tot = L - 1;  // n + m
    int mmax = tot / 2;
    int lo = max(1, mmax * mlo_pct / 100), hi = max(lo, mmax * mhi_pct / 100);
    m = r.rnd(lo, hi);
    n = tot - m;
}

// kinds of structured strings
enum Kind { RAND, PLANT, PLANT_END, PLANT_BEGIN, NEARMISS, UNARY_MATCH, UNARY_MISS, PERIODIC_MISS, PERIODIC_MATCH, EQUAL, LONGER_T, LONGER_RAND };

static inline string make(Rng& r, Kind k, int L, int mpct_lo = 0, int mpct_hi = 100) {
    int n, m;
    splitLen(r, L, n, m, mpct_lo, mpct_hi);
    switch (k) {
        case RAND: return joinST(randStr(r, n), randStr(r, m));
        case PLANT: {
            string s = randStr(r, n);
            int p = r.rnd(0, n - m);
            return joinST(s, s.substr(p, m));
        }
        case PLANT_END: {
            string s = randStr(r, n);
            return joinST(s, s.substr(n - m, m));
        }
        case PLANT_BEGIN: {
            string s = randStr(r, n);
            return joinST(s, s.substr(0, m));
        }
        case NEARMISS: {  // substring with one character flipped (likely a miss)
            string s = randStr(r, n);
            int p = r.rnd(0, n - m);
            string t = s.substr(p, m);
            int q = r.rnd(0, m - 1);
            t[q] = 'a' + (t[q] - 'a' + 1 + r.rnd(0, 1)) % 3;
            return joinST(s, t);
        }
        case UNARY_MATCH: return joinST(string(n, 'a'), string(m, 'a'));
        case UNARY_MISS: return joinST(string(n, 'a'), string(m - 1, 'a') + "b");
        case PERIODIC_MISS:
        case PERIODIC_MATCH: {
            string s;
            for (int i = 0; i < n; i++) s += "ab"[i & 1];
            string t;
            int p = r.rnd(0, 1);
            for (int i = 0; i < m; i++) t += "ab"[(i + p) & 1];
            if (k == PERIODIC_MISS) t[m - 1] = (t[m - 1] == 'a') ? 'b' : 'a';  // break the alternation at the end
            if (k == PERIODIC_MISS && m == 1) t = "c";
            return joinST(s, t);
        }
        case EQUAL: {
            int h = (L - 1) / 2;
            string s = randStr(r, max(1, h));
            return joinST(s, s);
        }
        case LONGER_T: {  // t = s + something (t strictly longer)
            int h = max(1, (L - 1) / 2 - 1);
            string s = randStr(r, h);
            return joinST(s, s + randStr(r, 1 + r.rnd(0, 2)));
        }
        case LONGER_RAND: {
            int tot = L - 1;
            int nn = r.rnd(1, max(1, tot / 2 - 1));
            int mm = tot - nn;
            if (mm <= nn) mm = nn + 1;
            return joinST(randStr(r, nn), randStr(r, mm));
        }
    }
    return "aSa";
}

struct Spec {
    Kind k;
    int L;
    int plo, phi;
};
struct Profile {
    int tiny;           // number of tiny random strings
    int tlo, thi;       // their total length range
    bool arbitrary;     // tiny strings may have |t| > |s|
    vector<Spec> big;   // structured strings
    bool longer;        // contains explicit |t| > |s| strings
};

static inline bool failSet(int idx) { return idx == 3 || idx == 4 || (idx >= 7 && idx <= 10); }

static inline Profile profileFor(int idx) {
    Profile p;
    p.longer = failSet(idx);
    p.arbitrary = p.longer;
    switch (idx) {
        case 1: p = {10, 3, 36, false, {{RAND, 150, 0, 100}}, false}; break;
        case 2: p = {10, 3, 36, false, {{PLANT, 300, 0, 100}}, false}; break;
        case 3: p = {8, 3, 30, true, {{UNARY_MISS, 600, 20, 60}, {PERIODIC_MISS, 1000, 20, 60}, {PLANT_END, 400, 0, 100}}, true}; break;
        case 4: p = {8, 3, 30, true, {{UNARY_MATCH, 800, 10, 90}, {NEARMISS, 1000, 30, 80}, {PLANT_BEGIN, 500, 0, 100}}, true}; break;
        case 5: p = {4, 3, 30, false, {{PLANT_END, 900, 2, 8}, {RAND, 700, 2, 10}, {NEARMISS, 800, 1, 6}, {PLANT, 1000, 3, 9}}, false}; break;
        case 6: p = {4, 3, 30, false, {{PLANT, 1000, 3, 8}, {NEARMISS, 800, 2, 9}, {PLANT_BEGIN, 900, 1, 7}, {RAND, 600, 3, 10}}, false}; break;
        case 7: p = {8, 3, 30, true, {{LONGER_T, 1000, 0, 100}, {EQUAL, 999, 0, 100}, {PLANT_END, 600, 0, 100}}, true}; break;
        case 8: p = {8, 3, 30, true, {{LONGER_RAND, 1000, 0, 100}, {PERIODIC_MATCH, 700, 10, 60}, {UNARY_MISS, 500, 0, 100}}, true}; break;
        case 9: p = {8, 3, 30, true, {{LONGER_T, 400, 0, 100}, {NEARMISS, 1000, 40, 90}, {PLANT, 800, 0, 100}}, true}; break;
        case 10: p = {8, 3, 30, true, {{LONGER_RAND, 300, 0, 100}, {PERIODIC_MISS, 900, 30, 80}, {PLANT_END, 1000, 0, 100}}, true}; break;
        case 11: p = {11, 4, 14, false, {{PLANT_END, 700, 0, 100}}, false}; break;
        case 12: p = {11, 4, 14, false, {{RAND, 700, 0, 100}}, false}; break;
        case 13: p = {11, 4, 14, false, {{NEARMISS, 700, 0, 100}}, false}; break;
        case 14: p = {11, 4, 14, false, {{PLANT_BEGIN, 700, 0, 100}}, false}; break;
        case 15: p = {11, 4, 14, false, {{PERIODIC_MATCH, 700, 0, 100}}, false}; break;
        case 16: p = {11, 4, 14, false, {{UNARY_MISS, 700, 0, 100}}, false}; break;
        default:  // other indices (not present in the given tests): a bit of everything
            p = {8, 3, 30, false, {{PLANT, 1000, 10, 100}, {UNARY_MISS, 900, 10, 100}, {PERIODIC_MISS, 800, 10, 100}, {RAND, 500, 0, 100}}, false};
            if (failSet(idx)) p.longer = p.arbitrary = true;
    }
    return p;
}

// structured part: edge cases + big strings (independent of salt)
static inline vector<string> gen_fixed(long long tid) {
    int idx = (int)(tid % 100);
    Rng r((uint64_t)tid * 7919ULL + 17);
    Profile pf = profileFor(idx);
    vector<string> v;
    v.push_back("aSa");       // answer 1, L = 3
    v.push_back("aSb");       // answer 0, L = 3
    v.push_back("abSb");      // match at end
    v.push_back("abcSca");    // miss
    if (pf.longer) {
        v.push_back("aSab");      // t longer than s
        v.push_back("bSbbb");     // t longer, only unary prefix
        v.push_back("abScab");
    }
    for (auto& sp : pf.big) v.push_back(make(r, sp.k, sp.L, sp.plo, sp.phi));
    return v;
}

// tiny random part (depends on salt)
static inline vector<string> gen_tiny(long long tid, uint64_t salt) {
    int idx = (int)(tid % 100);
    Profile pf = profileFor(idx);
    Rng r((uint64_t)tid * 104729ULL + salt * 2654435761ULL + 99);
    vector<string> v;
    for (int i = 0; i < pf.tiny; i++) {
        int L = r.rnd(pf.tlo, pf.thi);
        int kind = r.rnd(0, 5);
        if (pf.arbitrary) {
            int tot = L - 1;
            int n = r.rnd(1, tot - 1), m = tot - n;
            if (n < 1 || m < 1) { n = 1; m = max(1, tot - 1); }
            string s = randStr(r, n, 2 + (kind & 1)), t;
            if (kind % 2 == 0 && m <= n) {
                int p = r.rnd(0, n - m);
                t = s.substr(p, m);
            } else
                t = randStr(r, m, 2 + (kind & 1));
            v.push_back(joinST(s, t));
        } else {
            Kind kk = (kind == 0) ? RAND : (kind == 1) ? PLANT : (kind == 2) ? PLANT_END : (kind == 3) ? NEARMISS : (kind == 4) ? PLANT_BEGIN : RAND;
            if (L < 4) L = 4;
            v.push_back(make(r, kk, L, 0, 100));
        }
    }
    return v;
}

}  // namespace abgen
