// Checker for problem 23 (A=B program deciding whether t is a substring of s, input "sSt").
// The contestant output is an A=B program. Test strings are generated deterministically from Tid
// (see gen_cases); every string must be answered correctly within the limits, otherwise the file gets 0.
// Each string ("subcase") is scored from its execution count E and the file score is the mean.
#include "ckio.h"
#include <algorithm>
#include <cstdint>
#include <string>
#include <vector>
#if defined(__SSE2__)
#include <emmintrin.h>
#endif

// ---------------------------------------------------------------- test generation
struct Rng {
    uint64_t s;
    explicit Rng(uint64_t seed) : s(seed * 0x9E3779B97F4A7C15ULL + 0x1234567ULL) {}
    uint64_t next() {
        uint64_t z = (s += 0x9E3779B97F4A7C15ULL);
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31);
    }
    int range(int lo, int hi) { return lo + (int)(next() % (uint64_t)(hi - lo + 1)); }  // inclusive
    double uni() { return (next() >> 11) * (1.0 / 9007199254740992.0); }
};

static std::string rand_word(Rng& R, int len, const std::string& alpha) {
    std::string w(len, 'a');
    // occasionally periodic (with a possible defect) to stress partial-match handling
    if (len >= 4 && R.uni() < 0.25) {
        int per = R.range(1, std::min(4, len - 1));
        std::string blk(per, 'a');
        for (auto& ch : blk) ch = alpha[R.next() % alpha.size()];
        for (int i = 0; i < len; i++) w[i] = blk[i % per];
        if (R.uni() < 0.5) w[R.next() % len] = alpha[R.next() % alpha.size()];
        return w;
    }
    for (auto& ch : w) ch = alpha[R.next() % alpha.size()];
    return w;
}

// one random case with total length L = |s| + 1 + |t|
static std::string rand_case(Rng& R, int L) {
    static const char* ALPHAS[] = {"a", "b", "c", "ab", "ac", "bc", "abc", "abc", "abc", "ab"};
    std::string alpha = ALPHAS[R.next() % 10];
    int maxT = L - 2;  // |s| >= 1
    int lt;
    double u = R.uni();
    if (u < 0.4) lt = R.range(1, std::min(6, maxT));
    else if (u < 0.85) lt = R.range(1, std::max(1, maxT / 2));
    else lt = R.range(std::max(1, maxT / 2), maxT);
    int ls = L - 1 - lt;
    std::string s = rand_word(R, ls, alpha), t;
    double v = R.uni();
    if (lt <= ls && v < 0.45) {  // planted occurrence
        int p = R.range(0, ls - lt);
        t = s.substr(p, lt);
    } else if (lt <= ls && v < 0.8) {  // near miss: one changed character
        int p = R.range(0, ls - lt);
        t = s.substr(p, lt);
        int q = R.range(0, lt - 1);
        char old = t[q];
        const char* abc = "abc";
        char nc = abc[R.next() % 3];
        if (nc == old) nc = abc[(nc - 'a' + 1) % 3];
        t[q] = nc;
    } else {
        t = rand_word(R, lt, alpha);
    }
    return s + "S" + t;
}

static std::vector<std::string> gen_cases(uint64_t tid) {
    std::vector<std::string> v = {
        "aSa", "aSb", "aSaa", "abSab", "abSba", "aabSab", "abaSaa", "abcSc", "aaabSaab", "ababSabb",
    };
    Rng R(tid);
    for (int i = 0; i < 12; i++) v.push_back(rand_case(R, R.range(3, 12)));
    for (int i = 0; i < 10; i++) v.push_back(rand_case(R, R.range(13, 100)));
    for (int i = 0; i < 5; i++) v.push_back(rand_case(R, R.range(101, 400)));
    for (int i = 0; i < 2; i++) v.push_back(rand_case(R, R.range(401, 800)));
    v.push_back(rand_case(R, R.range(900, 1000)));
    return v;
}

// ---------------------------------------------------------------- program parsing
struct Instr {
    std::string lhs, rhs;
    bool ret;
};

static int cid(unsigned char c) {
    if (c >= 'a' && c <= 'z') return c - 'a';
    if (c >= 'A' && c <= 'Z') return 26 + c - 'A';
    if (c >= '0' && c <= '9') return 52 + c - '0';
    return -1;
}
static const int NPAT = 62 + 62 * 62 + 62 * 62 * 62;
static inline int pat_id(const unsigned char* p, int k) {
    if (k == 1) return cid(p[0]);
    if (k == 2) return 62 + cid(p[0]) * 62 + cid(p[1]);
    return 62 + 62 * 62 + (cid(p[0]) * 62 + cid(p[1])) * 62 + cid(p[2]);
}

