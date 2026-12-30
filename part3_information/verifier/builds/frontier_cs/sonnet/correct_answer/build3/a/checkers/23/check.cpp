// Checker for 23 "A=B": the contestant prints an A=B program that decides whether t is a substring of s for inputs "sSt".
// The checker generates test strings from Tid (the single integer of the input file), runs the program with an indexed
// interpreter, and scores every string separately (execution count relative to C=max(2*L*L,50)); the file score is the mean.
#include "ck.h"

// ---------------------------------------------------------------- program
struct Line { string s1, s2; bool ret = false; };
static int symIdx(unsigned char c) {
    if (c >= 'a' && c <= 'z') return c - 'a';
    if (c >= 'A' && c <= 'Z') return 26 + (c - 'A');
    if (c >= '0' && c <= '9') return 52 + (c - '0');
    return -1;
}
static const int NS = 62;
static bool okChars(const string& s) { for (unsigned char c : s) if (symIdx(c) < 0) return false; return true; }

// parse; returns false if the program is invalid
static bool parseProgram(const string& txt, vector<Line>& prog, string& err) {
    size_t pos = 0;
    while (pos <= txt.size()) {
        size_t e = txt.find('\n', pos);
        if (e == string::npos) e = txt.size();
        string ln = txt.substr(pos, e - pos);
        pos = e + 1;
        while (!ln.empty() && ((unsigned char)ln.back() <= ' ')) ln.pop_back();
        size_t st = 0; while (st < ln.size() && (unsigned char)ln[st] <= ' ' && ln[st] != '\t') st++;   // leading blanks are not allowed, handled below
        if (ln.empty()) { if (e >= txt.size()) break; continue; }
        if (count(ln.begin(), ln.end(), '=') != 1) { err = "line without exactly one '='"; return false; }
        size_t eq = ln.find('=');
        Line L; L.s1 = ln.substr(0, eq);
        string rhs = ln.substr(eq + 1);
        const string RET = "(return)";
        if (rhs.compare(0, RET.size(), RET) == 0) { L.ret = true; rhs = rhs.substr(RET.size()); }
        L.s2 = rhs;
        if (!okChars(L.s1) || !okChars(L.s2)) { err = "illegal character"; return false; }
        if (L.s1.size() > 3 || L.s2.size() > 3) { err = "string longer than 3"; return false; }
        prog.push_back(L);
        if (prog.size() > 1000) { err = "more than 1000 instructions"; return false; }
        if (e >= txt.size()) break;
    }
    return true;
}

// ---------------------------------------------------------------- interpreter
struct Interp {
    const vector<Line>& prog;
    int nl;
    vector<int> gramOf;                 // per line: gram code, -1 for the empty string
    vector<vector<int>> linesOfGram;    // gram code -> lines
    vector<int> cnt;                    // gram occurrence counts
    vector<uint64_t> active;            // bitset over lines
    string cur;
    int nwords;
    static int code(const char* p, int len) {
        int c = 0; for (int i = 0; i < len; i++) c = c * NS + symIdx((unsigned char)p[i]);
        return len == 1 ? c : len == 2 ? NS + c : NS + NS * NS + c;
    }
    Interp(const vector<Line>& p) : prog(p) {
        nl = (int)p.size(); nwords = (nl + 63) / 64;
        int tot = NS + NS * NS + NS * NS * NS;
        cnt.assign(tot, 0); linesOfGram.assign(tot, {});
        gramOf.assign(nl, -1);
        for (int i = 0; i < nl; i++) if (!p[i].s1.empty()) { gramOf[i] = code(p[i].s1.data(), (int)p[i].s1.size()); linesOfGram[gramOf[i]].push_back(i); }
    }
    // input chars outside the symbol set (cannot happen: a,b,c,S) are not indexed
    inline void incr(int c) { if (cnt[c]++ == 0) for (int i : linesOfGram[c]) active[i >> 6] |= 1ULL << (i & 63); }
    inline void decr(int c) { if (--cnt[c] == 0) for (int i : linesOfGram[c]) active[i >> 6] &= ~(1ULL << (i & 63)); }
    void gramsFrom(int lo, int hi, bool add) {   // grams whose start is in [lo,hi) within the current string
        int n = (int)cur.size();
        lo = max(lo, 0); hi = min(hi, n);
        for (int st = lo; st < hi; st++)
            for (int len = 1; len <= 3 && st + len <= n; len++) { int c = code(cur.data() + st, len); if (add) incr(c); else decr(c); }
    }
    // returns: 1 = produced output (in outStr), 0 = limit exceeded
    int run(const string& input, long long execLimit, long long lenLimit, string& outStr, long long& execs) {
        active.assign(nwords, 0);
        fill(cnt.begin(), cnt.end(), 0);
        cur = input; execs = 0;
        gramsFrom(0, (int)cur.size(), true);
        for (int i = 0; i < nl; i++) if (gramOf[i] < 0) active[i >> 6] |= 1ULL << (i & 63);   // empty string1 always applicable
        while (true) {
            int li = -1;
            for (int w = 0; w < nwords; w++) if (active[w]) { li = (w << 6) + __builtin_ctzll(active[w]); break; }
            if (li < 0) { outStr = cur; return 1; }
            if (execs >= execLimit) return 0;
            execs++;
            const Line& L = prog[li];
            if (L.ret) { outStr = L.s2; return 1; }
            size_t p = L.s1.empty() ? 0 : cur.find(L.s1);
            int l1 = (int)L.s1.size(), l2 = (int)L.s2.size();
            gramsFrom((int)p - 2, (int)p + l1, false);
            cur.replace(p, l1, L.s2);
            if ((long long)cur.size() > lenLimit) return 0;
            gramsFrom((int)p - 2, (int)p + l2, true);
        }
    }
};

