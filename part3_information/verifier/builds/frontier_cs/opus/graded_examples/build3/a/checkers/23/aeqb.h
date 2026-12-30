// A=B interpreter with incremental substring counts (for fast "first applicable line").
#pragma once
#include <bits/stdc++.h>

struct ABProgram {
    struct Ins { std::string a, b; bool ret; int key; };
    std::vector<Ins> ins;
    std::string err;
    static int code(char c) {
        if (c >= 'a' && c <= 'z') return 1 + (c - 'a');
        if (c >= 'A' && c <= 'Z') return 27 + (c - 'A');
        if (c >= '0' && c <= '9') return 53 + (c - '0');
        return -1;
    }
    static bool okstr(const std::string& s) { if (s.size() > 3) return false; for (char c : s) if (code(c) < 0) return false; return true; }
    static int keyOf(const char* s, int len) { // len 1..3
        int k = 0; for (int i = 0; i < len; i++) k = k * 63 + code(s[i]);
        static const int off[4] = {0, 0, 63, 63 + 63 * 63};
        return off[len] + k;
    }
    static const int NKEYS = 63 + 63 * 63 + 63 * 63 * 63 + 10;
    // parse program text; returns false on syntax error
    bool parse(const std::string& text, int maxIns = 1000) {
        std::vector<std::string> lines; std::string cur;
        for (char ch : text) { if (ch == '\n') { lines.push_back(cur); cur.clear(); } else cur.push_back(ch); }
        lines.push_back(cur);
        for (auto& l : lines) {
            // trim surrounding whitespace
            size_t s = 0, e = l.size();
            while (s < e && isspace((unsigned char)l[s])) s++;
            while (e > s && isspace((unsigned char)l[e - 1])) e--;
            std::string t = l.substr(s, e - s);
            if (t.empty()) continue;
            size_t eq = t.find('='); 
            if (eq == std::string::npos || t.find('=', eq + 1) != std::string::npos) { err = "line without exactly one '='"; return false; }
            Ins in; in.a = t.substr(0, eq); std::string rhs = t.substr(eq + 1); in.ret = false;
            if (rhs.compare(0, 8, "(return)") == 0) { in.ret = true; rhs = rhs.substr(8); }
            in.b = rhs;
            if (!okstr(in.a) || !okstr(in.b)) { err = "bad characters or length"; return false; }
            in.key = in.a.empty() ? -1 : keyOf(in.a.data(), in.a.size());
            ins.push_back(in);
            if ((int)ins.size() > maxIns) { err = "too many instructions"; return false; }
        }
        return true;
    }
};

struct ABRunner {
    const ABProgram& P;
    std::vector<int> cnt;                       // substring counts (only keys used by some instruction matter)
    std::vector<std::vector<int>> byKey;        // key -> instruction indices
    std::vector<char> used;
    std::vector<uint64_t> act;                  // active instruction bitset
    int emptyFirst = -1;                        // first instruction with empty lhs
    double deadline = -1;                       // CPU seconds; run() returns 4 when exceeded
    explicit ABRunner(const ABProgram& p) : P(p) {
        cnt.assign(ABProgram::NKEYS, 0); used.assign(ABProgram::NKEYS, 0);
        byKey.assign(ABProgram::NKEYS, {});
        for (int i = 0; i < (int)P.ins.size(); i++) {
            if (P.ins[i].key < 0) { if (emptyFirst < 0) emptyFirst = i; }
            else { byKey[P.ins[i].key].push_back(i); used[P.ins[i].key] = 1; }
        }
        act.assign((P.ins.size() + 64) / 64 + 1, 0);
        for (int k = 1; k <= 62; k++) used[k] = 1;   // always count single characters
    }
    // leftmost occurrence of pattern a (|a| in 1..3), known to occur
    int findLeftmost(const char* s, int len, const std::string& a) {
        int m = a.size();
        if (m == 1) { const void* q = memchr(s, a[0], len); return q ? (int)((const char*)q - s) : -1; }
        int j = 0; int best = INT_MAX;
        for (int i = 0; i < m; i++) { int c = cnt[ABProgram::code(a[i])]; if (c < best) { best = c; j = i; } }
        if ((long long)best * 16 > len) {  // every character of the pattern is common: generic search
            const void* q = memmem(s, len, a.data(), m); return q ? (int)((const char*)q - s) : -1;
        }
        const char* p = s + j; const char* end = s + len;
        while (p < end) {
            const char* q = (const char*)memchr(p, a[j], end - p);
            if (!q) return -1;
            int st = (int)(q - s) - j;
            if (st + m <= len && memcmp(s + st, a.data(), m) == 0) return st;
            p = q + 1;
        }
        return -1;
    }
    inline void inc(int k) { if (!used[k]) return; if (cnt[k]++ == 0) for (int i : byKey[k]) act[i >> 6] |= 1ULL << (i & 63); }
    inline void dec(int k) { if (!used[k]) return; if (--cnt[k] == 0) for (int i : byKey[k]) act[i >> 6] &= ~(1ULL << (i & 63)); }
    void addRange(const char* s, int len, int from, int to, int sign) { // substrings starting in [from,to)
        for (int q = std::max(0, from); q < to && q < len; q++)
            for (int k = 1; k <= 3 && q + k <= len; k++) {
                int key = ABProgram::keyOf(s + q, k);
                if (key < 0) continue;
                if (sign > 0) inc(key); else dec(key);
            }
    }
    // result: 0 ok (out set), 1 exec limit, 2 length limit, 3 internal error, 4 checker time budget exhausted
    // input string may contain 'S' (fine: uppercase) - all input chars are in the alphabet
    int run(const std::string& input, long long maxExec, int maxLen, std::string& out, long long& E) {
        std::fill(act.begin(), act.end(), 0);
        for (int k = 0; k < ABProgram::NKEYS; k++) if (cnt[k]) cnt[k] = 0;
        std::vector<char> buf(maxLen + 8);
        int len = input.size();
        memcpy(buf.data(), input.data(), len);
        char* s = buf.data();
        addRange(s, len, 0, len, +1);
        E = 0;
        const int nw = act.size();
        while (true) {
            if ((E & 0xFFFF) == 0 && deadline > 0 && (double)clock() / CLOCKS_PER_SEC > deadline) return 4;
            int first = INT_MAX;
            for (int w = 0; w < nw; w++) if (act[w]) { first = w * 64 + __builtin_ctzll(act[w]); break; }
            if (emptyFirst >= 0 && emptyFirst < first) first = emptyFirst;
            if (first == INT_MAX) { out.assign(s, len); return 0; }
            const ABProgram::Ins& in = P.ins[first];
            E++;
            if (E > maxExec) return 1;
            if (in.ret) { out = in.b; return 0; }
            int a = in.a.size(), b = in.b.size();
            int p;
            if (a == 0) p = 0;
            else p = findLeftmost(s, len, in.a);
            if (p < 0) return 3;  // internal inconsistency (should not happen)
            if (len - a + b > maxLen) return 2;
            addRange(s, len, p - 2, p + a, -1);
            if (a != b) memmove(s + p + b, s + p + a, len - p - a);
            memcpy(s + p, in.b.data(), b);
            len = len - a + b;
            addRange(s, len, p - 2, p + b, +1);
        }
    }
};