static bool valid_part(const std::string& s) {
    if (s.size() > 3) return false;
    for (unsigned char c : s)
        if (cid(c) < 0) return false;
    return true;
}

// ---------------------------------------------------------------- simulator
// The working string lives in a raw buffer padded with zero bytes so that SSE2 loads past the end are safe.
struct Sim {
    std::vector<Instr> prog;
    std::vector<int> firstOf;  // pattern -> first instruction index with that lhs (or -1)
    std::vector<unsigned char> relevant;  // bitset over pattern ids: is it some instruction's (first) lhs?
    int emptyIdx = 1 << 30;    // first instruction with empty lhs
    std::vector<int> cnt;      // occurrences of each relevant pattern in the current string
    uint64_t bits[16];         // instruction i "enabled" (its lhs occurs) -- only for first-of-pattern instrs
    std::vector<char> buf;
    int len = 0;

    void setup() {
        firstOf.assign(NPAT, -1);
        relevant.assign(NPAT / 8 + 1, 0);
        cnt.assign(NPAT, 0);
        for (int i = 0; i < (int)prog.size(); i++) {
            const std::string& l = prog[i].lhs;
            if (l.empty()) {
                if (emptyIdx > i) emptyIdx = i;
            } else {
                int id = pat_id((const unsigned char*)l.data(), (int)l.size());
                if (firstOf[id] < 0) {
                    firstOf[id] = i;
                    relevant[id >> 3] |= (unsigned char)(1u << (id & 7));
                }
            }
        }
    }
    inline void touch(int id, int sign) {
        if (!(relevant[id >> 3] >> (id & 7) & 1)) return;
        int i = firstOf[id];
        if (sign > 0) {
            if (cnt[id]++ == 0) bits[i >> 6] |= 1ULL << (i & 63);
        } else {
            if (--cnt[id] == 0) bits[i >> 6] &= ~(1ULL << (i & 63));
        }
    }
    // add (+1) or remove (-1) all substrings of length 1..3 that start in [qlo, qhi) and end within [0, hi)
    inline void window(int qlo, int qhi, int hi, int sign) {
        const unsigned char* p = (const unsigned char*)buf.data();
        for (int q = qlo; q < qhi; q++) {
            if (q + 1 <= hi) touch(cid(p[q]), sign);
            if (q + 2 <= hi) touch(62 + cid(p[q]) * 62 + cid(p[q + 1]), sign);
            if (q + 3 <= hi) touch(62 + 62 * 62 + (cid(p[q]) * 62 + cid(p[q + 1])) * 62 + cid(p[q + 2]), sign);
        }
    }
    // leftmost occurrence of pat (length 1..3) in buf[0, len); it is known to exist
    int find(const std::string& pat) {
        const int k = (int)pat.size();
        const char* b = buf.data();
#if defined(__SSE2__)
        const __m128i v0 = _mm_set1_epi8(pat[0]);
        const __m128i v1 = _mm_set1_epi8(k >= 2 ? pat[1] : 0);
        const __m128i v2 = _mm_set1_epi8(k >= 3 ? pat[2] : 0);
        for (int i = 0; i + k <= len; i += 16) {
            __m128i m = _mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(b + i)), v0);
            if (k >= 2) m = _mm_and_si128(m, _mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(b + i + 1)), v1));
            if (k >= 3) m = _mm_and_si128(m, _mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(b + i + 2)), v2));
            unsigned mask = (unsigned)_mm_movemask_epi8(m);
            if (mask) {
                int j = i + __builtin_ctz(mask);
                return (j + k <= len) ? j : -1;
            }
        }
        return -1;
#else
        for (int i = 0; i + k <= len; i++) {
            if (b[i] != pat[0]) continue;
            if (k >= 2 && b[i + 1] != pat[1]) continue;
            if (k >= 3 && b[i + 2] != pat[2]) continue;
            return i;
        }
        return -1;
