// Checker for problem 23 (A=B: is t a substring of s?).
// usage: check <input Tid> <contestant output = A=B program> <reference (unused)>
//        check --dump <Tid>      (debug: print the generated test strings)
//
// The checker generates the test strings deterministically from Tid (see gen()),
// runs the submitted A=B program on each, and requires every one to be answered
// correctly within the limits.  The file score is the mean of per-string scores.
#include "common.h"
#include <algorithm>
#include <emmintrin.h>

// ---------------------------------------------------------------- generator
static uint64_t rs;
static uint64_t rnd() {
    uint64_t z = (rs += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}
static int rint(int lo, int hi) { return lo + (int)(rnd() % (uint64_t)(hi - lo + 1)); }
static std::string rstr(int len, int k = 3) {
    std::string s(len, 'a');
    for (auto& c : s) c = (char)('a' + rint(0, k - 1));
    return s;
}
struct Case { std::string s, t; };

// a string of length len containing t as a substring at a random place
static std::string withSub(const std::string& t, int len, int k = 3) {
    std::string s = rstr(len, k);
    int p = rint(0, len - (int)t.size());
    s.replace(p, t.size(), t);
    return s;
}
// t' = t with one position changed, retried until t' is not a substring of s
static bool nearMiss(const std::string& s, std::string& t) {
    for (int it = 0; it < 200; it++) {
        std::string u = t;
        int p = rint(0, (int)u.size() - 1);
        u[p] = (char)('a' + (u[p] - 'a' + rint(1, 2)) % 3);
        if (s.find(u) == std::string::npos) { t = u; return true; }
    }
    return false;
}

static std::vector<Case> gen(uint64_t tid) {
    rs = tid * 0x2545F4914F6CDD1DULL + 0x1234567ULL;
    for (int i = 0; i < 4; i++) rnd();
    std::vector<Case> v;
    // 0. minimal length L = 3
    v.push_back({rstr(1), rstr(1)});
    // 1. tiny
    v.push_back({rstr(rint(1, 4)), rstr(rint(1, 3))});
    // 2. small, substring present
    { std::string s = rstr(rint(6, 25)); int a = rint(0, (int)s.size() - 1), b = rint(a + 1, (int)s.size());
      v.push_back({s, s.substr(a, b - a)}); }
    // 3. t longer than s
    { int n = rint(1, 40); v.push_back({rstr(n), rstr(n + rint(1, 25))}); }
    // 4. t == s (or t == s with one char changed: same length, absent)
    { std::string s = rstr(rint(5, 120)); std::string t = s; if (rnd() & 1) nearMiss(s, t); v.push_back({s, t}); }
    // 5. near miss, medium
    { std::string s = rstr(rint(60, 250)); int m = rint(4, 40); int p = rint(0, (int)s.size() - m);
      std::string t = s.substr(p, m); if (!nearMiss(s, t)) t = std::string(m, 'c') + "a"; v.push_back({s, t}); }
    // 6. periodic / many partial matches: s = a^p b ..., t = a^q b
    { int p = rint(20, 200), q = rint(std::max(1, p - 15), p + 15);
      char x = (char)('a' + rint(0, 2)), y = (char)('a' + (x - 'a' + rint(1, 2)) % 3);
      v.push_back({std::string(p, x) + y + rstr(rint(0, 30)), std::string(q, x) + y}); }
    // 7. t is a suffix of s
    { std::string s = rstr(rint(150, 450)); int m = rint(1, 60); v.push_back({s, s.substr(s.size() - m)}); }
    // 8. t is a prefix of s, and single-character t
    { std::string s = rstr(rint(100, 300), 2); if (rnd() & 1) v.push_back({s, s.substr(0, rint(1, 40))});
      else v.push_back({s, std::string(1, (rnd() & 1) ? 'c' : s[rint(0, (int)s.size() - 1)])}); }
    // 9. large, t present and long, L = 1000
    { int m = rint(80, 450); int n = 1000 - 1 - m; std::string t = rstr(m); v.push_back({withSub(t, n), t}); }
    // 10. large, t absent (near miss of a long substring), L = 1000
    { int m = rint(20, 400); int n = 1000 - 1 - m; std::string s = rstr(n); int p = rint(0, n - m);
      std::string t = s.substr(p, m); if (!nearMiss(s, t)) t = rstr(m); v.push_back({s, t}); }
    // 11. large periodic adversarial, L in [900,1000]
    { int L = rint(900, 1000); int m = rint(10, 300); int n = L - 1 - m;
      char x = (char)('a' + rint(0, 2)), y = (char)('a' + (x - 'a' + 1) % 3);
      std::string s = std::string(n - 1, x) + y;
      std::string t;
      int kind = rint(0, 2);
      if (kind == 0) t = std::string(m - 1, x) + y;          // present (at the end)
      else if (kind == 1) t = std::string(m - 1, x) + (char)('a' + (x - 'a' + 2) % 3);  // absent
      else t = std::string(m, x);                             // present
      v.push_back({s, t}); }
    // 12. medium, |s| ~ |t|, random (mostly absent) or present at a random place
    { int n = rint(100, 250), m = rint(n / 2, n); std::string t = rstr(m);
      v.push_back({(rnd() & 1) ? withSub(t, n) : rstr(n), t}); }
    // 13. medium random over two letters with short t
    { std::string s = rstr(rint(200, 500), 2); std::string t = rstr(rint(2, 12), (rnd() & 1) ? 2 : 3);
      v.push_back({s, t}); }
    return v;
}

// ---------------------------------------------------------------- program parsing
static int code(unsigned char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'z') return 10 + c - 'a';
    if (c >= 'A' && c <= 'Z') return 36 + c - 'A';
    return -1;
}
static int patId(const char* p, int len) {
    if (len == 1) return code(p[0]);
    if (len == 2) return 62 + code(p[0]) * 62 + code(p[1]);
    return 62 + 3844 + (code(p[0]) * 62 + code(p[1])) * 62 + code(p[2]);
}
static const int NID = 62 + 3844 + 238328;

