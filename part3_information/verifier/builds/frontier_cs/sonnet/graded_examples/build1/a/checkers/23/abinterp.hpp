// A=B interpreter. Step cost is ~O(1) in the number of rules: we keep counts of all
// 1/2/3-grams of the current string and a bitset of "applicable" rules (pattern occurs).
#pragma once
#include <bits/stdc++.h>
using namespace std;

struct ABRule { string a, b; bool ret; };

static inline int abcode(char c) {
    if (c >= 'a' && c <= 'z') return c - 'a' + 1;      // 1..26
    if (c >= 'A' && c <= 'Z') return c - 'A' + 27;     // 27..52
    return c - '0' + 53;                               // 53..62
}
static inline bool abok(char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
}
static const int AB_B = 63;
static const int AB_NG = 4096 + 63 * 63 * 63;
static inline int abgram(const char* s, int n) {
    if (n == 1) return abcode(s[0]);
    if (n == 2) return 64 + abcode(s[0]) * AB_B + abcode(s[1]);
    return 4096 + (abcode(s[0]) * AB_B + abcode(s[1])) * AB_B + abcode(s[2]);
}

struct ABProgram {
    vector<ABRule> rules;
    // returns "" on success, else error text
    string parse(const vector<string>& lines) {
        rules.clear();
        for (auto& ln : lines) {
            size_t eq = ln.find('=');
            if (eq == string::npos) return "line without '='";
            if (ln.find('=', eq + 1) != string::npos) return "more than one '='";
            string a = ln.substr(0, eq), b = ln.substr(eq + 1);
            ABRule r; r.ret = false;
            static const string R = "(return)";
            if (b.compare(0, R.size(), R) == 0) { r.ret = true; b = b.substr(R.size()); }
            for (char c : a) if (!abok(c)) return "illegal char in string1";
            for (char c : b) if (!abok(c)) return "illegal char in string2";
            if (a.size() > 3 || b.size() > 3) return "string longer than 3";
            r.a = a; r.b = b;
            rules.push_back(r);
        }
        return "";
    }
};

struct ABResult {
    int status;       // 0 ok, 1 too many steps, 2 string too long
    string out;
    long long steps;
};

struct ABRunner {
    const ABProgram& P;
    int nr;
    vector<uint16_t> cnt;
    vector<int> slot;                 // gram code -> group id or -1
    vector<vector<int>> group;        // group id -> rules (indices)
    vector<uint64_t> bits;
    int nw;
    explicit ABRunner(const ABProgram& p) : P(p) {
        nr = (int)p.rules.size();
        cnt.assign(AB_NG, 0);
        slot.assign(AB_NG, -1);
        nw = nr / 64 + 1;
        bits.assign(nw, 0);
        for (int i = 0; i < nr; i++) {
            const string& a = p.rules[i].a;
            if (a.empty()) { bits[i >> 6] |= 1ULL << (i & 63); continue; }
            int g = abgram(a.data(), (int)a.size());
            if (slot[g] < 0) { slot[g] = (int)group.size(); group.emplace_back(); }
            group[slot[g]].push_back(i);
        }
    }
    inline void bump(int g, int d) {
        if (d > 0) {
            if (cnt[g]++ == 0 && slot[g] >= 0) for (int r : group[slot[g]]) bits[r >> 6] |= 1ULL << (r & 63);
        } else {
            if (--cnt[g] == 0 && slot[g] >= 0) for (int r : group[slot[g]]) bits[r >> 6] &= ~(1ULL << (r & 63));
        }
    }
    // update n-grams overlapping [p, p+len) of string s (length L) by delta
    inline void upd(const string& s, int p, int len, int d) {
        int L = (int)s.size();
        for (int n = 1; n <= 3; n++) {
            int lo = max(0, p - n + 1), hi = min(p + len - 1, L - n);
            for (int i = lo; i <= hi; i++) bump(abgram(s.data() + i, n), d);
        }
    }
    ABResult run(const string& input, long long maxSteps, size_t maxLen) {
        ABResult res; res.status = 0; res.steps = 0;
        string s = input;
        upd(s, 0, (int)s.size(), +1);
        // note: for p=0,len=|s| the windows i in [0, |s|-1] with i+n<=L: all n-grams. ok.
        while (true) {
            int r = -1;
            for (int w = 0; w < nw; w++) if (bits[w]) { r = w * 64 + __builtin_ctzll(bits[w]); break; }
            if (r < 0) { res.out = s; break; }
            if (++res.steps > maxSteps) { res.status = 1; break; }
            const ABRule& R = P.rules[r];
            if (R.ret) { res.out = R.b; break; }
            int p = R.a.empty() ? 0 : (int)s.find(R.a);
            upd(s, p, (int)R.a.size(), -1);
            s.replace(p, R.a.size(), R.b);
            if (s.size() > maxLen) { res.status = 2; break; }
            upd(s, p, (int)R.b.size(), +1);
        }
        // reset counters / bits for next run
        if (res.status == 2) { /* string was modified w/o update of new grams */ }
        return res;
    }
    // full reset (cheap enough: only done once per string)
    void reset() {
        fill(cnt.begin(), cnt.end(), 0);
        fill(bits.begin(), bits.end(), 0);
        for (int i = 0; i < nr; i++) if (P.rules[i].a.empty()) bits[i >> 6] |= 1ULL << (i & 63);
    }
};
