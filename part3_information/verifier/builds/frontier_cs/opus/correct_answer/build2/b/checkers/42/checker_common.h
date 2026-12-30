// Shared helpers for all checkers: streaming tokenizer (bounded memory),
// strict number parsing, and score reporting.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cerrno>
#include <string>
#include <vector>
#include <algorithm>
#include <exception>
#include <new>

namespace chk {

// Print a message and the final POINTS line, then exit(0).
[[noreturn]] inline void finish(double pts, const std::string& msg) {
    if (!(pts >= 0)) pts = 0;          // also catches NaN
    if (pts > 100) pts = 100;
    std::printf("%s\n", msg.c_str());
    std::printf("POINTS %.9f\n", pts);
    std::fflush(stdout);
    std::exit(0);
}
[[noreturn]] inline void reject(const std::string& msg) { finish(0, "INVALID: " + msg); }

// Streaming whitespace tokenizer. Any byte <= ' ' (space, tabs, CR, LF, other
// control bytes) separates tokens. Tokens longer than maxTok are an error.
class Reader {
    FILE* f_ = nullptr;
    std::vector<char> buf_;
    size_t pos_ = 0, len_ = 0;
    bool eof_ = false;
    bool fill() {
        if (eof_ || !f_) return false;
        len_ = std::fread(buf_.data(), 1, buf_.size(), f_);
        pos_ = 0;
        if (len_ == 0) { eof_ = true; return false; }
        return true;
    }
public:
    size_t maxTok = 4096;
    explicit Reader(const char* path) : buf_(1 << 20) {
        f_ = std::fopen(path, "rb");
    }
    ~Reader() { if (f_) std::fclose(f_); }
    bool ok() const { return f_ != nullptr; }
    // Returns: 1 = token read, 0 = EOF (no more tokens), -1 = token too long.
    int next(std::string& tok) {
        tok.clear();
        for (;;) {  // skip separators
            if (pos_ >= len_ && !fill()) return 0;
            unsigned char c = (unsigned char)buf_[pos_];
            if (c > ' ') break;
            ++pos_;
        }
        for (;;) {
            if (pos_ >= len_ && !fill()) break;
            unsigned char c = (unsigned char)buf_[pos_];
            if (c <= ' ') break;
            if (tok.size() >= maxTok) return -1;
            tok.push_back((char)c);
            ++pos_;
        }
        return 1;
    }
    // True if only separators remain.
    bool atEnd() {
        for (;;) {
            if (pos_ >= len_ && !fill()) return true;
            if ((unsigned char)buf_[pos_] > ' ') return false;
            ++pos_;
        }
    }
};

// Strict integer: optional sign, 1+ decimal digits, no overflow of int64.
inline bool parseInt(const std::string& s, long long& out) {
    size_t i = 0, n = s.size();
    bool neg = false;
    if (i < n && (s[i] == '+' || s[i] == '-')) { neg = (s[i] == '-'); ++i; }
    if (i >= n) return false;
    unsigned long long v = 0;
    const unsigned long long LIM = 9223372036854775807ULL;
    for (; i < n; ++i) {
        char c = s[i];
        if (c < '0' || c > '9') return false;
        unsigned d = (unsigned)(c - '0');
        if (v > (LIM + (neg ? 1 : 0) - d) / 10) return false;
        v = v * 10 + d;
    }
    if (neg) out = (v == LIM + 1) ? (long long)(-9223372036854775807LL - 1) : -(long long)v;
    else out = (long long)v;
    return true;
}

// Strict finite real: whole token must be consumed by strtod; NaN/Inf rejected.
inline bool parseReal(const std::string& s, double& out) {
    if (s.empty()) return false;
    const char* b = s.c_str();
    char* e = nullptr;
    errno = 0;
    double v = std::strtod(b, &e);
    if (e != b + s.size()) return false;
    if (!std::isfinite(v)) return false;
    out = v;
    return true;
}

// Token helpers that reject on any failure.
inline std::string needTok(Reader& r, const char* what) {
    std::string t;
    int st = r.next(t);
    if (st == 0) reject(std::string("unexpected end of output while reading ") + what);
    if (st < 0) reject(std::string("token too long while reading ") + what);
    return t;
}
inline long long needInt(Reader& r, const char* what) {
    std::string t = needTok(r, what);
    long long v;
    if (!parseInt(t, v)) reject(std::string("not an integer (") + what + "): '" + t.substr(0, 40) + "'");
    return v;
}
inline double needReal(Reader& r, const char* what) {
    std::string t = needTok(r, what);
    double v;
    if (!parseReal(t, v)) reject(std::string("not a finite real (") + what + "): '" + t.substr(0, 40) + "'");
    return v;
}
inline void needEnd(Reader& r) {
    if (!r.atEnd()) reject("extra tokens after the expected output");
}

// Two-band score: lowBand is the historical expression (points),
// upper band is min(100, 60 + ln(r)) when lowBand > 60.
inline double bandScore(double lowBand, double r) {
    if (!(lowBand > 60)) return std::max(0.0, lowBand);
    if (!(r > 0)) return 60;  // cannot happen when called consistently
    return std::min(100.0, 60.0 + std::log(r));
}

}  // namespace chk

// Wrap a checker body so that any exception (bad_alloc, ...) yields 0 points.
#define CHECKER_MAIN(body_fn)                                                  \
    int main(int argc, char** argv) {                                          \
        if (argc < 4) chk::finish(0, "usage: check <in> <out> <ref>");         \
        try { body_fn(argv[1], argv[2], argv[3]); }                            \
        catch (const std::bad_alloc&) { chk::finish(0, "checker out of memory"); } \
        catch (const std::exception& e) { chk::finish(0, std::string("checker error: ") + e.what()); } \
        catch (...) { chk::finish(0, "checker error"); }                       \
        chk::finish(0, "checker fell through");                                \
    }