struct Instr { std::string a, b; bool ret; };

// ---------------------------------------------------------------- interpreter
struct Machine {
    std::vector<Instr> ins;           // effective instructions (first line per distinct string1)
    std::vector<int> pid;             // pattern id per effective instruction (-1 = empty)
    std::vector<int> owner;           // id -> effective instruction index or -1
    std::vector<int> cnt;             // id -> number of occurrences in current string
    std::vector<uint64_t> act;        // bitset of applicable instructions
    std::vector<char> buf;
    int len = 0;

    void init(const std::vector<Instr>& prog) {
        std::vector<char> seenEmpty(1, 0);
        owner.assign(NID, -1);
        for (auto& in : prog) {
            int id = in.a.empty() ? -1 : patId(in.a.data(), (int)in.a.size());
            if (id < 0) {
                ins.push_back(in); pid.push_back(-1);
                break;  // everything below an empty-pattern line is unreachable
            }
            if (owner[id] >= 0) continue;  // shadowed by an earlier line
            owner[id] = (int)ins.size();
            ins.push_back(in); pid.push_back(id);
        }
        cnt.assign(NID, 0);
        act.assign((ins.size() + 63) / 64 + 1, 0);
    }
    inline void inc(int id) {
        if (cnt[id]++ == 0) { int o = owner[id]; if (o >= 0) act[o >> 6] |= 1ULL << (o & 63); }
    }
    inline void dec(int id) {
        if (--cnt[id] == 0) { int o = owner[id]; if (o >= 0) act[o >> 6] &= ~(1ULL << (o & 63)); }
    }
    // add/remove all substrings (len 1..3) starting at positions [lo,hi)
    inline void touch(int lo, int hi, bool add) {
        const unsigned char* s = (const unsigned char*)buf.data();
        for (int i = lo; i < hi; i++) {
            int c0 = code(s[i]);
            if (add) inc(c0); else dec(c0);
            if (i + 1 < len) {
                int c1 = code(s[i + 1]);
                int id2 = 62 + c0 * 62 + c1;
                if (add) inc(id2); else dec(id2);
                if (i + 2 < len) {
                    int id3 = 62 + 3844 + (c0 * 62 + c1) * 62 + code(s[i + 2]);
                    if (add) inc(id3); else dec(id3);
                }
            }
        }
    }
    int findLeft(const std::string& p) const {
        const char* s = buf.data();
        const int m = (int)p.size();
        __m128i c0 = _mm_set1_epi8(p[0]);
        __m128i c1 = _mm_set1_epi8(m > 1 ? p[1] : 0);
        __m128i c2 = _mm_set1_epi8(m > 2 ? p[2] : 0);
        for (int i = 0; i + m <= len; i += 16) {
            __m128i e = _mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(s + i)), c0);
            if (m > 1) e = _mm_and_si128(e, _mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(s + i + 1)), c1));
            if (m > 2) e = _mm_and_si128(e, _mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(s + i + 2)), c2));
            unsigned mask = (unsigned)_mm_movemask_epi8(e);
            if (mask) {
                int pos = i + __builtin_ctz(mask);
                return pos + m <= len ? pos : -1;
            }
        }
        return -1;
    }
    // returns 0 ok (result in out), 1 = exceeded execution limit, 2 = exceeded length limit
    int run(const std::string& input, long long maxExec, int maxLen, std::string& out, long long& E) {
        for (auto& w : act) w = 0;
        for (size_t i = 0; i < ins.size(); i++)
            if (pid[i] < 0) act[i >> 6] |= 1ULL << (i & 63);
        buf.assign(maxLen + 64, 0);
        len = (int)input.size();
        memcpy(buf.data(), input.data(), len);
        // reset counts (only ids that could be set are touched below)
        touch(0, len, true);
        E = 0;
        int rc = 0;
        for (;;) {
            int k = -1;
            for (size_t w = 0; w < act.size(); w++)
                if (act[w]) { k = (int)(w * 64 + __builtin_ctzll(act[w])); break; }
            if (k < 0) { out.assign(buf.data(), len); break; }
            const Instr& in = ins[k];
            int p = in.a.empty() ? 0 : findLeft(in.a);
            if (p < 0) { rc = 3; break; }  // internal inconsistency (should not happen)
            if (++E > maxExec) { rc = 1; break; }
            if (in.ret) { out = in.b; break; }
            const int a = (int)in.a.size(), b = (int)in.b.size();
            if (len - a + b > maxLen) { rc = 2; break; }
            int lo = std::max(0, p - 2);
            touch(lo, std::min(len, p + a), false);
            if (a != b) {
                memmove(buf.data() + p + b, buf.data() + p + a, len - p - a);
                if (b < a) memset(buf.data() + len - (a - b), 0, a - b);
            }
            memcpy(buf.data() + p, in.b.data(), b);
            len += b - a;
            touch(lo, std::min(len, p + b), true);
        }
        // clear counts for the next run
        touch(0, len, false);
        return rc;
    }
};

