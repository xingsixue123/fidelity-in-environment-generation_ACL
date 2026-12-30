// Checker for problem 23 (A=B).  usage: check <input (Tid)> <contestant output (an A=B program)> <reference(ignored)>
// The checker derives a deterministic set of input strings "sSt" from Tid, runs the contestant's A=B program on each of them
// and scores every string separately (mean over strings).
#include <bits/stdc++.h>
using namespace std;
typedef long long ll;
typedef unsigned long long u64;

static void finish(double p, const string& msg) {
    if (!(p >= 0)) p = 0;
    if (p > 100) p = 100;
    string m = msg; for (char& ch : m) if ((unsigned char)ch < 32 || (unsigned char)ch > 126) ch = '?';
    if (m.size() > 600) m.resize(600);
    printf("%s\nPOINTS %.6f\n", m.c_str(), p);
    exit(0);
}

// ---------------------------------------------------------------- program parsing
struct Instr { string a, b; bool ret; };
static int cmap(char c) {            // 1..62 for alphanumerics, 0 otherwise
    if (c >= 'a' && c <= 'z') return 1 + (c - 'a');
    if (c >= 'A' && c <= 'Z') return 27 + (c - 'A');
    if (c >= '0' && c <= '9') return 53 + (c - '0');
    return 0;
}
static int codeOf(const char* s, int len) { int c = 0, m = 1; for (int i = 0; i < len; i++) { c += cmap(s[i]) * m; m *= 64; } return c; }
static bool validStr(const string& s) { if (s.size() > 3) return false; for (char c : s) if (!cmap(c)) return false; return true; }

// ---------------------------------------------------------------- simulator
static const int MAXBUF = 16384;
struct Sim {
    vector<Instr> prog; int nl;
    vector<int> lineCode;                 // -1 for the empty pattern
    vector<int> firstLine, nextLine;      // code -> first line using it, line -> next line with same code
    vector<int> cnt;                      // code -> number of (overlapping) occurrences in the current string
    u64 app[16];
    char buf[MAXBUF]; int len;
    explicit Sim(const vector<Instr>& p) : prog(p) {
        nl = prog.size(); lineCode.assign(nl, -1); firstLine.assign(1 << 18, -1); nextLine.assign(nl, -1); cnt.assign(1 << 18, 0);
        for (int i = nl - 1; i >= 0; i--) { if (prog[i].a.empty()) lineCode[i] = -1; else { int c = codeOf(prog[i].a.data(), prog[i].a.size()); lineCode[i] = c; nextLine[i] = firstLine[c]; firstLine[c] = i; } }
    }
    inline void setBit(int i) { app[i >> 6] |= 1ULL << (i & 63); }
    inline void clrBit(int i) { app[i >> 6] &= ~(1ULL << (i & 63)); }
    inline void bump(int code, int d) {
        int old = cnt[code]; cnt[code] = old + d;
        if (firstLine[code] >= 0) {
            if (old == 0 && d > 0) for (int l = firstLine[code]; l >= 0; l = nextLine[l]) setBit(l);
            else if (old > 0 && old + d == 0) for (int l = firstLine[code]; l >= 0; l = nextLine[l]) clrBit(l);
        }
    }
    // add (d=+1) or remove (d=-1) all windows of length 1..3 of buf[0..n) with start in [lo,hi]
    inline void windows(int n, int s_lo, int s_hi, int d) {
        for (int L = 1; L <= 3; L++) {
            int lo = max(s_lo, 0), hi = min(s_hi, n - L);
            for (int s = lo; s <= hi; s++) {
                int code = 0, m = 1; for (int k = 0; k < L; k++) { code += cmap(buf[s + k]) * m; m *= 64; }
                bump(code, d);
            }
        }
    }
    // result codes: 0 = ok (output in out), 1 = step limit, 2 = length limit, 3 = timeout/abort
    int run(const string& input, ll stepLimit, int lenLimit, string& out, ll& steps, const double deadline) {
        len = input.size(); memcpy(buf, input.data(), len);
        fill(cnt.begin(), cnt.end(), 0); memset(app, 0, sizeof app);
        for (int i = 0; i < nl; i++) if (lineCode[i] < 0) setBit(i);
        windows(len, 0, len, +1);
        steps = 0;
        for (;;) {
            int line = -1;
            for (int w = 0; w < (nl + 63) / 64; w++) if (app[w]) { line = (w << 6) + __builtin_ctzll(app[w]); break; }
            if (line < 0) { out.assign(buf, len); return 0; }
            if (steps >= stepLimit) return 1;
            steps++;
            if ((steps & 0xFFFF) == 0 && (double)clock() / CLOCKS_PER_SEC > deadline) return 3;
            const Instr& in = prog[line];
            if (in.ret) { out = in.b; return 0; }
            int p = 0, l1 = in.a.size(), l2 = in.b.size();
            if (l1 > 0) {
                const void* r = (l1 == 1) ? memchr(buf, in.a[0], len) : memmem(buf, len, in.a.data(), l1);
                if (!r) return 3;   // cannot happen (internal inconsistency)
                p = (const char*)r - buf;
            }
            int nlen = len - l1 + l2;
            if (nlen > lenLimit) return 2;
            windows(len, p - 2, p + l1 - 1, -1);                 // windows overlapping the replaced region (e > p and s < p + l1)
            memmove(buf + p + l2, buf + p + l1, len - p - l1);
            memcpy(buf + p, in.b.data(), l2);
            len = nlen;
            windows(len, p - 2, p + l2 - 1, +1);
        }
    }
};

