// Checker for problem 23 (A=B: write an A=B program deciding "is t a substring of s" for input "sSt").
// usage: check <input (contains Tid)> <contestant output (the A=B program)> <reference (unused)>
//   debug: check --run <program file> <input string>   -> prints result and executed-instruction count
#include <bits/stdc++.h>
using namespace std;
// ---------- streaming token reader (whitespace separated, bounded) ----------
struct Reader {
    FILE* f;
    unsigned char buf[1 << 16];
    size_t pos = 0, len = 0;
    unsigned long long total = 0;
    bool over = false;  // exceeded byte cap
    unsigned long long cap = 400ull << 20;  // max bytes consumed
    explicit Reader(FILE* ff) : f(ff) {}
    int get() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (len == 0) return -1;
            total += len;
            if (total > cap) { over = true; len = 0; return -1; }
        }
        return buf[pos++];
    }
    int peek() {
        int c = get();
        if (c >= 0) --pos;
        return c;
    }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; }
    // reads next token (<= maxlen chars). returns false at EOF / too long / over
    bool token(string& t, size_t maxlen = 64) {
        t.clear();
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        if (c < 0) return false;
        while (c >= 0 && !isws(c)) {
            if (t.size() >= maxlen) return false;
            t.push_back((char)c);
            c = get();
        }
        return true;
    }
    bool integer(long long& v) {
        string t;
        if (!token(t, 24)) return false;
        size_t i = 0;
        bool neg = false;
        if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
        if (i >= t.size() || t.size() - i > 18) return false;
        long long r = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            r = r * 10 + (t[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    // true iff only whitespace remains (and the cap was not hit)
    bool cleanEnd() {
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        return c < 0 && !over;
    }
};

static void finish(double pts, const char* why) {
    if (why && *why) printf("%s\n", why);
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}
static void gradererr(const char* msg) {
    fprintf(stderr, "GRADER ERROR: %s\n", msg);
    printf("GRADER ERROR: %s\n", msg);
    exit(3);
}



// ------------------------------------------------------------------ A=B interpreter
static int charCode(unsigned char c) {
    if (c >= '0' && c <= '9') return 1 + (c - '0');
    if (c >= 'A' && c <= 'Z') return 11 + (c - 'A');
    if (c >= 'a' && c <= 'z') return 37 + (c - 'a');
    return 0;
}
static bool isAlnum(unsigned char c) { return charCode(c) != 0; }

struct Instr { string pat, rep; bool ret; };

struct Program {
    vector<Instr> lines;
    // distinct patterns (first line wins), numbered in line order
    vector<int> pidOfCode;           // 64^3 entries
    vector<array<uint8_t, 3>> pat;   // codes
    vector<int> patLen;
    vector<vector<uint8_t>> rep;     // codes
    vector<char> isRet;
    int npid = 0;
    int emptyPid = -1;

    void build() {
        pidOfCode.assign(1 << 18, -1);
        for (auto& ins : lines) {
            int k = (int)ins.pat.size();
            int code = 0;
            array<uint8_t, 3> a{0, 0, 0};
            for (int i = 0; i < k; i++) { a[i] = (uint8_t)charCode(ins.pat[i]); }
            code = (a[0] << 12) | (a[1] << 6) | a[2];
            if (k == 0) {
                if (emptyPid >= 0) continue;
                emptyPid = npid;
            } else {
                if (pidOfCode[code] >= 0) continue;  // an earlier line with the same pattern always wins
                pidOfCode[code] = npid;
            }
            pat.push_back(a);
            patLen.push_back(k);
            vector<uint8_t> r;
            for (char c : ins.rep) r.push_back((uint8_t)charCode(c));
            rep.push_back(r);
            isRet.push_back(ins.ret);
            npid++;
        }
    }
};

enum Status { OK = 0, TOO_MANY_EXEC = 1, TOO_LONG = 2, BAD_CHAR = 3, TIME_BUDGET = 4 };

struct Runner {
    const Program& P;
    vector<uint8_t> buf;
    vector<int> cnt;
    vector<uint64_t> bits;
    int n = 0;
    Runner(const Program& p) : P(p), cnt(max(1, p.npid), 0), bits((max(1, p.npid) + 63) / 64, 0) {}
    inline void setbit(int p) { bits[p >> 6] |= 1ULL << (p & 63); }
    inline void clrbit(int p) { bits[p >> 6] &= ~(1ULL << (p & 63)); }
    inline void inc(int code) {
        int p = P.pidOfCode[code];
        if (p >= 0 && cnt[p]++ == 0) setbit(p);
    }
    inline void dec(int code) {
        int p = P.pidOfCode[code];
        if (p >= 0 && --cnt[p] == 0) clrbit(p);
    }
    void addRange(int lo, int hi) {
        for (int s = lo; s < hi; s++) {
            int c1 = buf[s] << 12;
            inc(c1);
            if (s + 1 < hi) { int c2 = c1 | (buf[s + 1] << 6); inc(c2); if (s + 2 < hi) inc(c2 | buf[s + 2]); }
        }
    }
    void removeRange(int lo, int hi) {
        for (int s = lo; s < hi; s++) {
            int c1 = buf[s] << 12;
            dec(c1);
            if (s + 1 < hi) { int c2 = c1 | (buf[s + 1] << 6); dec(c2); if (s + 2 < hi) dec(c2 | buf[s + 2]); }
        }
    }
    // runs the program on the given string; execs = number of executed instructions
    Status run(const string& input, long long execLimit, int lenLimit, string& result, long long& execs) {
        n = (int)input.size();
        buf.assign(lenLimit + 16, 0);
        for (int i = 0; i < n; i++) {
            int c = charCode((unsigned char)input[i]);
            if (!c) return BAD_CHAR;
            buf[i] = (uint8_t)c;
        }
        fill(cnt.begin(), cnt.end(), 0);
        fill(bits.begin(), bits.end(), 0ULL);
        if (P.emptyPid >= 0) setbit(P.emptyPid);
        addRange(0, n);
        execs = 0;
        while (true) {
            int pid = -1;
            for (size_t w = 0; w < bits.size(); w++)
                if (bits[w]) { pid = (int)(w * 64 + __builtin_ctzll(bits[w])); break; }
            if (pid < 0) break;
            if (++execs > execLimit) return TOO_MANY_EXEC;
            if ((execs & 16383) == 0 && (double)clock() / CLOCKS_PER_SEC > 9.0) return TIME_BUDGET;
            int k = P.patLen[pid];
            int pos = 0;
            if (k > 0) {
                // leftmost occurrence (glibc memmem is fast for short needles)
                const uint8_t* q = (const uint8_t*)memmem(buf.data(), n, P.pat[pid].data(), k);
                if (!q) { fprintf(stderr, "GRADER ERROR: index/scan disagreement\n"); printf("GRADER ERROR: index/scan disagreement\n"); exit(3); }
                pos = (int)(q - buf.data());
            }
            const vector<uint8_t>& r = P.rep[pid];
            int m = (int)r.size();
            if (P.isRet[pid]) {
                result.clear();
                for (uint8_t c : r) {
                    // map back to chars
                    char ch;
                    if (c <= 10) ch = '0' + (c - 1); else if (c <= 36) ch = 'A' + (c - 11); else ch = 'a' + (c - 37);
                    result.push_back(ch);
                }
                return OK;
            }
            int newn = n - k + m;
            if (newn > lenLimit) return TOO_LONG;
            int lo = max(0, pos - 2), hi = min(n, pos + k + 2);
            removeRange(lo, hi);
            memmove(buf.data() + pos + m, buf.data() + pos + k, n - pos - k);
            for (int i = 0; i < m; i++) buf[pos + i] = r[i];
            n = newn;
            addRange(lo, hi + (m - k));
        }
        result.clear();
        for (int i = 0; i < n; i++) {
            uint8_t c = buf[i];
            char ch;
            if (c <= 10) ch = '0' + (c - 1); else if (c <= 36) ch = 'A' + (c - 11); else ch = 'a' + (c - 37);
            result.push_back(ch);
        }
        return OK;
    }
};

// parse the program text; returns an error message or "" on success
static string parseProgram(const string& text, Program& prog) {
    vector<string> lines;
    size_t i = 0;
    while (true) {
        size_t j = text.find('\n', i);
        if (j == string::npos) { lines.push_back(text.substr(i)); break; }
        lines.push_back(text.substr(i, j - i));
        i = j + 1;
    }
    // the piece after the last '\n' is empty when the file ends with a newline: that is the single tolerated terminator
    if (!lines.empty() && lines.back().empty()) lines.pop_back();
    if (lines.size() > 1000) return "more than 1000 instructions";
    for (size_t li = 0; li < lines.size(); li++) {
        string s = lines[li];
        if (!s.empty() && s.back() == '\r') s.pop_back();
        if (s.empty()) return "blank line " + to_string(li + 1);
        for (unsigned char c : s)
            if (!(isAlnum(c) || c == '=' || c == '(' || c == ')')) return "illegal character on line " + to_string(li + 1);
        size_t eq = s.find('=');
        if (eq == string::npos || s.find('=', eq + 1) != string::npos) return "line " + to_string(li + 1) + " must contain exactly one '='";
        string a = s.substr(0, eq), b = s.substr(eq + 1);
        bool ret = false;
        if (b.compare(0, 8, "(return)") == 0) { ret = true; b = b.substr(8); }
        for (unsigned char c : a) if (!isAlnum(c)) return "bad left side on line " + to_string(li + 1);
        for (unsigned char c : b) if (!isAlnum(c)) return "bad right side on line " + to_string(li + 1);
        if (a.size() > 3 || b.size() > 3) return "string longer than 3 on line " + to_string(li + 1);
        prog.lines.push_back({a, b, ret});
    }
    prog.build();
    return "";
}

// ------------------------------------------------------------------ test string generation
struct Gen {
    int fam;
    unsigned long long seed;
    mt19937_64 rng;
    vector<pair<string, string>> small;  // for the small families
    size_t blockLo = 0, blockHi = 0;      // for the exhaustive blocks
    vector<string> U;
    explicit Gen(long long tid) : fam((int)(tid % 100)), seed((unsigned long long)(tid / 100)), rng(((unsigned long long)(tid / 100)) * 0x9e3779b97f4a7c15ULL + 12345) {
        auto rs = [&](int len) { string s; for (int i = 0; i < len; i++) s.push_back("abc"[rng() % 3]); return s; };
        auto rep = [&](char c, int k) { return string(k, c); };
        if (fam == 1) {
            small = {{"abcabc", "bca"}, {"abc", "abca"}, {"aabbcc", "abbc"}, {"acb", "bc"}};
        } else if (fam == 3 || fam == 4) {
            string r = rs(10);
            for (int i = 0; i < 10; i++)
                for (int j = 0; j < 10; j++) {
                    if (fam == 3) small.push_back({r.substr(i), r.substr(j)});
                    else small.push_back({r.substr(0, i + 1), r.substr(0, j + 1)});
                }
        } else if (fam == 5) {
            small = {{rep('c', 99) + "a", rep('c', 9) + "b"}, {rep('c', 99) + "a", rep('c', 9) + "a"}};
        } else if (fam == 6) {
            string s = rs(500);
            small = {{rep('c', 599) + "a", rep('c', 99) + "b"}, {s, s.substr(125, 250)}};
        } else if (fam >= 7 && fam <= 16) {
            for (int len = 1; len <= 6; len++) {
                int tot = 1;
                for (int i = 0; i < len; i++) tot *= 3;
                for (int v = 0; v < tot; v++) {
                    string s(len, 'a');
                    int x = v;
                    for (int i = len - 1; i >= 0; i--) { s[i] = "abc"[x % 3]; x /= 3; }
                    U.push_back(s);
                }
            }
            size_t total = U.size() * U.size();
            size_t B = total / 10;
            int blk = fam - 7;
            blockLo = blk * B;
            blockHi = (blk == 9) ? total : (blk + 1) * B;
        } else {
            // family 2 and any unknown Tid: 100 random pairs, |s| = 10, t a slice of s mutated 60% of the time
            for (int q = 0; q < 100; q++) {
                string s = rs(10);
                int st = (int)(rng() % 10);
                int len = 1 + (int)(rng() % (10 - st));
                string t = s.substr(st, len);
                if (rng() % 100 < 60) {
                    int p = (int)(rng() % t.size());
                    char old = t[p];
                    char nc;
                    do { nc = "abc"[rng() % 3]; } while (nc == old);
                    t[p] = nc;
                }
                small.push_back({s, t});
            }
        }
    }
    size_t count() const { return (fam >= 7 && fam <= 16) ? (blockHi - blockLo) : small.size(); }
    pair<const string&, const string&> get(size_t i) const {
        if (fam >= 7 && fam <= 16) {
            size_t idx = blockLo + i;
            return {U[idx / U.size()], U[idx % U.size()]};
        }
        return {small[i].first, small[i].second};
    }
};

int main(int argc, char** argv) {
    if (argc >= 4 && string(argv[1]) == "--run") {
        FILE* f = fopen(argv[2], "rb");
        string text;
        if (f) { char b[4096]; size_t r; while ((r = fread(b, 1, sizeof b, f)) > 0) text.append(b, r); fclose(f); }
        Program prog;
        string err = parseProgram(text, prog);
        if (!err.empty()) { printf("PARSE ERROR: %s\n", err.c_str()); return 1; }
        string inp = argv[3], res;
        long long execs = 0;
        int L = (int)inp.size();
        long long C = max(2LL * L * L, 50LL);
        Runner rn(prog);
        Status st = rn.run(inp, 2 * C, 2 * (2 * L + 10), res, execs);
        printf("status=%d execs=%lld result=%s\n", (int)st, execs, res.c_str());
        return 0;
    }
    if (argc < 3) gradererr("usage");
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) gradererr("cannot open input");
    Reader in(fi);
    long long tid;
    if (!in.integer(tid) || tid < 0) gradererr("bad input Tid");

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    string text;
    {
        char b[1 << 15];
        size_t r;
        while ((r = fread(b, 1, sizeof b, fo)) > 0) {
            text.append(b, r);
            if (text.size() > (1u << 20)) finish(0, "invalid: program text too large");
        }
        fclose(fo);
    }
    Program prog;
    string err = parseProgram(text, prog);
    if (!err.empty()) { printf("%s\n", err.c_str()); finish(0, "invalid program"); }

    Gen gen(tid);
    Runner rn(prog);
    double sum = 0;
    size_t total = gen.count();
    string res;
    for (size_t i = 0; i < total; i++) {
        auto pr = gen.get(i);
        string input = pr.first + "S" + pr.second;
        int L = (int)input.size();
        long long C = max(2LL * L * L, 50LL);
        long long execs = 0;
        Status st = rn.run(input, 2 * C, 2 * (2 * L + 10), res, execs);
        if (st != OK) {
            printf("string %zu (L=%d): %s\n", i, L, st == TOO_MANY_EXEC ? "too many executions" : st == TOO_LONG ? "string too long" : st == TIME_BUDGET ? "checker time budget exhausted" : "bad character");
            finish(0, "invalid: resource limit exceeded");
        }
        bool yes = pr.first.find(pr.second) != string::npos;
        if (res != (yes ? "1" : "0")) {
            printf("string %zu (L=%d) s=%s t=%s: expected %s, got '%s'\n", i, L, pr.first.substr(0, 40).c_str(), pr.second.substr(0, 40).c_str(), yes ? "1" : "0", res.substr(0, 20).c_str());
            finish(0, "invalid: wrong answer");
        }
        double x = (double)execs, Cd = (double)C;
        double Lx = 60.0 * max(0.0, (2.0 * Cd - x) / Cd);
        double P;
        if (execs == 0) P = 100;
        else if (Lx <= 60.0) P = Lx;
        else P = min(100.0, 60.0 + log(Cd / x));
        sum += P;
        if ((i & 1023) == 0 && (double)clock() / CLOCKS_PER_SEC > 9.0) {
            printf("checker time budget exhausted after %zu of %zu strings\n", i, total);
            finish(0, "invalid: could not verify within the time budget");
        }
    }
    printf("tid=%lld family=%d strings=%zu mean points=%.4f\n", tid, gen.fam, total, total ? sum / total : 0.0);
    finish(total ? sum / total : 0.0, "");
}
