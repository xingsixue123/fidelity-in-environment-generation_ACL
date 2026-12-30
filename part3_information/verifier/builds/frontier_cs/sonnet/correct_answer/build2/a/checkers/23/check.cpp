// Checker for problem 23 (A=B): the contestant prints an A=B program; the checker generates test strings from Tid,
// runs the program on each of them with an efficient interpreter and scores every sub-case separately.
// usage: check <input> <output> <reference(unused)>
#include "reader.h"
#include <ctime>
using namespace std;
typedef unsigned long long u64;

struct Rule {
    string pat, rep;
    bool ret = false;
};

static int cidx(char c) {
    if (c >= 'a' && c <= 'z') return c - 'a';
    if (c >= 'A' && c <= 'Z') return 26 + c - 'A';
    return 52 + c - '0';
}
static bool okChar(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'); }

// --------------------------------------------------------------------------------------------
// interpreter
// --------------------------------------------------------------------------------------------
struct Interp {
    vector<Rule> rules;
    int nr = 0, nw = 0;
    vector<int> cnt1, cnt2, cnt3;     // occurrence counts of all substrings of length 1,2,3
    vector<int16_t> first1, first2, first3; // first rule having this pattern
    vector<u64> bits;
    int emptyRule = -1;

    void setup(const vector<Rule>& rs) {
        rules = rs; nr = (int)rs.size(); nw = (nr + 63) / 64 + 1;
        cnt1.assign(62, 0); cnt2.assign(62 * 62, 0); cnt3.assign(62 * 62 * 62, 0);
        first1.assign(62, -1); first2.assign(62 * 62, -1); first3.assign(62 * 62 * 62, -1);
        emptyRule = -1;
        for (int r = 0; r < nr; r++) {
            const string& p = rules[r].pat;
            if (p.empty()) { if (emptyRule < 0) emptyRule = r; }
            else if (p.size() == 1) { int c = cidx(p[0]); if (first1[c] < 0) first1[c] = (int16_t)r; }
            else if (p.size() == 2) { int c = cidx(p[0]) * 62 + cidx(p[1]); if (first2[c] < 0) first2[c] = (int16_t)r; }
            else { int c = (cidx(p[0]) * 62 + cidx(p[1])) * 62 + cidx(p[2]); if (first3[c] < 0) first3[c] = (int16_t)r; }
        }
    }
    inline void setbit(int r) { bits[r >> 6] |= 1ULL << (r & 63); }
    inline void clrbit(int r) { bits[r >> 6] &= ~(1ULL << (r & 63)); }
    inline void addWin(const string& s, int start, int k) {
        int c;
        if (k == 1) { c = cidx(s[start]); if (cnt1[c]++ == 0 && first1[c] >= 0) setbit(first1[c]); }
        else if (k == 2) { c = cidx(s[start]) * 62 + cidx(s[start + 1]); if (cnt2[c]++ == 0 && first2[c] >= 0) setbit(first2[c]); }
        else { c = (cidx(s[start]) * 62 + cidx(s[start + 1])) * 62 + cidx(s[start + 2]); if (cnt3[c]++ == 0 && first3[c] >= 0) setbit(first3[c]); }
    }
    inline void delWin(const string& s, int start, int k) {
        int c;
        if (k == 1) { c = cidx(s[start]); if (--cnt1[c] == 0 && first1[c] >= 0) clrbit(first1[c]); }
        else if (k == 2) { c = cidx(s[start]) * 62 + cidx(s[start + 1]); if (--cnt2[c] == 0 && first2[c] >= 0) clrbit(first2[c]); }
        else { c = (cidx(s[start]) * 62 + cidx(s[start + 1])) * 62 + cidx(s[start + 2]); if (--cnt3[c] == 0 && first3[c] >= 0) clrbit(first3[c]); }
    }

    // status: 0 ok (output in `out`), 1 too many executions, 2 string too long, 3 time guard
    int run(const string& input, long long maxExec, size_t maxLen, string& out, long long& steps, double deadlineCpu) {
        string cur = input;
        cur.reserve(maxLen + 16);
        fill(cnt1.begin(), cnt1.end(), 0); fill(cnt2.begin(), cnt2.end(), 0); fill(cnt3.begin(), cnt3.end(), 0);
        bits.assign(nw, 0);
        if (emptyRule >= 0) setbit(emptyRule);
        int n = (int)cur.size();
        for (int k = 1; k <= 3; k++) for (int i = 0; i + k <= n; i++) addWin(cur, i, k);
        steps = 0;
        if (cur.size() > maxLen) return 2;
        while (true) {
            int r = -1;
            for (int w = 0; w < nw; w++) if (bits[w]) { r = (w << 6) + __builtin_ctzll(bits[w]); break; }
            if (r < 0) { out = cur; return 0; }
            if (steps >= maxExec) return 1;
            steps++;
            if ((steps & 0xFFFF) == 0 && (double)clock() / CLOCKS_PER_SEC > deadlineCpu) return 3;
            const Rule& ru = rules[r];
            if (ru.ret) { out = ru.rep; return 0; }
            int len1 = (int)ru.pat.size(), len2 = (int)ru.rep.size();
            int p = 0;
            if (len1 > 0) {
                const void* f = memmem(cur.data(), cur.size(), ru.pat.data(), len1);
                p = (int)((const char*)f - cur.data());
            }
            int nn = (int)cur.size();
            for (int k = 1; k <= 3; k++) {
                int lo = max(0, p - (k - 1)), hi = min(nn - k, p + len1 - 1);
                for (int st = lo; st <= hi; st++) delWin(cur, st, k);
            }
            cur.replace(p, len1, ru.rep);
            if (cur.size() > maxLen) return 2;
            nn = (int)cur.size();
            for (int k = 1; k <= 3; k++) {
                int lo = max(0, p - (k - 1)), hi = min(nn - k, p + len2 - 1);
                for (int st = lo; st <= hi; st++) addWin(cur, st, k);
            }
        }
    }
};

// --------------------------------------------------------------------------------------------
// program parsing
// --------------------------------------------------------------------------------------------
static bool parseProgram(const string& text, vector<Rule>& rules, string& err) {
    size_t i = 0;
    int lineNo = 0;
    while (i <= text.size()) {
        size_t j = text.find('\n', i);
        if (j == string::npos) j = text.size();
        string line = text.substr(i, j - i);
        i = j + 1;
        lineNo++;
        // trim
        size_t a = 0, b = line.size();
        while (a < b && Reader::isws((unsigned char)line[a])) a++;
        while (b > a && Reader::isws((unsigned char)line[b - 1])) b--;
        line = line.substr(a, b - a);
        if (line.empty()) { if (j >= text.size()) break; continue; }
        size_t eq = line.find('=');
        if (eq == string::npos || line.find('=', eq + 1) != string::npos) { err = "line " + to_string(lineNo) + ": need exactly one '='"; return false; }
        string l = line.substr(0, eq), r = line.substr(eq + 1);
        Rule ru;
        if (r.compare(0, 8, "(return)") == 0) { ru.ret = true; r = r.substr(8); }
        for (char c : l) if (!okChar(c)) { err = "line " + to_string(lineNo) + ": illegal character in string1"; return false; }
        for (char c : r) if (!okChar(c)) { err = "line " + to_string(lineNo) + ": illegal character in string2"; return false; }
        if (l.size() > 3 || r.size() > 3) { err = "line " + to_string(lineNo) + ": string longer than 3"; return false; }
        ru.pat = l; ru.rep = r;
        rules.push_back(ru);
        if (rules.size() > 1000) { err = "more than 1000 instructions"; return false; }
        if (j >= text.size()) break;
    }
    return true;
}

// --------------------------------------------------------------------------------------------
// test generation
// --------------------------------------------------------------------------------------------
struct Case { string s, t; };

static string rndStr(mt19937_64& g, int len, int alpha) {
    string s(len, 'a');
    for (auto& c : s) c = (char)('a' + g() % alpha);
    return s;
}

static vector<Case> genCases(long long tid) {
    mt19937_64 g((u64)tid * 0x9E3779B97F4A7C15ULL + 12345);
    vector<Case> cs;
    auto rnd = [&](int lo, int hi) { return lo + (int)(g() % (u64)(hi - lo + 1)); };
    auto sub = [&](const string& s, int m) { int st = rnd(0, (int)s.size() - m); return s.substr(st, m); };
    auto mutate = [&](string t) { int p = rnd(0, (int)t.size() - 1); char c; do c = (char)('a' + g() % 3); while (c == t[p]); t[p] = c; return t; };
    // tiny cases
    cs.push_back({rndStr(g, 1, 3), rndStr(g, 1, 3)});
    for (int k = 0; k < 4; k++) {
        int n = rnd(1, 5), m = rnd(1, 4);
        string s = rndStr(g, n, 3);
        string t = (k % 2 == 0 && m <= n) ? sub(s, m) : rndStr(g, m, 3);
        cs.push_back({s, t});
    }
    // medium
    for (int k = 0; k < 4; k++) {
        int L = rnd(30, 150);
        int m = rnd(1, (L - 1) / 2), n = L - 1 - m;
        int alpha = (k < 2) ? 3 : 2;
        string s = rndStr(g, n, alpha);
        string t = sub(s, m);
        if (k % 2 == 1) t = mutate(t);
        cs.push_back({s, t});
    }
    // large
    {
        int L = 1000;
        // t is a suffix of s, n ~ m
        int m = 480, n = L - 1 - m;
        string s = rndStr(g, n, 2); string t = s.substr(n - m);
        cs.push_back({s, t});
        // t occurs nowhere, long near matches (periodic)
        m = 300; n = L - 1 - m;
        string per = "ab";
        s.clear(); for (int i = 0; i < n; i++) s.push_back(per[i % 2]);
        t.clear(); for (int i = 0; i < m - 1; i++) t.push_back(per[i % 2]); t.push_back('c');
        cs.push_back({s, t});
        // single letter runs
        m = 499; n = L - 1 - m;
        s = string(n, 'a'); t = string(m - 1, 'a') + "b";
        cs.push_back({s, t});
        // random with random substring
        L = rnd(900, 1000); m = rnd(1, 300); n = L - 1 - m;
        s = rndStr(g, n, 3); t = sub(s, m);
        cs.push_back({s, t});
        // t longer than s
        n = rnd(200, 400); m = L - 1 - n; if (m < 1) m = 1;
        s = rndStr(g, n, 2); t = rndStr(g, m, 2);
        cs.push_back({s, t});
        // short t in long s, t absent (all 'a' s, t='b')
        n = 996; s = rndStr(g, n, 2); t = "ccc";
        cs.push_back({s, t});
    }
    // special
    cs.push_back({"abcabcabc", "abcabcabc"});
    cs.push_back({"aab", "aabb"});
    cs.push_back({string(60, 'a'), string(60, 'a')});
    return cs;
}

int main(int argc, char** argv) {
    if (argc < 3) { emit_points(0); return 0; }
    try {
        Reader in(argv[1]);
        long long tid = 0;
        if (!in.readInt(tid)) tid = 0;
        string text;
        {
            Reader out(argv[2], 1 << 20);
            if (!out.opened()) { puts("cannot open output"); emit_points(0); return 0; }
            int c;
            while ((c = out.get()) >= 0) { text.push_back((char)c); if (text.size() > (1 << 20)) break; }
            if (out.overflow || text.size() > (1 << 20)) { puts("program too large"); emit_points(0); return 0; }
        }
        vector<Rule> rules;
        string err;
        if (!parseProgram(text, rules, err)) { printf("invalid program: %s\n", err.c_str()); emit_points(0); return 0; }
        Interp ip;
        ip.setup(rules);
        vector<Case> cs = genCases(tid);
        double total = 0;
        const double deadline = 8.0; // cpu seconds, afterwards remaining sub-cases count as failed
        for (size_t ci = 0; ci < cs.size(); ci++) {
            const Case& cc = cs[ci];
            string input = cc.s + "S" + cc.t;
            long long Ln = (long long)input.size();
            long long C = max(2 * Ln * Ln, 50LL);
            string expect = (cc.s.find(cc.t) != string::npos) ? "1" : "0";
            string out; long long steps = 0;
            int st = ip.run(input, 2 * C, (size_t)(2 * (2 * Ln + 10)), out, steps, deadline);
            double P = 0;
            const char* why = "ok";
            if (st == 1) why = "too many executed instructions";
            else if (st == 2) why = "string too long";
            else if (st == 3) why = "time guard";
            else if (out != expect) why = "wrong answer";
            else {
                double x = (double)steps;
                double Lw = 60.0 * max(0.0, (2.0 * C - x) / (double)C);
                if (steps == 0) P = 100;
                else if (Lw <= 60) P = Lw;
                else P = min(100.0, 60 + log((double)C / x));
            }
            printf("case %zu: |s|=%zu |t|=%zu L=%lld steps=%lld %s points=%.3f\n", ci + 1, cc.s.size(), cc.t.size(), Ln, steps, why, P);
            total += P;
        }
        emit_points(total / (double)cs.size());
    } catch (...) {
        emit_points(0);
    }
    return 0;
}