// ---------------------------------------------------------------- test generation
static uint64_t sm(uint64_t& s) {
    uint64_t z = (s += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL; z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL; return z ^ (z >> 31);
}
struct Case { string in; int ans; };
static vector<Case> genCases(uint64_t tid) {
    uint64_t seed = tid * 0x2545F4914F6CDD1DULL + 12345;
    auto rnd = [&](uint64_t n) { return sm(seed) % n; };
    auto rstr = [&](int len, int alpha) { string s; for (int i = 0; i < len; i++) s.push_back('a' + (char)rnd(alpha)); return s; };
    vector<Case> cs;
    auto add = [&](const string& s, const string& t) {
        if (s.empty() || t.empty()) return;
        if (s.size() + t.size() + 1 > 1000) return;
        Case c; c.in = s + "S" + t; c.ans = s.find(t) != string::npos; cs.push_back(c);
    };
    // fixed small shapes
    add("a", "a"); add("a", "b"); add("ab", "b"); add("ab", "abc");
    // L targets, each used for several flavours
    int Ls[] = {6, 9, 14, 22, 36, 60, 100, 160, 260, 400, 600, 1000};
    int flav = 0;
    for (int L : Ls) {
        int body = L - 1;                       // |s| + |t|
        int reps = L <= 60 ? 4 : 2;
        for (int rep = 0; rep < reps; rep++, flav++) {
            int alpha = (rnd(3) < 2) ? 3 : 1 + (int)rnd(2);
            int kind = (int)((flav + tid) % 6);
            int tl, sl;
            if (kind == 0) { // positive, random t inside random s
                tl = 1 + (int)rnd(max(1, body / 3)); sl = body - tl; if (sl < tl) { sl = tl; }
                string s = rstr(sl, alpha); int st = (int)rnd(sl - tl + 1); add(s, s.substr(st, tl));
            } else if (kind == 1) { // negative random
                tl = 1 + (int)rnd(max(1, min(body / 2, 12))); sl = body - tl;
                string s = rstr(sl, alpha), t = rstr(tl, alpha); add(s, t);
            } else if (kind == 2) { // near miss: substring with one character changed
                tl = 2 + (int)rnd(max(1, body / 3)); sl = body - tl; if (sl < tl) sl = tl;
                string s = rstr(sl, alpha); int st = (int)rnd(sl - tl + 1); string t = s.substr(st, tl); int k = (int)rnd(tl); t[k] = 'a' + (char)((t[k] - 'a' + 1 + rnd(2)) % 3); add(s, t);
            } else if (kind == 3) { // unary / periodic adversarial
                tl = max(1, body / 2 - (int)rnd(3)); sl = body - tl;
                string s(sl, 'a'); string t(tl, 'a'); if (rnd(2)) t.back() = 'b'; add(s, t);
            } else if (kind == 4) { // t is a suffix / prefix / the whole s
                sl = max(1, body / 2); tl = body - sl; string s = rstr(sl, alpha);
                int m = (int)rnd(3); string t = m == 0 ? s.substr(sl - min(tl, sl)) : m == 1 ? s.substr(0, min(tl, sl)) : s; add(s, t);
            } else { // periodic strings
                int per = 1 + (int)rnd(3); string u = rstr(per, 3); string s, t; sl = body * 2 / 3; tl = body - sl;
                while ((int)s.size() < sl) s += u;
                s.resize(sl);
                while ((int)t.size() < tl) t += u;
                t.resize(tl);
                if (rnd(2)) t[rnd(tl)] = 'a' + (char)rnd(3);
                add(s, t);
            }
        }
    }
    return cs;
}

int main(int argc, char** argv) {
    if (argc < 3) fail("usage");
    long long tid = 0;
    {
        string in;
        if (!readFile(argv[1], in, 1 << 16)) fail("cannot read input");
        Tok t(in);
        if (!t.nextInt(tid)) fail("bad input");
    }
    string out;
    if (!readFile(argv[2], out, 1 << 20)) fail("output unreadable or too large");
    vector<Line> prog; string err;
    if (!parseProgram(out, prog, err)) fail(("invalid program: " + err).c_str());
    vector<Case> cases = genCases((uint64_t)tid);
    Interp it(prog);
    double total = 0; int ok = 0, bad = 0, skipped = 0;
    for (size_t ci = 0; ci < cases.size(); ci++) {
        if ((double)clock() / CLOCKS_PER_SEC > 7.0) { skipped++; continue; }   // CPU guard: unprocessed cases score 0
        const Case& c = cases[ci];
        long long Lg = (long long)c.in.size();
        long long C = max(2 * Lg * Lg, 50LL);
        string res; long long ex = 0;
        int st = it.run(c.in, 2 * C, 2 * (2 * Lg + 10), res, ex);
        if (!st || res != (c.ans ? "1" : "0")) { bad++; continue; }
        double x = (double)ex, P;
        double Lx = 60.0 * max(0.0, (2.0 * C - x) / C);
        if (ex == 0) P = 100;
        else if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(C / x));
        total += P; ok++;
    }
    char msg[160]; snprintf(msg, sizeof msg, "cases=%zu ok=%d bad=%d skipped=%d", cases.size(), ok, bad, skipped);
    emit(total / max<size_t>(1, cases.size()), msg);
}