#endif
    }
    // returns: 0 = finished (out set), 1 = too many executions, 2 = string too long
    int run(const std::string& input, long long maxExec, size_t maxLen, std::string& out, long long& execs) {
        std::fill(cnt.begin(), cnt.end(), 0);
        memset(bits, 0, sizeof bits);
        buf.assign(maxLen + 64, 0);
        len = (int)input.size();
        memcpy(buf.data(), input.data(), len);
        window(0, len, len, +1);
        execs = 0;
        for (;;) {
            int pick = 1 << 30;
            for (int w = 0; w < 16; w++)
                if (bits[w]) { pick = w * 64 + __builtin_ctzll(bits[w]); break; }
            if (emptyIdx < pick) pick = emptyIdx;
            if (pick >= (1 << 30)) { out.assign(buf.data(), len); return 0; }
            if (++execs > maxExec) return 1;
            const Instr& I = prog[pick];
            if (I.ret) { out = I.rhs; return 0; }
            int a = (int)I.lhs.size(), b = (int)I.rhs.size();
            int pos = a ? find(I.lhs) : 0;
            if (pos < 0) fail("internal: pattern bookkeeping mismatch");
            int newLen = len - a + b;
            if (newLen > (int)maxLen) return 2;
            // substrings that overlap the replaced range (or span the insertion point) change
            int lo = std::max(0, pos - 2);
            window(lo, pos + a, len, -1);
            if (a != b) memmove(buf.data() + pos + b, buf.data() + pos + a, len - pos - a);
            memcpy(buf.data() + pos, I.rhs.data(), b);
            if (newLen < len) memset(buf.data() + newLen, 0, len - newLen);
            len = newLen;
            window(lo, pos + b, len, +1);
        }
    }
};

int main(int argc, char** argv) {
    if (argc < 3) fail("usage: check in out [ref]");
    Reader in(argv[1]);
    long long tid;
    if (!in.read_int(tid, 0, 4000000000LL)) fail("bad input file");

    // ---- parse the program
    Reader out(argv[2]);
    if (!out.ok()) fail("cannot open output");
    Sim sim;
    std::string line;
    bool trunc;
    long long lineNo = 0;
    while (out.line(line, 4096, &trunc)) {
        lineNo++;
        if (trunc) fail("line %lld is too long", lineNo);
        // tolerate surrounding whitespace (incl. '\r'); skip blank lines
        size_t a = 0, b = line.size();
        while (a < b && is_ws((unsigned char)line[a])) a++;
        while (b > a && is_ws((unsigned char)line[b - 1])) b--;
        if (a == b) continue;
        std::string ln = line.substr(a, b - a);
        size_t eq = ln.find('=');
        if (eq == std::string::npos || ln.find('=', eq + 1) != std::string::npos)
            fail("line %lld must contain exactly one '='", lineNo);
        Instr I;
        I.lhs = ln.substr(0, eq);
        std::string r = ln.substr(eq + 1);
        I.ret = false;
        if (r.compare(0, 8, "(return)") == 0) { I.ret = true; r = r.substr(8); }
        I.rhs = r;
        if (!valid_part(I.lhs) || !valid_part(I.rhs))
            fail("line %lld: each side must be at most 3 characters from [a-zA-Z0-9] (plus the (return) keyword)", lineNo);
        sim.prog.push_back(I);
        if (sim.prog.size() > 1000) fail("more than 1000 instructions");
    }
    sim.setup();

    // ---- run all generated strings
    std::vector<std::string> cases = gen_cases((uint64_t)tid);
    double sum = 0;
    for (size_t ci = 0; ci < cases.size(); ci++) {
        const std::string& w = cases[ci];
        long long Ls = (long long)w.size();
        size_t sp = w.find('S');
        std::string s = w.substr(0, sp), t = w.substr(sp + 1);
        std::string expect = (s.find(t) != std::string::npos) ? "1" : "0";
        long long C = std::max(2 * Ls * Ls, 50LL);
        std::string res;
        long long E;
        int st = sim.run(w, 2 * C, (size_t)(2 * (2 * Ls + 10)), res, E);
        if (st == 1) fail("case %zu (L=%lld): more than %lld instruction executions", ci + 1, Ls, 2 * C);
        if (st == 2) fail("case %zu (L=%lld): string length exceeded %lld", ci + 1, Ls, 2 * (2 * Ls + 10));
        if (res != expect) {
            std::string shown = res.size() > 40 ? res.substr(0, 40) + "..." : res;
            fail("case %zu (L=%lld, |s|=%zu, |t|=%zu): output '%s', expected '%s'", ci + 1, Ls, s.size(), t.size(),
                 shown.c_str(), expect.c_str());
        }
        double pts;
        if (E == 0) pts = 100.0;
        else {
            double x = (double)E, Cd = (double)C;
            double low = 60.0 * std::max(0.0, (2.0 * Cd - x) / Cd);
            pts = log_band(low, Cd / x);
        }
        sum += pts;
        note("case %zu L=%lld answer=%s E=%lld C=%lld points=%.4f", ci + 1, Ls, expect.c_str(), E, C, pts);
    }
    finish(sum / (double)cases.size());
}
