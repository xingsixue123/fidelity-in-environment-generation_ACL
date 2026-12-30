// Deterministic generation of the test strings "sSt" from Tid.
#pragma once
#include <bits/stdc++.h>

namespace abgen {

struct SplitMix { uint64_t x; uint64_t next() { uint64_t z = (x += 0x9e3779b97f4a7c15ULL); z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; return z ^ (z >> 31); }
                  long long range(long long lo, long long hi) { return lo + (long long)(next() % (uint64_t)(hi - lo + 1)); } };

struct Case { std::string input; bool answer; };

inline std::string randStr(SplitMix& R, int len, int alpha) {
    std::string s(len, 'a');
    for (auto& c : s) c = (char)('a' + R.range(0, alpha - 1));
    return s;
}

// 10 strings per Tid. Total length budget keeps a program that runs at the execution limit on every
// string well inside the checker's time limit.
inline std::vector<Case> generate(long long tid) {
    SplitMix R{(uint64_t)tid * 0x2545F4914F6CDD1DULL + 0x23AB23ULL};
    const int baseL[10] = {1000, 980, 700, 500, 300, 150, 60, 20, 8, 3};
    // types: 0 = t is a substring of s, 1 = near miss (mutated substring), 2 = random t,
    //        3 = |t| > |s|, 4 = t == s
    int types[10] = {0, 1, 0, 1, 0, 2, 4, 3, 1, 0};
    for (int i = 9; i > 0; i--) { int j = (int)R.range(0, i); std::swap(types[i], types[j]); }
    std::vector<Case> out;
    for (int i = 0; i < 10; i++) {
        int L = baseL[i];
        if (L > 10) L -= (int)R.range(0, L / 20);       // small jitter, never above 1000
        else L = std::max(3, L - (int)R.range(0, 1));
        int alpha = (int)R.range(0, 9) < 1 ? 1 : ((int)R.range(0, 9) < 4 ? 2 : 3);
        int total = L - 1;                               // |s| + |t|
        int type = types[i];
        std::string s, t;
        for (int attempt = 0; attempt < 200; attempt++) {
            if (type == 3) {
                int ls = (int)R.range(1, std::max(1, (total - 1) / 2));
                int lt = total - ls;
                if (lt <= ls) { ls = 1; lt = total - 1; }
                s = randStr(R, ls, alpha);
                // t often extends s so that the prefix matches
                t = (R.range(0, 1) ? s + randStr(R, lt - ls, alpha) : randStr(R, lt, alpha));
            } else if (type == 4) {
                int ls = total / 2, lt = total - ls;
                if (ls != lt) { ls = lt = total / 2; }   // total odd: |s| = |t| = total/2, adjust below
                s = randStr(R, ls, alpha); t = s;
                if ((int)(s.size() + t.size()) != total) { s += (char)('a' + R.range(0, alpha - 1)); }  // t is a prefix of s
            } else {
                // choose |t|: mostly short/medium, sometimes long
                int maxT = std::max(1, total / 2);
                int pick = (int)R.range(0, 9);
                int lt = pick < 4 ? (int)R.range(1, std::min(maxT, 5)) : pick < 8 ? (int)R.range(1, std::max(1, maxT / 3)) : (int)R.range(1, maxT);
                int ls = total - lt;
                s = randStr(R, ls, alpha);
                if (type == 2) t = randStr(R, lt, alpha);
                else {
                    int pos = (int)R.range(0, ls - lt);
                    t = s.substr(pos, lt);
                    if (type == 1) {
                        if (alpha == 1) {  // only way to miss with one letter is a longer t
                            t = std::string(std::min(ls + 1, total - 1), 'a');
                            s = std::string(total - (int)t.size(), 'a');
                        } else {
                            int k = (int)R.range(0, lt - 1);
                            char c; do c = (char)('a' + R.range(0, std::max(alpha, 2) - 1)); while (c == t[k]);
                            t[k] = c;
                        }
                    }
                }
            }
            bool ans = s.find(t) != std::string::npos;
            bool want = (type == 0 || type == 4);
            if (ans == want || attempt == 199) break;
        }
        if (s.empty()) s = "a";
        if (t.empty()) t = "a";
        Case cs; cs.input = s + "S" + t; cs.answer = s.find(t) != std::string::npos;
        out.push_back(cs);
    }
    return out;
}

}  // namespace abgen
