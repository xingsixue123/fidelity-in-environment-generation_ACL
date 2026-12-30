// Shared helpers for the checkers (copied verbatim into every checkers/<id>/ directory).
// - verdict printing (last stdout line is always "POINTS <x>" unless the grader itself fails)
// - a streaming, size-capped whitespace tokenizer with strict integer / real parsing
#pragma once
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

namespace chk {

inline double clamp_points(double p) {
    if (!(p == p)) return 0.0;  // NaN
    if (p < 0) return 0.0;
    if (p > 100) return 100.0;
    return p;
}

// Prints an (optional) message and the final POINTS line, then exits with status 0.
[[noreturn]] inline void finish(double pts, const std::string& msg) {
    pts = clamp_points(pts);
    if (!msg.empty()) printf("%s\n", msg.c_str());
    printf("POINTS %.6f\n", pts);
    fflush(stdout);
    exit(0);
}

[[noreturn]] inline void invalid(const std::string& why) { finish(0.0, "INVALID: " + why); }

// The grader's own data is missing/broken: this is not the contestant's fault.
// No POINTS line is printed and the exit status is non-zero.
[[noreturn]] inline void grader_fail(const std::string& why) {
    fprintf(stderr, "GRADER FAILURE: %s\n", why.c_str());
    printf("GRADER FAILURE: %s\n", why.c_str());
    fflush(stdout);
    exit(3);
}

inline bool is_ws(int c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }

// Strict integer: optional sign, at least one digit, nothing else; must fit in int64.
inline bool parse_int(const char* s, size_t len, long long& out) {
    size_t i = 0;
    bool neg = false;
    if (i < len && (s[i] == '+' || s[i] == '-')) { neg = (s[i] == '-'); i++; }
    if (i >= len) return false;
    unsigned long long v = 0;
    const unsigned long long LIM = 9223372036854775807ULL;
    for (; i < len; i++) {
        if (s[i] < '0' || s[i] > '9') return false;
        unsigned d = (unsigned)(s[i] - '0');
        if (v > (LIM - d) / 10) return false;  // overflow
        v = v * 10 + d;
    }
    out = neg ? -(long long)v : (long long)v;
    return true;
}

// Strict decimal real: [+-]? (digits [. digits*] | . digits) ([eE] [+-]? digits)? ; must be finite.
inline bool parse_real(const char* s, size_t len, double& out) {
    if (len == 0 || len > 4096) return false;
    size_t i = 0;
    if (s[i] == '+' || s[i] == '-') i++;
    size_t intd = 0, fracd = 0;
    while (i < len && s[i] >= '0' && s[i] <= '9') { i++; intd++; }
    if (i < len && s[i] == '.') {
        i++;
        while (i < len && s[i] >= '0' && s[i] <= '9') { i++; fracd++; }
    }
    if (intd + fracd == 0) return false;
    if (i < len && (s[i] == 'e' || s[i] == 'E')) {
        i++;
        if (i < len && (s[i] == '+' || s[i] == '-')) i++;
        size_t ed = 0;
        while (i < len && s[i] >= '0' && s[i] <= '9') { i++; ed++; }
        if (ed == 0) return false;
    }
    if (i != len) return false;
    std::string tmp(s, len);
    errno = 0;
    char* end = nullptr;
    double v = strtod(tmp.c_str(), &end);
    if (end != tmp.c_str() + len) return false;
    if (!std::isfinite(v)) return false;
    out = v;
    return true;
}

// Streaming reader over a file with a hard byte cap (to survive huge/adversarial outputs).
class Reader {
   public:
    static const size_t BUF = 1 << 20;
    explicit Reader(const char* path, unsigned long long cap_bytes = (1ULL << 30)) : cap_(cap_bytes) {
        f_ = fopen(path, "rb");
        buf_ = (char*)malloc(BUF);
    }
    ~Reader() {
        if (f_) fclose(f_);
        free(buf_);
    }
    bool opened() const { return f_ != nullptr; }
    bool too_large() const { return too_large_; }

