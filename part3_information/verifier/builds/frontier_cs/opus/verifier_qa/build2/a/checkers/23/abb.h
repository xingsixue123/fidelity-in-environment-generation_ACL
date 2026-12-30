// A=B program parser, fast simulator and test-string generator for problem 23.
#pragma once
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <cmath>
#include <string>
#include <vector>
#include <random>
#include <algorithm>
#include <array>
#ifdef __SSE2__
#include <emmintrin.h>
#endif

namespace abb {

// ---------------------------------------------------------------- characters
// a-z -> 1..26, A-Z -> 27..52, 0-9 -> 53..62. 0 = "no character".
static inline int enc(char ch) {
    if (ch >= 'a' && ch <= 'z') return 1 + (ch - 'a');
    if (ch >= 'A' && ch <= 'Z') return 27 + (ch - 'A');
    if (ch >= '0' && ch <= '9') return 53 + (ch - '0');
    return -1;
}
static inline char dec(int c) {
    if (c >= 1 && c <= 26) return (char)('a' + c - 1);
    if (c >= 27 && c <= 52) return (char)('A' + c - 27);
    if (c >= 53 && c <= 62) return (char)('0' + c - 53);
    return '?';
}

struct Instr {
    std::string lhs, rhs;   // over [a-zA-Z0-9], length <= 3
    bool ret = false;
};

// ---------------------------------------------------------------- parsing
// Strict format (owner answer 5): every line must be a valid instruction; no blank lines, no spaces.
// A single terminating '\n' after the last instruction is tolerated, and each line may end with one '\r'
// (CRLF line endings). Returns false with a message on any violation.
static bool isWordChar(char ch) { return enc(ch) > 0; }

static bool parseProgram(const std::string& text, std::vector<Instr>& prog, std::string& err) {
    prog.clear();
    if (text.empty()) return true;   // zero instructions (will simply produce wrong answers)
    std::vector<std::string> lines;
    size_t start = 0;
    while (true) {
        size_t nl = text.find('\n', start);
        if (nl == std::string::npos) { lines.push_back(text.substr(start)); break; }
        lines.push_back(text.substr(start, nl - start));
        start = nl + 1;
        if (lines.size() > 1001) break;
    }
    // text ending with '\n' produces one final empty piece: drop exactly one.
    if (!lines.empty() && lines.back().empty() && text.back() == '\n') lines.pop_back();
    if (lines.size() > 1000) { err = "more than 1000 instructions"; return false; }
    for (size_t li = 0; li < lines.size(); li++) {
        std::string ln = lines[li];
        if (!ln.empty() && ln.back() == '\r') ln.pop_back();
        char buf[160];
        if (ln.empty()) { snprintf(buf, sizeof buf, "line %zu: empty line", li + 1); err = buf; return false; }
        int eqs = 0; size_t eqPos = 0;
        for (size_t i = 0; i < ln.size(); i++) {
            char ch = ln[i];
            if (ch == '=') { eqs++; eqPos = i; }
            else if (!(isWordChar(ch) || ch == '(' || ch == ')')) {
                snprintf(buf, sizeof buf, "line %zu: forbidden character (code %d)", li + 1, (int)(unsigned char)ch);
                err = buf; return false;
            }
        }
        if (eqs != 1) { snprintf(buf, sizeof buf, "line %zu: must contain exactly one '='", li + 1); err = buf; return false; }
        Instr in;
        in.lhs = ln.substr(0, eqPos);
        std::string rest = ln.substr(eqPos + 1);
        static const std::string RET = "(return)";
        if (rest.compare(0, RET.size(), RET) == 0) { in.ret = true; rest = rest.substr(RET.size()); }
        in.rhs = rest;
        for (char ch : in.lhs) if (!isWordChar(ch)) { snprintf(buf, sizeof buf, "line %zu: reserved character in string1", li + 1); err = buf; return false; }
        for (char ch : in.rhs) if (!isWordChar(ch)) { snprintf(buf, sizeof buf, "line %zu: reserved character in string2", li + 1); err = buf; return false; }
        if (in.lhs.size() > 3 || in.rhs.size() > 3) { snprintf(buf, sizeof buf, "line %zu: string longer than 3", li + 1); err = buf; return false; }
        prog.push_back(in);
    }
    return true;
}

// ---------------------------------------------------------------- simulator
enum Status { RETURNED = 0, HALTED = 1, TOO_MANY = 2, TOO_LONG = 3 };

static const uint16_t NONE = 0xFFFF;
static const int KEYS = 63 * 63 * 63;

struct Machine {
    std::vector<uint16_t> tab;      // first instruction index for each LHS key (length 1..3)
    int emptyIdx = NONE;            // first instruction with empty LHS
    int nIns = 0;
    std::vector<uint8_t> lhsLen, rhsLen, isRet;
    std::vector<std::array<uint8_t, 3>> rhsCode;
    std::vector<std::string> rhsStr;
    // working buffers
    std::vector<uint8_t> cur;
    std::vector<uint16_t> best;
    std::vector<int> cnt;           // positions whose best == instruction i
    uint64_t bits[16];              // instructions with cnt > 0

