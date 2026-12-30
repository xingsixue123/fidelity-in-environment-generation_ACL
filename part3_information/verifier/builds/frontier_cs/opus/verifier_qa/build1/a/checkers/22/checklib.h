// Shared helpers for the checkers: robust streaming tokenizer, number parsing,
// score formulas and the final "POINTS x" line.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <sys/stat.h>

namespace chk {

[[noreturn]] inline void finish(double pts, const char* msg = nullptr) {
    if (!(pts >= 0)) pts = 0;  // also catches NaN
    if (pts > 100) pts = 100;
    if (msg) printf("%s\n", msg);
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    exit(0);
}

[[noreturn]] inline void invalid(const std::string& why) {
    printf("INVALID: %s\n", why.c_str());
    printf("POINTS 0\n");
    fflush(stdout);
    exit(0);
}

// Grader-side failure (bad input / missing reference): no POINTS line, nonzero exit.
[[noreturn]] inline void grader_fail(const std::string& why) {
    fprintf(stderr, "GRADER FAILURE: %s\n", why.c_str());
    printf("GRADER FAILURE: %s\n", why.c_str());
    fflush(stdout);
    exit(3);
}

// Hard output-size limit shared by all checkers (see DECISIONS.md): larger outputs score 0.
const long long MAX_OUTPUT_BYTES = 256LL << 20;

inline void check_output_size(const char* path) {
    struct stat st;
    if (stat(path, &st) == 0 && (long long)st.st_size > MAX_OUTPUT_BYTES)
        invalid("output larger than 256 MiB");
}

inline bool is_ws(int c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
}

// Streaming byte reader with a large buffer.
class ByteReader {
public:
    explicit ByteReader(const char* path) {
        f_ = fopen(path, "rb");
        buf_.resize(1 << 20);
    }
    ~ByteReader() { if (f_) fclose(f_); }
    bool ok() const { return f_ != nullptr; }
    // returns -1 on EOF
    inline int peek() {
        if (pos_ == len_ && !refill()) return -1;
        return (unsigned char)buf_[pos_];
    }
    inline int get() {
        if (pos_ == len_ && !refill()) return -1;
        ++consumed_;
        return (unsigned char)buf_[pos_++];
    }
    unsigned long long consumed() const { return consumed_; }

private:
    bool refill() {
        if (!f_ || eof_) return false;
        len_ = fread(&buf_[0], 1, buf_.size(), f_);
        pos_ = 0;
        if (len_ == 0) { eof_ = true; return false; }
        return true;
    }
    FILE* f_ = nullptr;
    std::vector<char> buf_;
    size_t pos_ = 0, len_ = 0;
    bool eof_ = false;
    unsigned long long consumed_ = 0;
};

// Whitespace-separated tokens. Tokens longer than maxLen are truncated and flagged.
class TokenReader {
public:
    explicit TokenReader(const char* path) : r_(path) {}
    bool ok() const { return r_.ok(); }
    // Reads next token. Returns false at EOF (no token).
    bool next(std::string& tok, size_t maxLen = 64) {
        tok.clear();
        tooLong_ = false;
        int c;
        while ((c = r_.peek()) != -1 && is_ws(c)) r_.get();
        if (c == -1) return false;
        while ((c = r_.peek()) != -1 && !is_ws(c)) {
            if (tok.size() >= maxLen) { tooLong_ = true; break; }  // caller rejects; stop reading
            r_.get();
            tok.push_back((char)c);
        }
        return true;
    }
    bool lastTooLong() const { return tooLong_; }
    // True if only whitespace remains.
    bool onlyWhitespaceLeft() {
        int c;
        while ((c = r_.peek()) != -1 && is_ws(c)) r_.get();
        return c == -1;
    }

private:
    ByteReader r_;
    bool tooLong_ = false;
};

// Strict integer: optional sign followed by 1+ digits, within [lo, hi].
inline bool parse_int(const std::string& s, long long lo, long long hi, long long& out) {
    size_t i = 0;
    bool neg = false;
    if (i < s.size() && (s[i] == '-' || s[i] == '+')) { neg = s[i] == '-'; ++i; }
    if (i == s.size()) return false;
    long long v = 0;
    for (; i < s.size(); ++i) {
        if (s[i] < '0' || s[i] > '9') return false;
        v = v * 10 + (s[i] - '0');
        if (v > (long long)4e18 / 10) {
            // keep going only to validate digits; value is out of any sane range
            for (++i; i < s.size(); ++i) if (s[i] < '0' || s[i] > '9') return false;
            return false;
        }
    }
    if (neg) v = -v;
    if (v < lo || v > hi) return false;
    out = v;
    return true;
}

// Strict real: decimal number with optional sign, fraction and exponent. No inf/nan/hex.
inline bool parse_real(const std::string& s, double& out) {
    size_t i = 0, n = s.size();
    if (n == 0 || n > 400) return false;
    if (s[i] == '+' || s[i] == '-') ++i;
    size_t digits = 0;
    while (i < n && s[i] >= '0' && s[i] <= '9') { ++i; ++digits; }
    if (i < n && s[i] == '.') {
        ++i;
        while (i < n && s[i] >= '0' && s[i] <= '9') { ++i; ++digits; }
    }
    if (digits == 0) return false;
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        ++i;
        if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
        size_t ed = 0;
        while (i < n && s[i] >= '0' && s[i] <= '9') { ++i; ++ed; }
        if (ed == 0) return false;
    }
    if (i != n) return false;
    char* end = nullptr;
    double v = strtod(s.c_str(), &end);
    if (end != s.c_str() + n) return false;
    if (!std::isfinite(v)) return false;
    out = v;
    return true;
}

// Minimising objective with a lower-band function value L (already evaluated at x):
//   x == 0 -> 100 ; L <= 60 -> max(0, L) ; else min(100, 60 + ln(a/x)).
inline double score_min(double x, double a, double Lx) {
    if (x == 0) return 100.0;
    if (Lx <= 60) return Lx < 0 ? 0.0 : Lx;
    double p = 60.0 + std::log(a / x);
    return p > 100 ? 100.0 : p;
}

// Maximising objective: L <= 60 -> max(0, L) ; else min(100, 60 + ln(x/a)).
inline double score_max(double x, double a, double Lx) {
    if (Lx <= 60) return Lx < 0 ? 0.0 : Lx;
    double p = 60.0 + std::log(x / a);
    return p > 100 ? 100.0 : p;
}

}  // namespace chk