    // -1 at EOF (or when the byte cap is exceeded; then too_large() is true)
    inline int peekc() {
        if (pos_ < len_) return (unsigned char)buf_[pos_];
        if (!refill()) return -1;
        return (unsigned char)buf_[pos_];
    }
    inline int getc() {
        if (pos_ < len_) return (unsigned char)buf_[pos_++];
        if (!refill()) return -1;
        return (unsigned char)buf_[pos_++];
    }

    // Reads the next whitespace-separated token into tok (at most maxlen chars kept;
    // if the token is longer, *overlong is set and the rest of the token is skipped).
    // Returns false if there is no further token.
    bool token(std::string& tok, size_t maxlen = 64, bool* overlong = nullptr) {
        tok.clear();
        int c;
        while ((c = getc()) != -1 && is_ws(c)) {}
        if (c == -1) return false;
        bool ol = false;
        do {
            if (tok.size() < maxlen) tok.push_back((char)c);
            else ol = true;
            c = peekc();
            if (c == -1 || is_ws(c)) break;
            pos_++;
        } while (true);
        if (overlong) *overlong = ol;
        if (ol && !overlong) tok += "#";  // poison so that number parsing fails
        return true;
    }

    // Returns true if only whitespace remains.
    bool only_ws_left() {
        int c;
        while ((c = getc()) != -1) {
            if (!is_ws(c)) return false;
        }
        return !too_large_;
    }

    // Reads one line (without '\n'); keeps at most maxlen chars, sets *overlong if longer.
    // Returns false at EOF when nothing was read.
    bool line(std::string& out, size_t maxlen, bool* overlong) {
        out.clear();
        bool ol = false, any = false;
        int c;
        while ((c = getc()) != -1) {
            any = true;
            if (c == '\n') break;
            if (out.size() < maxlen) out.push_back((char)c);
            else ol = true;
        }
        if (overlong) *overlong = ol;
        return any;
    }

    unsigned long long bytes_read() const { return total_; }

   private:
    bool refill() {
        if (!f_ || eof_) return false;
        unsigned long long room = cap_ + 1 - total_;  // >= 1 because total_ <= cap_
        size_t want = BUF;
        if (room < (unsigned long long)want) want = (size_t)room;
        len_ = fread(buf_, 1, want, f_);
        pos_ = 0;
        total_ += len_;
        if (len_ == 0) { eof_ = true; return false; }
        if (total_ > cap_) { too_large_ = true; eof_ = true; len_ = 0; return false; }
        return true;
    }
    FILE* f_ = nullptr;
    char* buf_ = nullptr;
    size_t pos_ = 0, len_ = 0;
    unsigned long long total_ = 0, cap_;
    bool eof_ = false, too_large_ = false;
};

// Token-level helpers that turn any problem into an INVALID verdict.
inline long long need_int(Reader& r, const char* what, long long lo, long long hi) {
    std::string t;
    bool got = r.token(t, 4096);
    if (r.too_large()) invalid("output too large");
    if (!got) invalid(std::string("unexpected end of output while reading ") + what);
    long long v;
    if (!parse_int(t.data(), t.size(), v)) invalid(std::string("not an integer: ") + what);
    if (v < lo || v > hi) invalid(std::string("value out of range: ") + what + " = " + std::to_string(v));
    return v;
}

inline double need_real(Reader& r, const char* what) {
    std::string t;
    bool got = r.token(t, 4096);
    if (r.too_large()) invalid("output too large");
    if (!got) invalid(std::string("unexpected end of output while reading ") + what);
    double v;
    if (!parse_real(t.data(), t.size(), v)) invalid(std::string("not a finite real number: ") + what);
    return v;
}

inline void need_eof(Reader& r) {
    if (!r.only_ws_left()) {
        if (r.too_large()) invalid("output too large");
        invalid("extra non-whitespace output after the answer");
    }
}

// Logarithmic upper band used by all problems: min(100, 60 + ln(r)).
inline double log_band(double r) {
    if (!(r > 0)) return 0;
    double p = 60.0 + std::log(r);
    return p > 100 ? 100 : p;
}

}  // namespace chk