    static int key3(int c0, int c1, int c2) { return (c0 * 63 + c1) * 63 + c2; }

    void load(const std::vector<Instr>& prog) {
        tab.assign(KEYS, NONE);
        emptyIdx = NONE;
        nIns = (int)prog.size();
        lhsLen.assign(nIns, 0); rhsLen.assign(nIns, 0); isRet.assign(nIns, 0);
        rhsCode.assign(nIns, {0, 0, 0}); rhsStr.assign(nIns, "");
        for (int i = 0; i < nIns; i++) {
            const Instr& in = prog[i];
            lhsLen[i] = (uint8_t)in.lhs.size(); rhsLen[i] = (uint8_t)in.rhs.size(); isRet[i] = in.ret;
            rhsStr[i] = in.rhs;
            for (size_t j = 0; j < in.rhs.size(); j++) rhsCode[i][j] = (uint8_t)enc(in.rhs[j]);
            if (in.lhs.empty()) { if (emptyIdx == NONE) emptyIdx = i; continue; }
            int c[3] = {0, 0, 0};
            for (size_t j = 0; j < in.lhs.size(); j++) c[j] = enc(in.lhs[j]);
            int k = key3(c[0], c[1], c[2]);
            if (tab[k] == NONE) tab[k] = (uint16_t)i;
        }
        cnt.assign(nIns + 1, 0);
    }

    inline uint16_t bestAt(int q) const {
        // cur is zero-padded after the end, so shorter keys appear automatically near the end.
        int c0 = cur[q], c1 = cur[q + 1], c2 = cur[q + 2];
        uint16_t v = tab[c0 * 3969];
        uint16_t w = tab[c0 * 3969 + c1 * 63]; if (w < v) v = w;
        w = tab[(c0 * 63 + c1) * 63 + c2]; if (w < v) v = w;
        return v;
    }
    inline void addCnt(uint16_t v) { if (v != NONE) { if (cnt[v]++ == 0) bits[v >> 6] |= (1ULL << (v & 63)); } }
    inline void subCnt(uint16_t v) { if (v != NONE) { if (--cnt[v] == 0) bits[v >> 6] &= ~(1ULL << (v & 63)); } }
    inline int minIns() const {
        for (int w = 0; w < 16; w++) if (bits[w]) return (w << 6) + __builtin_ctzll(bits[w]);
        return NONE;
    }
    inline int findFirst(int len, uint16_t m) const {
        int i = 0;
        const uint16_t* b = best.data();
#ifdef __SSE2__
        __m128i mv = _mm_set1_epi16((short)m);
        for (; i + 8 <= len; i += 8) {
            __m128i x = _mm_loadu_si128((const __m128i*)(b + i));
            int mask = _mm_movemask_epi8(_mm_cmpeq_epi16(x, mv));
            if (mask) return i + (__builtin_ctz(mask) >> 1);
        }
#endif
        for (; i < len; i++) if (b[i] == m) return i;
        return -1;
    }

