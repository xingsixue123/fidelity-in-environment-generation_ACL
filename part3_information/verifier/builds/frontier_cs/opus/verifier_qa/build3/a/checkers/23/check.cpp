// Checker for problem 23 (A=B: substring test).
// usage: check <input (Tid)> <contestant output (A=B program)> <reference (unused)>
//
// The test strings "sSt" are regenerated deterministically from Tid (family = Tid mod 100,
// seed = Tid div 100), following the families described by the environment owner (DECISIONS.md).
// The file scores 0 if any string fails (wrong output, more than 2*max(2L^2,50) executions, or the
// working string longer than 2*(2L+10)); otherwise it is the mean of the per-string points.
#include <bits/stdc++.h>
#include <emmintrin.h>
#include "common.h"
using namespace chk;

// ------------------------------------------------------------------ test generation
struct Case {
    std::string s, t;
};

static std::string rand_str(std::mt19937_64& rng, int len) {
    std::string r(len, 'a');
    for (auto& ch : r) ch = (char)('a' + rng() % 3);
    return r;
}

static bool exhaustive_strings_built = false;
static std::vector<std::string> ex_strs;
static void build_exhaustive() {
    if (exhaustive_strings_built) return;
    exhaustive_strings_built = true;
    for (int len = 1; len <= 6; len++) {
        int total = 1;
        for (int i = 0; i < len; i++) total *= 3;
        for (int code = 0; code < total; code++) {
            std::string w(len, 'a');
            int c = code;
            for (int i = len - 1; i >= 0; i--) {
                w[i] = (char)('a' + c % 3);
                c /= 3;
            }
            ex_strs.push_back(w);
        }
    }
}

// Calls f(s, t) for every generated pair, in order; stops early when f returns false.
template <class F>
static void generate(long long tid, F&& f) {
    int fam = (int)(tid % 100);
    unsigned long long seed = (unsigned long long)(tid / 100);
    std::mt19937_64 rng(seed * 1000003ULL + 12345ULL);
    auto random_slice_family = [&]() {
        for (int it = 0; it < 100; it++) {
            std::string s = rand_str(rng, 10);
            int len = 1 + (int)(rng() % 10);
            int st = (int)(rng() % (10 - len + 1));
            std::string t = s.substr(st, len);
            if (rng() % 10 < 6) {  // mutate 60% of the time
                int p = (int)(rng() % t.size());
                char old = t[p];
                char nc = (char)('a' + (old - 'a' + 1 + rng() % 2) % 3);
                t[p] = nc;
            }
            if (!f(s, t)) return;
        }
    };
    if (fam == 1 || fam == 0) {
        const char* hp[4][2] = {{"abc", "b"}, {"a", "ab"}, {"cabcab", "bca"}, {"aabaa", "aaa"}};
        for (auto& p : hp)
            if (!f(std::string(p[0]), std::string(p[1]))) return;
    } else if (fam == 2) {
        random_slice_family();
    } else if (fam == 3 || fam == 4) {
        std::string w = rand_str(rng, 10);
        for (int i = 1; i <= 10; i++)
            for (int j = 1; j <= 10; j++) {
                std::string s, t;
                if (fam == 3) { s = w.substr(10 - i); t = w.substr(10 - j); }
                else { s = w.substr(0, i); t = w.substr(0, j); }
                if (!f(s, t)) return;
            }
    } else if (fam == 5) {
        if (!f(std::string(99, 'c') + "a", std::string(9, 'c') + "b")) return;
        if (!f(std::string(89, 'c') + "a", std::string(9, 'c') + "a")) return;
    } else if (fam == 6) {
        if (!f(std::string(599, 'c') + "a", std::string(99, 'c') + "b")) return;
        std::string s = rand_str(rng, 500);
        if (!f(s, s.substr(125, 250))) return;
    } else if (fam >= 7 && fam <= 16) {
        build_exhaustive();
        long long N = (long long)ex_strs.size();
        long long P = N * N;
        int b = fam - 7;
        long long lo = P * b / 10, hi = P * (b + 1) / 10;
        for (long long idx = lo; idx < hi; idx++) {
            if (!f(ex_strs[idx / N], ex_strs[idx % N])) return;
        }
    } else {
        random_slice_family();  // families not used by the official tests
    }
}

