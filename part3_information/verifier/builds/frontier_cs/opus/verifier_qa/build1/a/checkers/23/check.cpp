// Checker for problem 23 (A=B substring program).
// The contestant output is an A=B program. From the test's Tid (family = Tid % 100,
// seed = Tid / 100) the checker regenerates the input strings "sSt", runs the program on each,
// and requires output "1" iff t is a substring of s, within 2*max(2L^2,50) executions and with the
// string never longer than 2*(2L+10). Any failing string -> the file scores 0; otherwise the file
// score is the mean of the per-string scores.
//
// Program syntax (owner clarification): every line (after removing one trailing '\r') must be a
// valid instruction; a single terminating newline is tolerated; blank lines/spaces are invalid.
#include "checklib.h"
#include <algorithm>
#include <cstdint>
#include "gen23.h"
using namespace chk;

struct Instr {
    std::string lhs, rhs;
    bool ret;
};

static int CODE[256];

static bool valid_part(const std::string& s) {
    if (s.size() > 3) return false;
    for (unsigned char c : s)
        if (!CODE[c]) return false;
    return true;
}

// ---------------- interpreter ----------------
// Incremental: counts of every substring of length 1..3 whose characters all occur in some
// left-hand side (alphabet compressed to those characters), plus a bitset of instructions whose
// left side currently occurs. The first applicable instruction is the lowest set bit.
static inline uint64_t zero_bytes(uint64_t v) {  // exact: 0x80 in every byte of v that is zero
    const uint64_t m = 0x7F7F7F7F7F7F7F7FULL;
    uint64_t t = (v & m) + m;
    return ~(t | v | m);
}

struct Interp {
    std::vector<Instr> prog;
    int firstEmpty = -1;  // index of first instruction with empty lhs
    int K = 1;            // compressed alphabet size + 1 (code 0 = char in no lhs)
    int cc[256];
    std::vector<int16_t> first1, first2, first3;
    std::vector<int32_t> cnt1, cnt2, cnt3;
    bool use2 = false, use3 = false;
    uint64_t bits[16];
    int nwords = 16;
    std::vector<char> buf;
    int len = 0;

