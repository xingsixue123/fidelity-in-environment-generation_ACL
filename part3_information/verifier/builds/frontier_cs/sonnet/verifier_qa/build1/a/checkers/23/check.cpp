// Problem 23 (A=B): the contestant prints an A=B program deciding "is t a substring of s" for input  s S t.
// usage: check <input (Tid)> <contestant output (program)> <reference (unused)>
// The checker regenerates the test strings from Tid (family = Tid%100, seed = Tid/100), runs the program on each one and
// averages the per-string scores; any failing string makes the whole file 0.
#include "tok.h"

// ------------------------------------------------------------------ program parsing
struct Instr { string s1, s2; bool ret = false; };

static int cmap[256];
static void init_cmap() {
    memset(cmap, 0, sizeof cmap);
    int v = 1;
    for (char c = '0'; c <= '9'; c++) cmap[(unsigned char)c] = v++;
    for (char c = 'A'; c <= 'Z'; c++) cmap[(unsigned char)c] = v++;
    for (char c = 'a'; c <= 'z'; c++) cmap[(unsigned char)c] = v++;
}
static bool okStr(const string& s) {
    if (s.size() > 3) return false;
    for (unsigned char c : s) if (!cmap[c]) return false;
    return true;
}

static vector<Instr> parseProgram(const char* path) {
    FILE* f = fopen(path, "rb");
    if (!f) fail("cannot open output");
    string data;
    char buf[1 << 14];
    size_t r;
    while ((r = fread(buf, 1, sizeof buf, f)) > 0) {
        data.append(buf, r);
        if (data.size() > (1 << 20)) fail("output too large for an A=B program");
    }
    fclose(f);
    if (data.empty()) fail("empty program");
    // a single terminating newline after the last instruction is tolerated; everything else must be instructions
    if (data.back() == '\n') data.pop_back();
    vector<string> lines;
    {
        size_t st = 0;
        for (size_t i = 0; i <= data.size(); i++)
            if (i == data.size() || data[i] == '\n') { lines.push_back(data.substr(st, i - st)); st = i + 1; }
    }
    if (lines.size() > 1000) fail("more than 1000 instructions");
    vector<Instr> prog;
    for (size_t li = 0; li < lines.size(); li++) {
        string ln = lines[li];
        if (!ln.empty() && ln.back() == '\r') ln.pop_back();   // CRLF
        size_t eq = ln.find('=');
        if (eq == string::npos || ln.find('=', eq + 1) != string::npos)
            fail("line " + to_string(li + 1) + ": must contain exactly one '='");
        Instr in;
        in.s1 = ln.substr(0, eq);
        string rest = ln.substr(eq + 1);
        const string RET = "(return)";
        if (rest.compare(0, RET.size(), RET) == 0) { in.ret = true; rest = rest.substr(RET.size()); }
        in.s2 = rest;
        if (!okStr(in.s1) || !okStr(in.s2)) fail("line " + to_string(li + 1) + ": strings must be <=3 chars of [A-Za-z0-9] (no spaces, no reserved chars)");
        prog.push_back(in);
    }
    return prog;
}

// ------------------------------------------------------------------ machine
struct Machine {
    vector<Instr> ins;
    vector<int> pidOfCode;           // code -> pattern id
    vector<int> patInstr;            // pid -> first instruction index with that string1
    vector<int> patLen;
    vector<array<char, 4>> patStr;
    int NP = 0, emptyPid = -1;
    vector<int> cnt;
    uint64_t bits[16];
    uint32_t summary = 0;

