// A=B interpreter engine (header-only), used by check.cpp and by tools.
#pragma once
#include <bits/stdc++.h>
using namespace std;

namespace ab {

static const int MAXLINES = 1000;
static const int NW = (MAXLINES + 63) / 64;  // 16 words

struct Prog {
    vector<string> s1, s2;
    vector<char> ret;
};

static inline int cidx(unsigned char c) {
    if (c >= 'a' && c <= 'z') return c - 'a';
    if (c >= 'A' && c <= 'Z') return 26 + c - 'A';
    if (c >= '0' && c <= '9') return 52 + c - '0';
    return -1;
}
static inline bool okchar(unsigned char c) { return cidx(c) >= 0; }

// Parse the contestant's program.  Returns "" if fine, otherwise an error text.
// Lines: split on '\n', trailing '\r', ' ', '\t' stripped; completely blank lines skipped.
static string parseProgram(const string& text, Prog& P) {
    size_t pos = 0;
    int lineno = 0;
    while (pos < text.size()) {
        size_t e = text.find('\n', pos);
        if (e == string::npos) e = text.size();
        string line = text.substr(pos, e - pos);
        pos = e + 1;
        lineno++;
        while (!line.empty() && (line.back() == '\r' || line.back() == ' ' || line.back() == '\t')) line.pop_back();
        if (line.empty()) continue;
        size_t eq = line.find('=');
        if (eq == string::npos) return "line " + to_string(lineno) + ": no '='";
        if (line.find('=', eq + 1) != string::npos) return "line " + to_string(lineno) + ": more than one '='";
        string a = line.substr(0, eq), b = line.substr(eq + 1);
        char r = 0;
        const string RET = "(return)";
        if (b.compare(0, RET.size(), RET) == 0) {
            r = 1;
            b = b.substr(RET.size());
        }
        for (unsigned char c : a)
            if (!okchar(c)) return "line " + to_string(lineno) + ": bad char in string1";
        for (unsigned char c : b)
            if (!okchar(c)) return "line " + to_string(lineno) + ": bad char in string2";
        if (a.size() > 3 || b.size() > 3) return "line " + to_string(lineno) + ": string too long";
        if ((int)P.s1.size() >= MAXLINES) return "too many lines";
        P.s1.push_back(a);
        P.s2.push_back(b);
        P.ret.push_back(r);
    }
    return "";
}

struct Result {
    int status = 0;  // 0 finished, 1 execution limit exceeded, 2 length limit exceeded, 3 internal error
    long long execs = 0;
    size_t maxlen = 0;
    string out;
};

class Machine {
   public:
    static const int N1 = 62, N2 = 62 * 62, N3 = 62 * 62 * 62;
    static const int TOT = N1 + N2 + N3;
    const Prog& P;
    int nl;
    vector<int> cnt;
    vector<int16_t> midx;           // ngram id -> mask index or -1
    vector<array<uint64_t, NW>> masks;
    uint64_t active[NW];
    vector<int> lineGram;           // ngram id of each line (-1 for empty string1)

    explicit Machine(const Prog& p) : P(p) {
        nl = P.s1.size();
        cnt.assign(TOT, 0);
        midx.assign(TOT, -1);
        lineGram.assign(nl, -1);
        for (int i = 0; i < nl; i++) {
            const string& a = P.s1[i];
            if (a.empty()) continue;
            int g = gramId(a.data(), a.size());
            lineGram[i] = g;
            if (midx[g] < 0) {
                midx[g] = masks.size();
                array<uint64_t, NW> z;
                z.fill(0);
                masks.push_back(z);
            }
            masks[midx[g]][i >> 6] |= 1ULL << (i & 63);
        }
    }
    static inline int gramId(const char* s, int n) {
        if (n == 1) return cidx(s[0]);
        if (n == 2) return N1 + cidx(s[0]) * 62 + cidx(s[1]);
        return N1 + N2 + (cidx(s[0]) * 62 + cidx(s[1])) * 62 + cidx(s[2]);
    }
    inline void inc(int g) {
        if (cnt[g]++ == 0) {
            int m = midx[g];
            if (m >= 0) {
                const auto& mk = masks[m];
                for (int w = 0; w < NW; w++) active[w] |= mk[w];
            }
        }
    }
    inline void dec(int g) {
        if (--cnt[g] == 0) {
            int m = midx[g];
            if (m >= 0) {
                const auto& mk = masks[m];
                for (int w = 0; w < NW; w++) active[w] &= ~mk[w];
            }
        }
    }
    // add / remove all n-grams (n=1..3) with start in [lo, hi] (clamped) of string s
    template <bool ADD>
    inline void gramsRange(const string& s, long lo, long hi, int n) {
        long L = s.size();
        if (lo < 0) lo = 0;
        if (hi > L - n) hi = L - n;
        for (long i = lo; i <= hi; i++) {
            int g = gramId(s.data() + i, n);
            if (ADD) inc(g); else dec(g);
        }
    }

    Result run(const string& input, long long execLimit, size_t lenLimit) {
        Result R;
        fill(cnt.begin(), cnt.end(), 0);
        for (int w = 0; w < NW; w++) active[w] = 0;
        for (int i = 0; i < nl; i++)
            if (P.s1[i].empty()) active[i >> 6] |= 1ULL << (i & 63);
        string cur = input;
        for (int n = 1; n <= 3; n++) gramsRange<true>(cur, 0, (long)cur.size(), n);
        R.maxlen = cur.size();
        while (true) {
            int line = -1;
            for (int w = 0; w < NW; w++)
                if (active[w]) {
                    line = w * 64 + __builtin_ctzll(active[w]);
                    break;
                }
            if (line < 0) {
                R.out = cur;
                return R;
            }
            if (R.execs >= execLimit) {
                R.status = 1;
                R.execs++;
                return R;
            }
            R.execs++;
            const string& a = P.s1[line];
            const string& b = P.s2[line];
            if (P.ret[line]) {
                R.out = b;
                return R;
            }
            long p = 0;
            if (!a.empty()) {
                size_t f = (a.size() == 1) ? ([&]() {
                    const void* q = memchr(cur.data(), a[0], cur.size());
                    return q ? (size_t)((const char*)q - cur.data()) : string::npos;
                })()
                                           : cur.find(a);
                if (f == string::npos) {  // cannot happen (active-set invariant); fail safe
                    R.status = 3;
                    return R;
                }
                p = (long)f;
            }
            long k1 = a.size(), k2 = b.size();
            for (int n = 1; n <= 3; n++) gramsRange<false>(cur, p - n + 1, p + k1 - 1, n);
            cur.replace(p, k1, b);
            for (int n = 1; n <= 3; n++) gramsRange<true>(cur, p - n + 1, p + k2 - 1, n);
            if (cur.size() > R.maxlen) R.maxlen = cur.size();
            if (cur.size() > lenLimit) {
                R.status = 2;
                return R;
            }
        }
    }
};

}  // namespace ab