    void init() {
        for (int c = 0; c < 256; ++c) cc[c] = 0;
        for (auto& in : prog)
            for (unsigned char c : in.lhs)
                if (!cc[c]) cc[c] = K++;
        first1.assign(K, -1);
        first2.assign(K * K, -1);
        first3.assign(K * K * K, -1);
        cnt1.assign(K, 0);
        cnt2.assign(K * K, 0);
        cnt3.assign(K * K * K, 0);
        for (int i = 0; i < (int)prog.size(); ++i) {
            const std::string& l = prog[i].lhs;
            if (l.empty()) {
                if (firstEmpty < 0) firstEmpty = i;
                continue;
            }
            int16_t* slot;
            int a = cc[(unsigned char)l[0]];
            if (l.size() == 1) slot = &first1[a];
            else if (l.size() == 2) { slot = &first2[a * K + cc[(unsigned char)l[1]]]; use2 = true; }
            else { slot = &first3[(a * K + cc[(unsigned char)l[1]]) * K + cc[(unsigned char)l[2]]]; use3 = true; }
            if (*slot < 0) *slot = (int16_t)i;
        }
        if (use3) use2 = true;
        for (int w = 0; w < 16; ++w) bits[w] = 0;
        nwords = std::max(1, ((int)prog.size() + 63) / 64);
        if (firstEmpty >= 0) bits[firstEmpty >> 6] |= 1ULL << (firstEmpty & 63);
        buf.assign(16384, 0);
    }
    inline void setbit(int i) { bits[i >> 6] |= 1ULL << (i & 63); }
    inline void clrbit(int i) { bits[i >> 6] &= ~(1ULL << (i & 63)); }
    // add (+1) or remove (-1) all substrings of length 1..3 fully inside [a, b)
    template <bool ADD>
    inline void range(int a, int b) {
        const unsigned char* s = (const unsigned char*)buf.data();
        for (int i = a; i < b; ++i) {
            int c0 = cc[s[i]];
            if (!c0) continue;
            {
                int32_t& c = cnt1[c0];
                int16_t f = first1[c0];
                if (ADD) { if (c++ == 0 && f >= 0) setbit(f); }
                else { if (--c == 0 && f >= 0) clrbit(f); }
            }
            if (!use2 || i + 1 >= b) continue;
            int c1 = cc[s[i + 1]];
            if (!c1) continue;
            int k2 = c0 * K + c1;
            {
                int32_t& c = cnt2[k2];
                int16_t f = first2[k2];
                if (ADD) { if (c++ == 0 && f >= 0) setbit(f); }
                else { if (--c == 0 && f >= 0) clrbit(f); }
            }
            if (!use3 || i + 2 >= b) continue;
            int c2 = cc[s[i + 2]];
            if (!c2) continue;
            int k3 = k2 * K + c2;
            {
                int32_t& c = cnt3[k3];
                int16_t f = first3[k3];
                if (ADD) { if (c++ == 0 && f >= 0) setbit(f); }
                else { if (--c == 0 && f >= 0) clrbit(f); }
            }
        }
    }
    inline int firstActive() const {
        for (int w = 0; w < nwords; ++w)
            if (bits[w]) return (w << 6) + __builtin_ctzll(bits[w]);
        return -1;
    }
    // leftmost occurrence of p (known to occur)
    inline int find(const std::string& p) const {
        const char* s = buf.data();
        int m = (int)p.size();
        if (m == 0) return 0;
        int last = len - m;  // last valid start
#if defined(__BYTE_ORDER__) && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
        if (m == 1) {
            const void* q = memchr(s, p[0], (size_t)len);
            return q ? (int)((const char*)q - s) : -1;
        }
        const uint64_t ONE = 0x0101010101010101ULL;
        uint64_t B0 = ONE * (unsigned char)p[0], B1 = ONE * (unsigned char)p[1];
        uint64_t B2 = m == 3 ? ONE * (unsigned char)p[2] : 0;
        for (int i = 0; i <= last; i += 8) {
            uint64_t w0, w1, z;
            memcpy(&w0, s + i, 8);
            memcpy(&w1, s + i + 1, 8);
            z = zero_bytes(w0 ^ B0) & zero_bytes(w1 ^ B1);
            if (m == 3 && z) {
                uint64_t w2;
                memcpy(&w2, s + i + 2, 8);
                z &= zero_bytes(w2 ^ B2);
            }
            if (z) {
                int pos = i + (__builtin_ctzll(z) >> 3);
                return pos <= last ? pos : -1;
            }
        }
        return -1;
#else
        for (int i = 0; i <= last; ++i)
            if (s[i] == p[0] && (m < 2 || s[i + 1] == p[1]) && (m < 3 || s[i + 2] == p[2])) return i;
        return -1;
#endif
    }
    // Runs on input str. Returns 0 ok (E, out filled), 1 = too many executions, 2 = too long.
    int run(const std::string& str, long long maxExec, int maxLen, long long& E, std::string& out) {
        len = (int)str.size();
        memcpy(buf.data(), str.data(), str.size());
        range<true>(0, len);
        E = 0;
        int status = 0;
        for (;;) {
            int idx = firstActive();
            if (idx < 0) { out.assign(buf.data(), len); break; }
            if (++E > maxExec) { status = 1; break; }
            const Instr& in = prog[idx];
            if (in.ret) { out = in.rhs; break; }
            int p = find(in.lhs);
            int m = (int)in.lhs.size(), r = (int)in.rhs.size();
            int a = std::max(0, p - 2);
            range<false>(a, std::min(len, p + m + 2));
            if (r != m) memmove(buf.data() + p + r, buf.data() + p + m, (size_t)(len - p - m));
            memcpy(buf.data() + p, in.rhs.data(), (size_t)r);
            len += r - m;
            range<true>(a, std::min(len, p + r + 2));
            if (len > maxLen) { status = 2; break; }
        }
        range<false>(0, len);  // restore all counts to zero
        return status;
    }
};

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_fail("cannot open input");
    long long tid;
    if (fscanf(fin, "%lld", &tid) != 1 || tid < 0) grader_fail("bad input");
    fclose(fin);

    int code = 1;
    for (int c = 'a'; c <= 'z'; ++c) CODE[c] = code++;
    for (int c = 'A'; c <= 'Z'; ++c) CODE[c] = code++;
    for (int c = '0'; c <= '9'; ++c) CODE[c] = code++;

    // ---- read and parse the program
    FILE* fo = fopen(argv[2], "rb");
    if (!fo) invalid("cannot open output");
    const size_t CAP = 1 << 20;
    std::string data;
    {
        std::vector<char> tmp(CAP + 1);
        size_t got = fread(tmp.data(), 1, CAP + 1, fo);
        fclose(fo);
        if (got > CAP) invalid("output too large to be a program of <= 1000 instructions");
        data.assign(tmp.data(), got);
    }
    std::vector<std::string> lines;
    {
        size_t st = 0;
        while (st < data.size()) {
            size_t nl = data.find('\n', st);
            if (nl == std::string::npos) { lines.push_back(data.substr(st)); st = data.size(); break; }
            lines.push_back(data.substr(st, nl - st));
            st = nl + 1;
            if (lines.size() > 1001) break;
        }
    }
    if (lines.size() > 1000) invalid("more than 1000 instructions");
    Interp I;
    for (size_t i = 0; i < lines.size(); ++i) {
        std::string ln = lines[i];
        if (!ln.empty() && ln.back() == '\r') ln.pop_back();
        std::string where = "line " + std::to_string(i + 1) + ": ";
        size_t eq = ln.find('=');
        if (eq == std::string::npos || ln.find('=', eq + 1) != std::string::npos)
            invalid(where + "must contain exactly one '='");
        Instr in;
        in.lhs = ln.substr(0, eq);
        std::string right = ln.substr(eq + 1);
        in.ret = false;
        if (right.compare(0, 8, "(return)") == 0) { in.ret = true; right = right.substr(8); }
        in.rhs = right;
        if (!valid_part(in.lhs)) invalid(where + "left side must be at most 3 characters from [a-zA-Z0-9]");
        if (!valid_part(in.rhs)) invalid(where + "right side must be at most 3 characters from [a-zA-Z0-9] (optionally after (return))");
        I.prog.push_back(in);
    }
    I.init();

    // ---- generate the test strings and run
    std::vector<std::pair<std::string, std::string>> cases;
    if (!gen23::generate(tid, cases)) grader_fail("unknown test family for Tid " + std::to_string(tid));

    double sum = 0;
    long long totalE = 0;
    std::string out, str;
    for (size_t ci = 0; ci < cases.size(); ++ci) {
        const std::string& s = cases[ci].first;
        const std::string& t = cases[ci].second;
        str = s + "S" + t;
        long long L = (long long)str.size();
        long long C = std::max(2 * L * L, 50LL);
        int maxLen = (int)(2 * (2 * L + 10));
        long long E;
        int st = I.run(str, 2 * C, maxLen, E, out);
        std::string expect = s.find(t) != std::string::npos ? "1" : "0";
        if (st == 1) invalid("string #" + std::to_string(ci + 1) + " (" + str + "): more than " + std::to_string(2 * C) + " executions");
        if (st == 2) invalid("string #" + std::to_string(ci + 1) + " (" + str + "): string longer than " + std::to_string(maxLen));
        if (out != expect)
            invalid("string #" + std::to_string(ci + 1) + " (" + str + "): output '" + out.substr(0, 50) + "', expected " + expect);
        totalE += E;
        double x = (double)E;
        double Lx = 60.0 * std::max(0.0, (2.0 * C - x) / (double)C);
        sum += score_min(x, (double)C, Lx);
    }
    char msg[160];
    snprintf(msg, sizeof msg, "OK family=%lld strings=%zu instructions=%zu total_executions=%lld",
             tid % 100, cases.size(), I.prog.size(), totalE);
    finish(sum / (double)cases.size(), msg);
}