int main(int argc, char** argv) {
    if (argc >= 3 && strcmp(argv[1], "--dump") == 0) {
        auto v = gen(strtoull(argv[2], nullptr, 10));
        for (auto& c : v) printf("%sS%s %d\n", c.s.c_str(), c.t.c_str(), c.s.find(c.t) != std::string::npos);
        return 0;
    }
    std::vector<Instr> prog;
    auto parseProgram = [&](const char* path) {
        Reader out(path);
        std::string line;
        bool tooLong;
        while (out.readLine(line, 256, tooLong)) {
            if (tooLong) reject("program line too long");
            // trim surrounding whitespace
            size_t b = 0, e = line.size();
            while (b < e && Reader::isWS((unsigned char)line[b])) b++;
            while (e > b && Reader::isWS((unsigned char)line[e - 1])) e--;
            if (b == e) continue;  // blank line
            std::string l = line.substr(b, e - b);
            size_t eq = l.find('=');
            if (eq == std::string::npos || l.find('=', eq + 1) != std::string::npos)
                reject("each line must contain exactly one '='");
            Instr I;
            I.a = l.substr(0, eq);
            std::string r = l.substr(eq + 1);
            I.ret = false;
            if (r.compare(0, 8, "(return)") == 0) { I.ret = true; r = r.substr(8); }
            I.b = r;
            if (I.a.size() > 3 || I.b.size() > 3) reject("string1/string2 longer than 3");
            for (char c : I.a) if (code((unsigned char)c) < 0) reject("illegal character in string1");
            for (char c : I.b) if (code((unsigned char)c) < 0) reject("illegal character in string2");
            prog.push_back(I);
            if (prog.size() > 1000) reject("more than 1000 instructions");
        }
        if (prog.empty()) reject("empty program");
    };
    if (argc >= 4 && strcmp(argv[1], "--run") == 0) {  // debug: run program argv[2] on string argv[3]
        parseProgram(argv[2]);
        Machine M;
        M.init(prog);
        std::string inp = argv[3], res;
        long long L = (long long)inp.size(), C = std::max(2 * L * L, 50LL), E;
        int rc = M.run(inp, 2 * C, (int)(2 * (2 * L + 10)), res, E);
        printf("rc=%d E=%lld result=%s\n", rc, E, res.c_str());
        return 0;
    }
    if (argc < 3) reject("usage");
    Reader in(argv[1]);
    long long tid;
    if (!in.readLL(tid) || tid < 0) reject("bad input");

    // ---- parse the program
    parseProgram(argv[2]);

    Machine M;
    M.init(prog);
    auto cases = gen((uint64_t)tid);
    double sum = 0;
    long long totalE = 0;
    for (size_t i = 0; i < cases.size(); i++) {
        const Case& c = cases[i];
        std::string inp = c.s + "S" + c.t;
        long long L = (long long)inp.size();
        long long C = std::max(2 * L * L, 50LL);
        std::string res;
        long long E;
        int rc = M.run(inp, 2 * C, (int)(2 * (2 * L + 10)), res, E);
        char msg[160];
        if (rc == 1) { snprintf(msg, sizeof msg, "string %zu (L=%lld): execution limit exceeded", i, L); reject(msg); }
        if (rc == 2) { snprintf(msg, sizeof msg, "string %zu (L=%lld): string length limit exceeded", i, L); reject(msg); }
        if (rc != 0) reject("internal error");
        const char* want = c.s.find(c.t) != std::string::npos ? "1" : "0";
        if (res != want) {
            snprintf(msg, sizeof msg, "string %zu (L=%lld): wrong answer (expected %s)", i, L, want);
            reject(msg);
        }
        double x = (double)E;
        double Lx = 60.0 * std::max(0.0, (2.0 * C - x) / C);
        double pi = logBandMin(x, (double)C, Lx);
        fprintf(stderr, "string %zu: L=%lld E=%lld C=%lld answer=%s points=%.4f\n", i, L, E, C, want, pi);
        sum += pi;
        totalE += E;
    }
    char msg[128];
    snprintf(msg, sizeof msg, "ok, %zu strings, total executions %lld", cases.size(), totalE);
    finish(sum / cases.size(), msg);
}