    static inline int code1(int a) { return a; }
    void init(const vector<Instr>& prog) {
        ins = prog;
        pidOfCode.assign(64 * 64 * 64, -1);
        for (size_t i = 0; i < ins.size(); i++) {
            const string& s = ins[i].s1;
            if (s.empty()) {
                if (emptyPid < 0) { emptyPid = NP++; patInstr.push_back((int)i); patLen.push_back(0); patStr.push_back({0, 0, 0, 0}); }
                continue;
            }
            int c = 0;
            for (unsigned char ch : s) c = c * 64 + cmap[ch];
            if (pidOfCode[c] < 0) {
                pidOfCode[c] = NP++;
                patInstr.push_back((int)i);
                patLen.push_back((int)s.size());
                array<char, 4> a = {0, 0, 0, 0};
                for (size_t z = 0; z < s.size(); z++) a[z] = s[z];
                patStr.push_back(a);
            }
        }
        cnt.assign(NP + 1, 0);
        memset(bits, 0, sizeof bits);
        summary = 0;
        if (emptyPid >= 0) setActive(emptyPid, true);
    }
    inline void setActive(int pid, bool on) {
        if (on) { bits[pid >> 6] |= 1ULL << (pid & 63); summary |= 1u << (pid >> 6); }
        else { bits[pid >> 6] &= ~(1ULL << (pid & 63)); if (!bits[pid >> 6]) summary &= ~(1u << (pid >> 6)); }
    }
    inline void inc(int pid) { if (cnt[pid]++ == 0) setActive(pid, true); }
    inline void dec(int pid) { if (--cnt[pid] == 0) setActive(pid, false); }
    inline int winCode(const char* b, int i, int k) const {
        int c = 0;
        for (int z = 0; z < k; z++) c = c * 64 + cmap[(unsigned char)b[i + z]];
        return c;
    }
    // returns steps (>=0) on success, -1 wrong output, -2 too many steps, -3 string too long
    long long run(const string& input, const string& expected, long long maxExec, int maxLen) {
        static char buf[8192];
        int len = input.size();
        memcpy(buf, input.data(), len);
        for (int k = 1; k <= 3; k++)
            for (int i = 0; i + k <= len; i++) { int p = pidOfCode[winCode(buf, i, k)]; if (p >= 0) inc(p); }
        long long steps = 0;
        string out;
        while (true) {
            if (summary == 0) { out.assign(buf, len); break; }
            int w = __builtin_ctz(summary);
            int b = __builtin_ctzll(bits[w]);
            int pid = w * 64 + b;
            const Instr& in = ins[patInstr[pid]];
            steps++;
            if (steps > maxExec) { cleanup(buf, len); return -2; }
            int l1 = patLen[pid];
            int pos = 0;
            if (l1 > 0) {
                const char* s1 = in.s1.data();
                if (l1 == 1) {
                    pos = (int)((const char*)memchr(buf, s1[0], len) - buf);
                } else {
                    const char c0 = s1[0], c1 = s1[1], c2 = l1 == 3 ? s1[2] : 0;
                    int i = 0, lim = len - l1;
                    for (; i <= lim; i++)
                        if (buf[i] == c0 && buf[i + 1] == c1 && (l1 == 2 || buf[i + 2] == c2)) break;
                    pos = i;
                }
            }
            if (in.ret) { out = in.s2; break; }
            int l2 = in.s2.size();
            int newLen = len - l1 + l2;
            if (newLen > maxLen) { cleanup(buf, len); return -3; }
            for (int k = 1; k <= 3; k++) {
                int lo = max(0, pos - k + 1), hi = min(pos + l1 - 1, len - k);
                for (int i = lo; i <= hi; i++) { int p = pidOfCode[winCode(buf, i, k)]; if (p >= 0) dec(p); }
            }
            memmove(buf + pos + l2, buf + pos + l1, len - pos - l1);
            memcpy(buf + pos, in.s2.data(), l2);
            len = newLen;
            for (int k = 1; k <= 3; k++) {
                int lo = max(0, pos - k + 1), hi = min(pos + l2 - 1, len - k);
                for (int i = lo; i <= hi; i++) { int p = pidOfCode[winCode(buf, i, k)]; if (p >= 0) inc(p); }
            }
        }
        cleanup(buf, len);
        if (out != expected) return -1;
        return steps;
    }
    void cleanup(const char* buf, int len) {
        for (int k = 1; k <= 3; k++)
            for (int i = 0; i + k <= len; i++) { int p = pidOfCode[winCode(buf, i, k)]; if (p >= 0) cnt[p] = 0; }
        memset(bits, 0, sizeof bits);
        summary = 0;
        if (emptyPid >= 0) setActive(emptyPid, true);
    }
};

// ------------------------------------------------------------------ test string generation
struct Rng {
    uint64_t s;
    explicit Rng(uint64_t seed) : s(seed * 0x9e3779b97f4a7c15ULL + 0x1234567ULL) {}
    uint64_t next() {
        uint64_t z = (s += 0x9e3779b97f4a7c15ULL);
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }
    int below(int n) { return (int)(next() % (uint64_t)n); }
    char letter() { return "abc"[below(3)]; }
    string str(int n) { string r; for (int i = 0; i < n; i++) r.push_back(letter()); return r; }
};

struct Case { string s, t; };