// ---------------------------------------------------------------- test strings derived from Tid
struct Case { string input; bool ans; };
static vector<Case> makeCases(u64 tid) {
    mt19937_64 rng(tid * 0x9E3779B97F4A7C15ULL + 0x1234567ULL);
    auto rnd = [&](int lo, int hi) { return lo + (int)(rng() % (u64)(hi - lo + 1)); };
    auto rs = [&](int n, int alpha) { string s; for (int i = 0; i < n; i++) s.push_back('a' + rnd(0, alpha - 1)); return s; };
    vector<Case> cs;
    auto add = [&](const string& s, const string& t) { Case c; c.input = s + "S" + t; c.ans = s.find(t) != string::npos; cs.push_back(c); };
    // all strings with |s| = |t| = 1
    for (char x : {'a', 'b', 'c'}) for (char y : {'a', 'b', 'c'}) add(string(1, x), string(1, y));
    const int lens[] = {4, 5, 6, 7, 9, 12, 16, 24, 40, 70, 120, 200, 350, 550, 800, 1000};
    int idx = 0;
    for (int L : lens) {
        for (int rep = 0; rep < (L >= 1000 ? 2 : 1); rep++, idx++) {
            int kind = (idx + rnd(0, 1000)) % 8;   // varied kinds
            int tl = (rnd(0, 3) == 0) ? rnd(1, L - 2) : rnd(1, max(1, min(L - 2, 1 + (int)(rng() % 12))));
            if (kind == 1 || kind == 2 || kind == 3 || kind == 7) tl = min(tl, (L - 1) / 2);   // t must fit inside s
            if (kind == 7) tl = (L - 1) / 2;
            int sl = L - 1 - tl;
            string s, t;
            switch (kind) {
            case 0: s = rs(sl, 3); t = rs(tl, 3); break;                                     // random
            case 1: { s = rs(sl, 3); int p = rnd(0, sl - tl); t = s.substr(p, tl); break; }   // present somewhere
            case 2: { s = rs(sl, 3); t = s.substr(sl - tl, tl); break; }                      // present as a suffix
            case 3: { s = rs(sl, 3); int p = rnd(0, sl - tl); t = s.substr(p, tl); int q = rnd(0, tl - 1); t[q] = 'a' + (t[q] - 'a' + rnd(1, 2)) % 3; break; }   // near miss
            case 4: { for (int i = 0; i < sl; i++) s.push_back("ab"[i % 2]); for (int i = 0; i < tl; i++) t.push_back("ab"[i % 2]); if (rnd(0, 1)) t.back() = 'c'; break; }  // periodic
            case 5: { s = string(sl, 'a'); t = string(tl, 'a'); if (rnd(0, 1)) t.back() = 'b'; break; }   // unary
            case 6: { s = rs(sl, 2); t = rs(tl, 2); break; }                                  // binary random
            default: { s = rs(sl, 3); t = s.substr(0, tl); if (rnd(0, 2) == 0) t.back() = 'a' + (t.back() - 'a' + 1) % 3; break; }   // t is a prefix of s (maybe altered)
            }
            if (t.empty()) t = "a";
            if ((int)s.size() + (int)t.size() + 1 < 3) continue;
            add(s, t);
        }
    }
    return cs;
}

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "usage");
    FILE* fi = fopen(argv[1], "r"); if (!fi) finish(0, "cannot open input");
    long long tid; if (fscanf(fi, "%lld", &tid) != 1) tid = 0;
    // ---- read the program
    FILE* fo = fopen(argv[2], "rb"); if (!fo) finish(0, "cannot open output");
    string all; { char tmp[4096]; size_t r; while ((r = fread(tmp, 1, sizeof tmp, fo)) > 0) { all.append(tmp, r); if (all.size() > (1u << 20)) finish(0, "program too large"); } }
    vector<Instr> prog; string cur;
    auto isws = [](char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; };
    for (size_t i = 0; i <= all.size(); i++) {
        if (i == all.size() || all[i] == '\n') {
            size_t a = 0, b = cur.size(); while (a < b && isws(cur[a])) a++; while (b > a && isws(cur[b - 1])) b--;
            string line = cur.substr(a, b - a); cur.clear();
            if (line.empty()) continue;
            size_t eq = line.find('='); if (eq == string::npos || line.find('=', eq + 1) != string::npos) finish(0, "line without exactly one '=': " + line.substr(0, 40));
            Instr in; in.a = line.substr(0, eq); string rhs = line.substr(eq + 1); in.ret = false;
            if (rhs.compare(0, 8, "(return)") == 0) { in.ret = true; rhs = rhs.substr(8); }
            in.b = rhs;
            if (!validStr(in.a) || !validStr(in.b)) finish(0, "invalid instruction (illegal character or string longer than 3): " + line.substr(0, 40));
            prog.push_back(in);
            if (prog.size() > 1000) finish(0, "more than 1000 instructions");
        } else cur.push_back(all[i]);
    }
    vector<Case> cases = makeCases((u64)tid);
    // process small inputs first so that a (very unlikely) time-out only affects the largest ones
    vector<int> order(cases.size()); iota(order.begin(), order.end(), 0);
    stable_sort(order.begin(), order.end(), [&](int x, int y) { return cases[x].input.size() < cases[y].input.size(); });
    Sim* sim = new Sim(prog);
    double total = 0; int okc = 0, bad = 0, lim = 0, aborted = 0; string note;
    const double deadline = 8.0;   // CPU seconds
    for (int id : order) {
        const Case& c = cases[id]; ll L = c.input.size();
        ll C = max(2 * L * L, 50LL), stepLimit = 2 * C; int lenLimit = (int)(2 * (2 * L + 10));
        string out; ll steps = 0;
        int rc = sim->run(c.input, stepLimit, lenLimit, out, steps, deadline);
        if (rc == 3) { aborted++; continue; }
        if (rc == 1 || rc == 2) { lim++; if (note.size() < 300) note += "[limit exceeded L=" + to_string(L) + (rc == 1 ? " steps" : " length") + "] "; continue; }
        if (out != (c.ans ? "1" : "0")) { bad++; if (note.size() < 300) note += "[wrong answer L=" + to_string(L) + "] "; continue; }
        double x = (double)steps, cc = (double)C, P;
        if (steps == 0) P = 100;
        else { double Lx = 60.0 * max(0.0, (2 * cc - x) / cc); P = (Lx <= 60.0) ? Lx : min(100.0, 60.0 + log(cc / x)); }
        total += P; okc++;
        if (L >= 500 && note.size() < 300) note += "[L=" + to_string(L) + " steps/C=" + to_string(x / cc).substr(0, 5) + "] ";
    }
    char buf[400]; snprintf(buf, sizeof buf, "cases=%zu ok=%d wrong=%d limit=%d aborted=%d ", cases.size(), okc, bad, lim, aborted);
    finish(total / cases.size(), string(buf) + note);
}
