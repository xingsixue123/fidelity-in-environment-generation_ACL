// Shared helpers for all checkers (an identical copy lives in every checkers/<id>/ directory).
//
// - Streaming whitespace-separated token reader (fread-buffered; never loads the whole file).
// - Strict integer tokens: optional '-' then decimal digits; no '+', no leading zeros, no "-0".
// - Strict real tokens: optional sign, digits with at most one '.', optional e/E exponent;
//   must be finite (overflow to infinity rejected). No hex floats, inf, nan.
// - Score output: last line "POINTS <p>" with p = points rounded to 10 decimals
//   (= ratio points/100 rounded to 12 decimals).
#pragma once
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

namespace chk {

// ---------------------------------------------------------------- output
[[noreturn]] inline void finish(double P, const std::string& msg) {
    if (!(P >= 0.0)) P = 0.0;  // also catches NaN
    if (P > 100.0) P = 100.0;
    long long q = std::llround(P * 1e10);  // points * 1e10 == ratio * 1e12
    if (q < 0) q = 0;
    if (q > 1000000000000LL) q = 1000000000000LL;
    std::printf("%s\n", msg.c_str());
    std::printf("RATIO %lld.%012lld\n", q / 1000000000000LL, q % 1000000000000LL);
    std::printf("POINTS %lld.%010lld\n", q / 10000000000LL, q % 10000000000LL);
    std::fflush(stdout);
    std::exit(0);
}

[[noreturn]] inline void reject(const std::string& msg) { finish(0.0, "INVALID: " + msg); }

// Standard "60 at reference, logarithmic above" combination used by all problems:
// if low <= 60 the points are max(0, low); otherwise min(100, 60 + ln(r)).
inline double combine(double low, double r) {
    if (!(low > 60.0)) return low > 0.0 ? low : 0.0;
    if (!(r > 0.0)) return 0.0;
    double p = 60.0 + std::log(r);
    if (p > 100.0) p = 100.0;
    if (p < 60.0) p = 60.0;  // cannot happen when low > 60, guard against rounding
    return p;
}

// ---------------------------------------------------------------- reader
inline bool is_ws(int c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }

class Reader {
   public:
    explicit Reader(const char* path) {
        f_ = std::fopen(path, "rb");
        buf_.resize(1 << 16);
    }
    ~Reader() {
        if (f_) std::fclose(f_);
    }
    bool ok() const { return f_ != nullptr; }

    // 1 = token read into s; 0 = end of file (no token); -1 = token longer than maxlen.
    int token(std::string& s, size_t maxlen) {
        s.clear();
        int c;
        do {
            c = get();
        } while (c != EOF && is_ws(c));
        if (c == EOF) return 0;
        while (c != EOF && !is_ws(c)) {
            if (s.size() >= maxlen) return -1;
            s.push_back(static_cast<char>(c));
            c = get();
        }
        return 1;
    }

    // True iff only whitespace remains until end of file.
    bool only_ws_left() {
        for (;;) {
            if (pos_ == len_) {
                if (!refill()) return true;
            }
            while (pos_ < len_) {
                if (!is_ws(static_cast<unsigned char>(buf_[pos_]))) return false;
                ++pos_;
            }
        }
    }

   private:
    bool refill() {
        if (!f_ || eof_) return false;
        len_ = std::fread(&buf_[0], 1, buf_.size(), f_);
        pos_ = 0;
        if (len_ == 0) {
            eof_ = true;
            return false;
        }
        return true;
    }
    inline int get() {
        if (pos_ == len_ && !refill()) return EOF;
        return static_cast<unsigned char>(buf_[pos_++]);
    }
    FILE* f_ = nullptr;
    std::vector<char> buf_;
    size_t pos_ = 0, len_ = 0;
    bool eof_ = false;
};

// ---------------------------------------------------------------- strict parsing
// Plain decimal integer: optional '-', digits, no leading zeros, no "-0", must fit in int64.
inline bool parse_int(const std::string& s, long long& v) {
    size_t n = s.size(), i = 0;
    bool neg = false;
    if (n == 0) return false;
    if (s[0] == '-') {
        neg = true;
        i = 1;
    }
    if (i >= n) return false;
    if (s[i] == '0') {
        if (neg || n - i > 1) return false;  // "-0", "007"
        v = 0;
        return true;
    }
    unsigned long long acc = 0;
    const unsigned long long lim = neg ? 9223372036854775808ULL : 9223372036854775807ULL;
    for (; i < n; ++i) {
        char ch = s[i];
        if (ch < '0' || ch > '9') return false;
        unsigned d = static_cast<unsigned>(ch - '0');
        if (acc > (lim - d) / 10) return false;  // overflow
        acc = acc * 10 + d;
    }
    if (neg) {
        v = (acc == 9223372036854775808ULL) ? INT64_MIN : -static_cast<long long>(acc);
    } else {
        v = static_cast<long long>(acc);
    }
    return true;
}

// Decimal / exponent real: [+-]? (digits [. digits?] | . digits) ([eE][+-]?digits)?
inline bool parse_real(const std::string& s, double& v) {
    size_t n = s.size(), i = 0;
    if (n == 0) return false;
    if (s[i] == '+' || s[i] == '-') ++i;
    size_t digits = 0;
    bool dot = false;
    while (i < n) {
        char ch = s[i];
        if (ch >= '0' && ch <= '9') {
            ++digits;
        } else if (ch == '.' && !dot) {
            dot = true;
        } else {
            break;
        }
        ++i;
    }
    if (digits == 0) return false;
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        ++i;
        if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
        size_t ed = 0;
        while (i < n && s[i] >= '0' && s[i] <= '9') {
            ++i;
            ++ed;
        }
        if (ed == 0) return false;
    }
    if (i != n) return false;
    errno = 0;
    char* end = nullptr;
    double x = std::strtod(s.c_str(), &end);
    if (end != s.c_str() + n) return false;
    if (!std::isfinite(x)) return false;
    v = x;
    return true;
}