static vector<Case> generate(long long Tid) {
    int fam = (int)(Tid % 100);
    uint64_t seed = (uint64_t)(Tid / 100);
    Rng rng(seed * 131 + fam);
    vector<Case> v;
    auto rep = [](char c, int n) { return string(n, c); };
    if (fam == 1) {
        v = {{"abcabc", "cab"}, {"ab", "ba"}, {"c", "c"}, {"aaa", "aaaa"}};
    } else if (fam == 2) {
        for (int i = 0; i < 100; i++) {
            string s = rng.str(10);
            int a = rng.below(10), b = rng.below(10);
            if (a > b) swap(a, b);
            string t = s.substr(a, b - a + 1);
            if (rng.below(100) < 60) {
                int p = rng.below(t.size());
                char old = t[p];
                do t[p] = rng.letter(); while (t[p] == old);
            }
            v.push_back({s, t});
        }
    } else if (fam == 3) {
        string r = rng.str(10);
        for (int i = 0; i < 100; i++) { int a = rng.below(10), b = rng.below(10); v.push_back({r.substr(a), r.substr(b)}); }
    } else if (fam == 4) {
        string r = rng.str(10);
        for (int i = 0; i < 100; i++) { int a = 1 + rng.below(10), b = 1 + rng.below(10); v.push_back({r.substr(0, a), r.substr(0, b)}); }
    } else if (fam == 5) {
        v = {{rep('c', 99) + "a", rep('c', 9) + "b"}, {rep('c', 99) + "a", rep('c', 9) + "a"},
             {rep('c', 89) + "a", rep('c', 9) + "b"}, {rep('c', 89) + "a", rep('c', 9) + "a"}};
    } else if (fam == 6) {
        string s = rng.str(500);
        v = {{rep('c', 599) + "a", rep('c', 99) + "b"}, {s, s.substr(125, 250)}};
    } else if (fam >= 7 && fam <= 16) {
        vector<string> all;
        vector<string> cur = {""};
        for (int len = 1; len <= 6; len++) {
            vector<string> nxt;
            for (auto& p : cur) for (char c : string("abc")) nxt.push_back(p + c);
            for (auto& x : nxt) all.push_back(x);
            cur = nxt;
        }
        long long N = (long long)all.size() * all.size();
        int blk = fam - 7;
        long long lo = N * blk / 10, hi = N * (blk + 1) / 10;
        for (long long p = lo; p < hi; p++) v.push_back({all[p / all.size()], all[p % all.size()]});
    } else {
        // not used by the official tests: a generic mixture
        for (int i = 0; i < 100; i++) {
            int ls = 1 + rng.below(40), lt = 1 + rng.below(15);
            string s = rng.str(ls), t;
            if (rng.below(2) && lt <= ls) { int a = rng.below(ls - lt + 1); t = s.substr(a, lt); if (rng.below(3) == 0) t[rng.below(lt)] = rng.letter(); }
            else t = rng.str(lt);
            v.push_back({s, t});
        }
    }
    return v;
}

int main(int argc, char** argv) {
    install_guard(9.0);
    if (argc < 3) grader_failure("usage");
    init_cmap();
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_failure("cannot open input");
    long long Tid;
    if (fscanf(fin, "%lld", &Tid) != 1) grader_failure("bad input");
    fclose(fin);

    vector<Instr> prog = parseProgram(argv[2]);
    Machine M;
    M.init(prog);
    vector<Case> cases = generate(Tid);
    double sum = 0;
    long long totalSteps = 0, maxSteps = 0;
    for (size_t ci = 0; ci < cases.size(); ci++) {
        const Case& c = cases[ci];
        string input = c.s + "S" + c.t;
        long long L = input.size();
        long long C = max(2 * L * L, 50LL);
        long long maxExec = 2 * C;
        int maxLen = (int)(2 * (2 * L + 10));
        string expected = (c.s.find(c.t) != string::npos) ? "1" : "0";
        string shown = input.size() > 40 ? input.substr(0, 40) + "..." : input;
        long long st = M.run(input, expected, maxExec, maxLen);
        if (st == -1) fail("wrong output on string #" + to_string(ci + 1) + " '" + shown + "' (expected " + expected + ")");
        if (st == -2) fail("too many executed instructions on string #" + to_string(ci + 1) + " '" + shown + "'");
        if (st == -3) fail("string grew beyond 2*(2L+10) on string #" + to_string(ci + 1) + " '" + shown + "'");
        double x = (double)st, P;
        if (st == 0) P = 100;
        else {
            double Lx = 60.0 * max(0.0, (2.0 * C - x) / C);
            if (Lx <= 60.0) P = Lx;
            else P = min(100.0, 60.0 + log((double)C / x));
        }
        sum += P;
        totalSteps += st;
        maxSteps = max(maxSteps, st);
    }
    char out[300];
    snprintf(out, sizeof out, "ok: Tid=%lld family=%d strings=%zu mean_steps=%.1f max_steps=%lld instrs=%zu", Tid, (int)(Tid % 100), cases.size(),
             (double)totalSteps / cases.size(), maxSteps, prog.size());
    finish(sum / cases.size(), out);
}