    // Runs the program on `input`. Returns status; `out` = final string (RETURNED/HALTED), E = executions.
    // Fails with TOO_MANY when an execution would be the (maxExec+1)-th, TOO_LONG when the string length
    // after an execution exceeds maxLen.
    Status run(const std::string& input, long long maxExec, int maxLen, std::string& out, long long& E) {
        int cap = std::max<int>(maxLen, (int)input.size()) + 8;
        if ((int)cur.size() < cap) { cur.assign(cap, 0); best.assign(cap, NONE); }
        int len = (int)input.size();
        for (int i = 0; i < len; i++) cur[i] = (uint8_t)enc(input[i]);
        cur[len] = cur[len + 1] = cur[len + 2] = 0;
        std::fill(cnt.begin(), cnt.end(), 0);
        memset(bits, 0, sizeof bits);
        for (int q = 0; q < len; q++) { best[q] = bestAt(q); addCnt(best[q]); }
        E = 0;
        while (true) {
            int m = minIns();
            int idx, p, l1;
            if (emptyIdx != NONE && emptyIdx < m) { idx = emptyIdx; p = 0; l1 = 0; }
            else if (m == NONE) {   // no executable line: output current string
                out.resize(len);
                for (int i = 0; i < len; i++) out[i] = dec(cur[i]);
                return HALTED;
            } else { idx = m; p = findFirst(len, (uint16_t)m); l1 = lhsLen[m]; }
            E++;
            if (E > maxExec) return TOO_MANY;
            if (isRet[idx]) { out = rhsStr[idx]; return RETURNED; }
            int l2 = rhsLen[idx];
            int newLen = len - l1 + l2;
            if (newLen > maxLen) return TOO_LONG;
            int lo = p - 2 < 0 ? 0 : p - 2;
            for (int q = lo; q < p + l1; q++) subCnt(best[q]);
            if (l1 != l2) {
                memmove(&cur[p + l2], &cur[p + l1], (size_t)(len - p - l1));
                memmove(&best[p + l2], &best[p + l1], sizeof(uint16_t) * (size_t)(len - p - l1));
            }
            for (int j = 0; j < l2; j++) cur[p + j] = rhsCode[idx][j];
            len = newLen;
            cur[len] = cur[len + 1] = cur[len + 2] = 0;
            for (int q = lo; q < p + l2; q++) { best[q] = bestAt(q); addCnt(best[q]); }
        }
    }
};

// ---------------------------------------------------------------- generator
// Reimplementation of the test-string families described by the problem owner:
//   Tid % 100 selects the family, Tid / 100 seeds the randomness (std::mt19937_64, whose output
//   sequence is fixed by the C++ standard; bounded values use plain modulo so they are portable).
struct Pair { std::string s, t; };

static const int EX_COUNT = 1092;                // a/b/c strings of length 1..6
static const long long EX_PAIRS = 1092LL * 1092; // ordered pairs

static std::string exString(int idx) {           // idx-th string: by length, then lexicographic
    int len = 1, base = 3;
    while (idx >= base) { idx -= base; len++; base *= 3; }
    std::string s(len, 'a');
    for (int i = len - 1; i >= 0; i--) { s[i] = (char)('a' + idx % 3); idx /= 3; }
    return s;
}

static int familyOf(unsigned long long tid) {
    int r = (int)(tid % 100);
    if (r >= 1 && r <= 16) return r;
    return ((r + 15) % 16) + 1;   // residues outside 1..16 (not used by the official tests) wrap around
}

struct Gen {
    std::mt19937_64 rng;
    explicit Gen(unsigned long long seed) : rng(seed) {}
    uint64_t rnd(uint64_t n) { return rng() % n; }
    std::string word(int n) { std::string s(n, 'a'); for (auto& ch : s) ch = (char)('a' + rnd(3)); return s; }
};

// Small families are materialised; exhaustive blocks are produced lazily by index range.
static void smallFamily(int fam, unsigned long long seed, std::vector<Pair>& out) {
    Gen g(seed);
    out.clear();
    switch (fam) {
    case 1: {
        std::string ab45; for (int i = 0; i < 45; i++) ab45 += "ab";
        out.push_back({"a", "a"});                               // minimal, t == s  -> 1
        out.push_back({"ab", "abc"});                            // t longer than s  -> 0
        out.push_back({ab45, "babababa" "bb"});                  // periodic near-miss, L = 101 -> 0
        out.push_back({"abcabc", "abcabc"});                     // t == s           -> 1
        break;
    }
    case 2:
        for (int k = 0; k < 100; k++) {
            std::string s = g.word(10);
            int len = 1 + (int)g.rnd(10);          // slice length uniform in 1..10
            int i = (int)g.rnd(11 - len);          // start uniform among valid positions
            std::string t = s.substr(i, len);
            if (g.rnd(10) < 6) { int p = (int)g.rnd(len); t[p] = (char)('a' + (t[p] - 'a' + 1 + (int)g.rnd(2)) % 3); }
            out.push_back({s, t});
        }
        break;
    case 3: {
        std::string w = g.word(10);
        for (int k = 0; k < 100; k++) { int i = (int)g.rnd(10), j = (int)g.rnd(10); out.push_back({w.substr(i), w.substr(j)}); }
        break;
    }
    case 4: {
        std::string w = g.word(10);
        for (int k = 0; k < 100; k++) { int i = 1 + (int)g.rnd(10), j = 1 + (int)g.rnd(10); out.push_back({w.substr(0, i), w.substr(0, j)}); }
        break;
    }
    case 5:
        out.push_back({std::string(99, 'c') + "a", std::string(9, 'c') + "b"});   // -> 0, L = 111
        out.push_back({std::string(99, 'c') + "a", std::string(9, 'c') + "a"});   // -> 1, L = 111
        break;
    case 6: {
        out.push_back({std::string(599, 'c') + "a", std::string(99, 'c') + "b"}); // -> 0, L = 701
        std::string s = g.word(500);
        out.push_back({s, s.substr(125, 250)});                                    // -> 1, L = 751
        break;
    }
    default: break;
    }
}

static void blockRange(int fam, long long& lo, long long& hi) {
    int k = fam - 7;  // 0..9
    lo = EX_PAIRS * k / 10;
    hi = EX_PAIRS * (k + 1) / 10;
}

static inline double stringScore(long long E, long long C) {
    if (E == 0) return 100.0;
    double Lx = 60.0 * std::max(0.0, (double)(2 * C - E) / (double)C);
    if (Lx <= 60.0) return Lx;
    return std::min(100.0, 60.0 + std::log((double)C / (double)E));
}

}  // namespace abb
