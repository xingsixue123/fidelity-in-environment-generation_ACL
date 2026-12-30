// A=B interpreter with incremental substring counting (used by check.cpp).
// Semantics: repeatedly pick the topmost line whose lhs occurs in the string
// (an empty lhs always occurs, at position 0); replace the leftmost occurrence
// of lhs by rhs, or, for a (return) line, end with rhs as the output.
// If no line applies, the current string is the output.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <string>
#include <vector>
#if defined(__SSE2__)
#include <emmintrin.h>
#endif

namespace ab {

static inline int ccode(unsigned char ch) {
    if (ch >= 'a' && ch <= 'z') return 1 + (ch - 'a');
    if (ch >= 'A' && ch <= 'Z') return 27 + (ch - 'A');
    if (ch >= '0' && ch <= '9') return 53 + (ch - '0');
    return 0;
}
static const int NP = 63 * 63 * 63;

struct Instr {
    std::string lhs, rhs;
    bool ret;
};

struct Program {
    std::vector<Instr> ins;      // truncated right after the first empty-lhs line
    std::vector<int> firstLine;  // per pattern id: first line having that lhs, -1 if none
    int emptyLine = -1;          // first line with empty lhs (always executable), -1 if none
    int nwords = 1;

    static int patId(const char* p, int k) {
        int c1 = k > 0 ? ccode(p[0]) : 0, c2 = k > 1 ? ccode(p[1]) : 0, c3 = k > 2 ? ccode(p[2]) : 0;
        return (c1 * 63 + c2) * 63 + c3;
    }
    void prepare(const std::vector<Instr>& all) {
        ins.clear();
        firstLine.assign(NP, -1);
        emptyLine = -1;
        for (size_t i = 0; i < all.size(); i++) {
            ins.push_back(all[i]);
            if (all[i].lhs.empty()) { emptyLine = (int)i; break; }
            int id = patId(all[i].lhs.data(), (int)all[i].lhs.size());
            if (firstLine[id] < 0) firstLine[id] = (int)i;
        }
        nwords = ((int)ins.size() + 63) / 64 + 1;
    }
};

enum Status { OK = 0, EXEC_LIMIT = 1, LEN_LIMIT = 2 };

struct Result {
    Status st;
    long long E;      // executed instructions (including a final (return) line)
    std::string out;  // final output string
};

struct Runner {
    const Program& P;
    std::vector<int> cnt;          // occurrence count per pattern id (substrings of length 1..3)
    std::vector<uint64_t> active;  // bit j: line j is the first line of its lhs and lhs occurs
    std::vector<int> touched;      // pattern ids whose count became nonzero (for cheap reset)
    std::vector<unsigned char> mem;  // string storage with padding
    unsigned char* s = nullptr;
    size_t n = 0;
    explicit Runner(const Program& p) : P(p), cnt(NP, 0) {}

    inline void inc(int id) {
        if (cnt[id]++ == 0) {
            touched.push_back(id);
            int l = P.firstLine[id];
            if (l >= 0) active[l >> 6] |= (1ULL << (l & 63));
        }
    }
    inline void dec(int id) {
        if (--cnt[id] == 0) {
            int l = P.firstLine[id];
            if (l >= 0) active[l >> 6] &= ~(1ULL << (l & 63));
        }
    }
    // add (sign>0) or remove (sign<0) all substrings of length 1..3 starting in [a,b)
    inline void scan(size_t a, size_t b, int sign) {
        if (b > n) b = n;
        for (size_t p = a; p < b; p++) {
            int id1 = ccode(s[p]) * 63 * 63;
            if (sign > 0) inc(id1); else dec(id1);
            if (p + 1 < n) {
                int id2 = id1 + ccode(s[p + 1]) * 63;
                if (sign > 0) inc(id2); else dec(id2);
                if (p + 2 < n) {
                    int id3 = id2 + ccode(s[p + 2]);
                    if (sign > 0) inc(id3); else dec(id3);
                }
            }
        }
    }
    // leftmost occurrence of pat (length 1..3); -1 if none
    long long findLeft(const std::string& pat) {
        int k = (int)pat.size();
        if (k == 1) {
            const void* q = memchr(s, (unsigned char)pat[0], n);
            return q ? (long long)((const unsigned char*)q - s) : -1;
        }
        if ((size_t)k > n) return -1;
        size_t last = n - k;  // last valid start
#if defined(__SSE2__)
        __m128i v0 = _mm_set1_epi8(pat[0]), v1 = _mm_set1_epi8(pat[1]);
        __m128i v2 = _mm_set1_epi8(k > 2 ? pat[2] : 0);
        for (size_t i = 0; i <= last; i += 16) {
            unsigned m = (unsigned)_mm_movemask_epi8(_mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(s + i)), v0));
            if (!m) continue;
            m &= (unsigned)_mm_movemask_epi8(_mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(s + i + 1)), v1));
            if (k > 2 && m)
                m &= (unsigned)_mm_movemask_epi8(_mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(s + i + 2)), v2));
            if (m) {
                size_t pos = i + __builtin_ctz(m);
                return pos <= last ? (long long)pos : -1;
            }
        }
        return -1;
#else
        for (size_t i = 0; i <= last; i++)
            if (s[i] == (unsigned char)pat[0] && s[i + 1] == (unsigned char)pat[1] &&
                (k < 3 || s[i + 2] == (unsigned char)pat[2]))
                return (long long)i;
        return -1;
#endif
    }
    // Run on input; fails with EXEC_LIMIT if more than execLimit instructions would be
    // executed, LEN_LIMIT if the string length would exceed lenLimit.
    Result run(const std::string& input, long long execLimit, size_t lenLimit) {
        for (int id : touched) cnt[id] = 0;
        touched.clear();
        active.assign(P.nwords, 0);
        size_t cap = (lenLimit > input.size() ? lenLimit : input.size()) + 64;
        if (mem.size() < cap) mem.assign(cap, 0);
        s = mem.data();
        n = input.size();
        memcpy(s, input.data(), n);
        scan(0, n, +1);
        Result R{OK, 0, ""};
        const int nw = P.nwords;
        while (true) {
            int line = -1;
            for (int w = 0; w < nw; w++)
                if (active[w]) { line = w * 64 + __builtin_ctzll(active[w]); break; }
            if (P.emptyLine >= 0 && (line < 0 || line > P.emptyLine)) line = P.emptyLine;
            if (line < 0) break;
            const Instr& I = P.ins[line];
            if (R.E + 1 > execLimit) { R.st = EXEC_LIMIT; R.E++; return R; }
            R.E++;
            if (I.ret) { R.out = I.rhs; return R; }
            size_t pos = 0;
            if (!I.lhs.empty()) {
                long long f = findLeft(I.lhs);
                if (f < 0) { fprintf(stderr, "internal error: active line without occurrence\n"); abort(); }
                pos = (size_t)f;
            }
            size_t a = I.lhs.size(), b = I.rhs.size();
            if (n - a + b > lenLimit) { R.st = LEN_LIMIT; return R; }
            size_t lo = pos >= 2 ? pos - 2 : 0;
            scan(lo, pos + a, -1);
            if (a != b) memmove(s + pos + b, s + pos + a, n - pos - a);
            n = n - a + b;
            if (b) memcpy(s + pos, I.rhs.data(), b);
            scan(lo, pos + b, +1);
        }
        R.out.assign((const char*)s, n);
        return R;
    }
};

}  // namespace ab