// ------------------------------------------------------------------ A=B program
struct Instr {
    std::string lhs, rhs;
    bool ret;
};

static int char_code(char c) {
    if (c >= 'a' && c <= 'z') return 1 + (c - 'a');
    if (c >= 'A' && c <= 'Z') return 27 + (c - 'A');
    if (c >= '0' && c <= '9') return 53 + (c - '0');
    return 0;
}
static bool allowed_plain(char c) { return char_code(c) != 0; }

static const int CODES = 63 * 63 * 63;

struct Machine {
    std::vector<Instr> prog;
    std::vector<int> firstLine;      // code -> first line index having that lhs (or -1)
    std::vector<int> lineCode;       // line -> code of lhs
    std::vector<int> cnt;            // code -> number of occurrences in current string (only relevant codes)
    std::vector<char> relevant;      // code is the lhs of some effective line
    int emptyLine = -1;              // first line with empty lhs
    int words = 0;
    std::vector<uint64_t> active;    // bitset over lines
    // current string
    std::vector<unsigned char> buf;  // character codes
    int len = 0;

    void load(const std::vector<Instr>& p) {
        prog = p;
        firstLine.assign(CODES, -1);
        relevant.assign(CODES, 0);
        cnt.assign(CODES, 0);
        lineCode.assign(p.size(), 0);
        for (size_t i = 0; i < p.size(); i++) {
            int c = 0;
            for (char ch : p[i].lhs) c = c * 63 + char_code(ch);
            lineCode[i] = c;
            if (p[i].lhs.empty()) {
                if (emptyLine < 0) emptyLine = (int)i;
            } else if (firstLine[c] < 0) {
                firstLine[c] = (int)i;
                relevant[c] = 1;
            }
        }
        words = (int)(p.size() + 64) / 64;
        active.assign(words, 0);
    }
    inline void inc(int code) {
        if (!relevant[code]) return;
        if (cnt[code]++ == 0) {
            int l = firstLine[code];
            active[l >> 6] |= (1ULL << (l & 63));
        }
    }
    inline void dec(int code) {
        if (!relevant[code]) return;
        if (--cnt[code] == 0) {
            int l = firstLine[code];
            active[l >> 6] &= ~(1ULL << (l & 63));
        }
    }
    inline int wcode(int q, int k) const {
        int c = 0;
        for (int i = 0; i < k; i++) c = c * 63 + buf[q + i];
        return c;
    }
    // windows of length k starting at q in [qlo, qhi] (clipped)
    inline void range_update(int qlo, int qhi, bool add) {
        for (int k = 1; k <= 3; k++) {
            int lo = std::max(0, qlo - k + 1), hi = std::min(len - k, qhi);
            for (int q = lo; q <= hi; q++) {
                int c = wcode(q, k);
                if (add) inc(c);
                else dec(c);
            }
        }
    }
    void clear_all() {
        // remove every window of the current string
        for (int k = 1; k <= 3; k++)
            for (int q = 0; q + k <= len; q++) {
                int c = wcode(q, k);
                if (relevant[c]) cnt[c] = 0;
            }
        std::fill(active.begin(), active.end(), 0ULL);
    }
    inline int first_active() const {
        for (int w = 0; w < words; w++)
            if (active[w]) return (w << 6) + __builtin_ctzll(active[w]);
        return -1;
    }
    // Leftmost occurrence of pattern (codes) of length k in 1..3 (SSE2, 16 start positions per step).
    // buf has >= 32 bytes of slack after the maximal length, so the unaligned loads stay in bounds;
    // matches starting beyond len-k are discarded.
    inline int find(const unsigned char* pat, int k) const {
        const unsigned char* base = buf.data();
        int lim = len - k;
        if (lim < 0) return -1;
        const __m128i v0 = _mm_set1_epi8((char)pat[0]);
        const __m128i v1 = _mm_set1_epi8((char)(k > 1 ? pat[1] : 0));
        const __m128i v2 = _mm_set1_epi8((char)(k > 2 ? pat[2] : 0));
        for (int q = 0; q <= lim; q += 16) {
            __m128i m = _mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(base + q)), v0);
            if (k > 1) m = _mm_and_si128(m, _mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(base + q + 1)), v1));
            if (k > 2) m = _mm_and_si128(m, _mm_cmpeq_epi8(_mm_loadu_si128((const __m128i*)(base + q + 2)), v2));
            unsigned bits = (unsigned)_mm_movemask_epi8(m);
            if (bits) {
                int pos = q + __builtin_ctz(bits);
                return pos <= lim ? pos : -1;
            }
        }
        return -1;
    }

    // Runs the program on input string; returns: 1 ok, 0 fail. Sets result + executions.
    int run(const std::string& input, long long maxExec, int maxLen, std::string& result, long long& execs, std::string& why) {
        len = (int)input.size();
        if ((int)buf.size() < maxLen + 64) buf.assign(maxLen + 64, 0);
        for (int i = 0; i < len; i++) buf[i] = (unsigned char)char_code(input[i]);
        std::fill(active.begin(), active.end(), 0ULL);
        if (emptyLine >= 0) active[emptyLine >> 6] |= (1ULL << (emptyLine & 63));
        range_update(0, len - 1, true);
        execs = 0;
        std::vector<std::vector<unsigned char>> lhsCodes;  // not used; patterns computed on the fly
        while (true) {
            int l = first_active();
            if (l < 0) break;  // no executable line: program ends
            if (execs >= maxExec) {
                why = "more than " + std::to_string(maxExec) + " instruction executions";
                clear_all();
                return 0;
            }
            execs++;
            const Instr& ins = prog[l];
            if (ins.ret) {
                clear_all();
                result = ins.rhs;
                return 1;
            }
            int k1 = (int)ins.lhs.size(), k2 = (int)ins.rhs.size();
            int p = 0;
            if (k1 > 0) {
                unsigned char pat[3];
                for (int i = 0; i < k1; i++) pat[i] = (unsigned char)char_code(ins.lhs[i]);
                p = find(pat, k1);
                if (p < 0) {  // cannot happen (bitset says it occurs)
                    clear_all();
                    grader_fail("internal error: active pattern not found");
                }
            }
            int newLen = len - k1 + k2;
            if (newLen > maxLen) {
                why = "string length exceeds " + std::to_string(maxLen);
                clear_all();
                return 0;
            }
            range_update(p, p + k1 - 1, false);
            if (k1 != k2) memmove(buf.data() + p + k2, buf.data() + p + k1, (size_t)(len - p - k1));
            for (int i = 0; i < k2; i++) buf[p + i] = (unsigned char)char_code(ins.rhs[i]);
            len = newLen;
            range_update(p, p + k2 - 1, true);
        }
        // program ended without return
        result.clear();
        static const char* back = "?abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
        if (len <= 16)
            for (int i = 0; i < len; i++) result.push_back(back[buf[i]]);
        else
            result = "<long string>";
        clear_all();
        return 1;
    }
};