// ---------------------------------------------------------------- output-reading convenience
// Max token lengths: integers that are valid anywhere have <= 20 chars; reals may carry
// leading zeros, so allow long tokens but cap at 1 MiB to bound memory.
constexpr size_t MAX_INT_TOKEN = 32;
constexpr size_t MAX_REAL_TOKEN = 1 << 20;

class Output {
   public:
    explicit Output(const char* path) : r_(path) {}
    bool ok() const { return r_.ok(); }

    // Reads the next token as a strict integer; rejects (score 0) on EOF or format error.
    long long next_int(const char* what) {
        int st = r_.token(tok_, MAX_INT_TOKEN);
        if (st == 0) reject(std::string("unexpected end of output while reading ") + what);
        if (st < 0) reject(std::string("integer token too long for ") + what);
        long long v;
        if (!parse_int(tok_, v)) reject(std::string("bad integer token for ") + what + ": '" + shorten(tok_) + "'");
        return v;
    }
    long long next_int_in(const char* what, long long lo, long long hi) {
        long long v = next_int(what);
        if (v < lo || v > hi)
            reject(std::string(what) + " out of range: " + std::to_string(v) + " not in [" + std::to_string(lo) + ", " +
                   std::to_string(hi) + "]");
        return v;
    }
    double next_real(const char* what) {
        int st = r_.token(tok_, MAX_REAL_TOKEN);
        if (st == 0) reject(std::string("unexpected end of output while reading ") + what);
        if (st < 0) reject(std::string("real token too long for ") + what);
        double v;
        if (!parse_real(tok_, v)) reject(std::string("bad real token for ") + what + ": '" + shorten(tok_) + "'");
        return v;
    }
    // Raw token (for words such as Yes/No). Rejects on EOF.
    const std::string& next_word(const char* what, size_t maxlen = 64) {
        int st = r_.token(tok_, maxlen);
        if (st == 0) reject(std::string("unexpected end of output while reading ") + what);
        if (st < 0) reject(std::string("token too long for ") + what);
        return tok_;
    }
    void expect_end() {
        if (!r_.only_ws_left()) reject("extra non-whitespace content after the answer");
    }
    static std::string shorten(const std::string& s) {
        std::string t = s.size() > 40 ? s.substr(0, 40) + "..." : s;
        for (char& c : t)
            if (static_cast<unsigned char>(c) < 32 || static_cast<unsigned char>(c) > 126) c = '?';
        return t;
    }

   private:
    Reader r_;
    std::string tok_;
};

// ---------------------------------------------------------------- input helpers
// Reads all whitespace-separated tokens of a (trusted) input file as int64 values.
inline bool read_input_ints(const char* path, std::vector<long long>& out) {
    Reader r(path);
    if (!r.ok()) return false;
    std::string t;
    out.clear();
    for (;;) {
        int st = r.token(t, 64);
        if (st == 0) break;
        if (st < 0) return false;
        char* end = nullptr;
        errno = 0;
        long long v = std::strtoll(t.c_str(), &end, 10);
        if (*end != '\0' || errno) return false;
        out.push_back(v);
    }
    return true;
}

// FNV-1a over the input's tokens (each followed by one space): whitespace-insensitive identity.
inline uint64_t input_fingerprint(const char* path) {
    Reader r(path);
    uint64_t h = 1469598103934665603ULL;
    if (!r.ok()) return 0;
    std::string t;
    for (;;) {
        int st = r.token(t, 1 << 22);
        if (st <= 0) break;
        for (unsigned char c : t) {
            h ^= c;
            h *= 1099511628211ULL;
        }
        h ^= static_cast<unsigned char>(' ');
        h *= 1099511628211ULL;
    }
    return h;
}

inline std::string hex64(uint64_t h) {
    char b[32];
    std::snprintf(b, sizeof b, "%016llx", static_cast<unsigned long long>(h));
    return b;
}

// Reference file: whitespace-separated "key value" pairs. Returns the value for key, or "".
inline std::string ref_lookup(const char* path, const std::string& key) {
    Reader r(path);
    if (!r.ok()) return "";
    std::string t, prev;
    for (;;) {
        int st = r.token(t, 256);
        if (st <= 0) break;
        if (prev == key) return t;
        prev = t;
    }
    return "";
}

}  // namespace chk