static double string_points(long long E, long long C) {
    if (E == 0) return 100.0;
    double x = (double)E, c = (double)C;
    double L = 60.0 * std::max(0.0, (2.0 * c - x) / c);
    if (L <= 60.0) return L;
    return log_band(c / x);
}

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    FILE* fi = fopen(argv[1], "r");
    if (!fi) grader_fail("cannot open input");
    long long tid;
    if (fscanf(fi, "%lld", &tid) != 1 || tid < 0) grader_fail("bad input: Tid");
    fclose(fi);

    // ---- parse program
    std::vector<Instr> prog;
    {
        FILE* fo = fopen(argv[2], "rb");
        if (!fo) invalid("cannot open contestant output");
        std::string data;
        const size_t CAP = 1 << 20;  // a valid program has at most 1000 lines of <= 17 bytes
        data.resize(CAP + 1);
        size_t got = fread(&data[0], 1, CAP + 1, fo);
        fclose(fo);
        if (got > CAP) invalid("output too large to be a program of at most 1000 instructions");
        data.resize(got);
        std::vector<std::string> lines;
        size_t start = 0;
        while (start < data.size()) {
            size_t nl = data.find('\n', start);
            if (nl == std::string::npos) {
                lines.push_back(data.substr(start));
                break;
            }
            lines.push_back(data.substr(start, nl - start));
            start = nl + 1;
        }
        if (lines.size() > 1000) invalid("more than 1000 instructions");
        for (size_t i = 0; i < lines.size(); i++) {
            std::string ln = lines[i];
            if (!ln.empty() && ln.back() == '\r') ln.pop_back();
            std::string where = "line " + std::to_string(i + 1) + ": ";
            size_t eq = ln.find('=');
            if (eq == std::string::npos) invalid(where + "no '=' (blank or malformed line)");
            if (ln.find('=', eq + 1) != std::string::npos) invalid(where + "more than one '='");
            Instr ins;
            ins.lhs = ln.substr(0, eq);
            std::string rhs = ln.substr(eq + 1);
            ins.ret = false;
            if (rhs.compare(0, 8, "(return)") == 0) {
                ins.ret = true;
                rhs = rhs.substr(8);
            }
            ins.rhs = rhs;
            for (char c : ins.lhs)
                if (!allowed_plain(c)) invalid(where + "illegal character in string1");
            for (char c : ins.rhs)
                if (!allowed_plain(c)) invalid(where + "illegal character in string2");
            if (ins.lhs.size() > 3) invalid(where + "string1 longer than 3");
            if (ins.rhs.size() > 3) invalid(where + "string2 longer than 3");
            prog.push_back(ins);
        }
    }

    Machine M;
    M.load(prog);
    double sum = 0;
    long long count = 0, ones = 0, totalExec = 0;
    const bool dump = getenv("CHECK23_DUMP") != nullptr;  // debugging aid: per-string trace on stderr
    long long maxL = 0;
    bool failed = false;
    std::string failmsg;
    generate(tid, [&](const std::string& s, const std::string& t) -> bool {
        std::string input = s + "S" + t;
        long long L = (long long)input.size();
        maxL = std::max(maxL, L);
        long long C = std::max(2 * L * L, 50LL);
        long long maxExec = 2 * C;
        int maxLen = (int)(2 * (2 * L + 10));
        bool ans = (s.find(t) != std::string::npos);
        ones += ans;
        std::string result, why;
        long long E = 0;
        int ok = M.run(input, maxExec, maxLen, result, E, why);
        if (!ok) {
            failed = true;
            failmsg = "string #" + std::to_string(count + 1) + " (s=" + (s.size() > 20 ? s.substr(0, 20) + "..." : s) +
                      ", t=" + (t.size() > 20 ? t.substr(0, 20) + "..." : t) + "): " + why;
            return false;
        }
        std::string want = ans ? "1" : "0";
        if (result != want) {
            failed = true;
            failmsg = "string #" + std::to_string(count + 1) + " (s=" + (s.size() > 20 ? s.substr(0, 20) + "..." : s) +
                      ", t=" + (t.size() > 20 ? t.substr(0, 20) + "..." : t) + "): output '" + result + "', expected '" +
                      want + "'";
            return false;
        }
        sum += string_points(E, C);
        totalExec += E;
        if (dump) fprintf(stderr, "%s %s %lld\n", s.c_str(), t.c_str(), E);
        count++;
        return true;
    });
    if (failed) invalid(failmsg);
    if (count == 0) grader_fail("no test strings generated");
    char msg[300];
    snprintf(msg, sizeof msg, "OK: family=%lld strings=%lld (answer 1: %lld) max L=%lld executions=%lld mean points=%.4f",
             tid % 100, count, ones, maxL, totalExec, sum / count);
    finish(sum / count, msg);
}
