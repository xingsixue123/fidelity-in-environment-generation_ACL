// checklib.h -- shared helpers for the scoring checkers (identical copy in every checkers/<id>/).
//
// * Contestant output is read as a whitespace-separated token stream (space, \t, \n, \r, \v, \f).
//   Line layout is not enforced.
// * Integer tokens must be plain decimal: optional '-' followed by digits, no '+', no leading
//   zeros, no "-0".
// * Real tokens: optional sign, digits with at most one decimal point (at least one digit in the
//   mantissa), optional e/E exponent with optional sign and at least one digit.  Hex floats,
//   inf/nan and other spellings are rejected; values that overflow to infinity are rejected.
//   Real tokens are parsed in a streaming way (correctly rounded through strtod on a normalised
//   string), so arbitrarily long tokens neither exhaust memory nor lose accuracy.
// * After the last token the answer requires, only whitespace may follow.
// * The checker prints diagnostic lines and finally "POINTS <x>" with ten decimals
//   (= the ratio points/100 with twelve decimals).
#ifndef CHECKLIB_H
#define CHECKLIB_H

#include <algorithm>
#include <cerrno>
#include <cstdarg>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <sys/stat.h>

namespace chk {

// Outputs larger than this are rejected outright (no correct program writes this much in the
// contestant time limit; it keeps the checker inside its own CPU/wall limits).
static const long long MAX_OUTPUT_BYTES = 1LL << 30;  // 1 GiB

[[noreturn]] inline void finish(double P, const std::string &msg) {
    if (!(P >= 0.0)) P = 0.0;  // also catches NaN
    if (P > 100.0) P = 100.0;
    std::printf("%s\n", msg.c_str());
    std::printf("ratio %.12f\n", P / 100.0);
    std::printf("POINTS %.10f\n", P);
    std::fflush(stdout);
    std::exit(0);
}

[[noreturn]] inline void reject(const std::string &msg) { finish(0.0, "INVALID: " + msg); }

inline std::string fmt(const char *f, ...) __attribute__((format(printf, 1, 2)));
inline std::string fmt(const char *f, ...) {
    char buf[512];
    va_list ap;
    va_start(ap, f);
    std::vsnprintf(buf, sizeof buf, f, ap);
    va_end(ap);
    return std::string(buf);
}

inline bool isws(int c) {
    return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
}

enum { TOK_OK = 1, TOK_EOF = 0, TOK_BAD = -1 };

class Reader {
  public:
    explicit Reader(const char *path) : buf_(1 << 20) {
        f_ = path ? std::fopen(path, "rb") : nullptr;
        if (f_) {
            struct stat st;
            if (fstat(fileno(f_), &st) == 0 && S_ISREG(st.st_mode) && st.st_size > MAX_OUTPUT_BYTES)
                tooBig_ = true;
        }
    }
    ~Reader() {
        if (f_) std::fclose(f_);
    }
    bool opened() const { return f_ != nullptr; }
    bool tooBig() const { return tooBig_; }

    int peek() {
        if (pos_ == len_ && !refill()) return -1;
        return (unsigned char)buf_[pos_];
    }
    int get() {
        if (pos_ == len_ && !refill()) return -1;
        return (unsigned char)buf_[pos_++];
    }
    void skipws() {
        for (;;) {
            while (pos_ < len_ && isws((unsigned char)buf_[pos_])) ++pos_;
            if (pos_ < len_) return;
            if (!refill()) return;
        }
    }
    // True iff only whitespace remains.
    bool atEOF() {
        skipws();
        return peek() == -1;
    }

    // Strict integer token in [lo, hi].
    int readInt(long long &v, long long lo, long long hi) {
        skipws();
        int c = peek();
        if (c == -1) return TOK_EOF;
        bool neg = false;
        if (c == '-') {
            neg = true;
            get();
            c = peek();
        }
        if (c < '0' || c > '9') return TOK_BAD;
        unsigned long long mag = 0;
        bool big = false;
        if (c == '0') {
            get();
            if (neg) return TOK_BAD;  // "-0..."
            c = peek();
            if (c != -1 && !isws(c)) return TOK_BAD;  // leading zero or junk
            v = 0;
            return (0 >= lo && 0 <= hi) ? TOK_OK : TOK_BAD;
        }
        while ((c = peek()) >= '0' && c <= '9') {
            get();
            if (!big) {
                mag = mag * 10 + (unsigned)(c - '0');
                if (mag > 4000000000000000000ULL) big = true;
            }
        }
        if (c != -1 && !isws(c)) return TOK_BAD;
        if (big) return TOK_BAD;  // every range used by these checkers is far below 4e18
        long long s = neg ? -(long long)mag : (long long)mag;
        if (s < lo || s > hi) return TOK_BAD;
        v = s;
        return TOK_OK;
    }

    // Strict real token (decimal / exponent notation only), finite result.
    int readReal(double &v) {
        skipws();
        int c = peek();
        if (c == -1) return TOK_EOF;
        bool neg = false;
        if (c == '+' || c == '-') {
            neg = (c == '-');
            get();
        }
        std::string sig;  // significant digits (no leading zeros)
        const size_t KEEP = 800;
        long long e10 = 0;  // value = int(sig) * 10^e10 (before sticky/exponent)
        bool sticky = false, anyDigit = false, seenDot = false;
        for (;;) {
            c = peek();
            if (c >= '0' && c <= '9') {
                get();
                anyDigit = true;
                if (!seenDot) {
                    if (sig.empty() && c == '0') continue;
                    if (sig.size() < KEEP)
                        sig.push_back((char)c);
                    else {
                        if (c != '0') sticky = true;
                        ++e10;
                    }
                } else {
                    if (sig.empty() && c == '0') {
                        --e10;
                        continue;
                    }
                    if (sig.size() < KEEP) {
                        sig.push_back((char)c);
                        --e10;
                    } else if (c != '0')
                        sticky = true;
                }
            } else if (c == '.') {
                if (seenDot) return TOK_BAD;
                seenDot = true;
                get();
            } else
                break;
        }
        if (!anyDigit) return TOK_BAD;
        long long ex = 0;
        if (c == 'e' || c == 'E') {
            get();
            c = peek();
            bool eneg = false;
            if (c == '+' || c == '-') {
                eneg = (c == '-');
                get();
                c = peek();
            }
            if (c < '0' || c > '9') return TOK_BAD;
            while ((c = peek()) >= '0' && c <= '9') {
                get();
                if (ex < 1000000000LL) ex = ex * 10 + (c - '0');
            }
            if (eneg) ex = -ex;
        }
        c = peek();
        if (c != -1 && !isws(c)) return TOK_BAD;
        if (sig.empty()) {
            v = neg ? -0.0 : 0.0;
            return TOK_OK;
        }
        if (sticky) {
            sig.push_back('1');
            --e10;
        }
        long long tot = e10 + ex;
        if (tot > 5000) tot = 5000;    // sig >= 1, so this overflows either way
        if (tot < -5000) tot = -5000;  // sig < 10^802, so this underflows to 0 either way
        std::string s = (neg ? "-" : "") + sig + "e" + std::to_string(tot);
        errno = 0;
        char *end = nullptr;
        double d = std::strtod(s.c_str(), &end);
        if (end == s.c_str() || *end != '\0') return TOK_BAD;
        if (!std::isfinite(d)) return TOK_BAD;
        v = d;
        return TOK_OK;
    }

    // Any token of at most maxlen characters.
    int readWord(std::string &w, size_t maxlen) {
        skipws();
        w.clear();
        int c = peek();
        if (c == -1) return TOK_EOF;
        while ((c = peek()) != -1 && !isws(c)) {
            if (w.size() >= maxlen) return TOK_BAD;
            w.push_back((char)get());
        }
        return TOK_OK;
    }

    // Lenient integer reader for trusted files (test inputs / reference files).
    bool readLooseInt(long long &v) {
        skipws();
        int c = peek();
        if (c == -1) return false;
        bool neg = false;
        if (c == '+' || c == '-') {
            neg = (c == '-');
            get();
        }
        c = peek();
        if (c < '0' || c > '9') return false;
        long long x = 0;
        while ((c = peek()) >= '0' && c <= '9') {
            get();
            x = x * 10 + (c - '0');
        }
        v = neg ? -x : x;
        return true;
    }

  private:
    bool refill() {
        if (!f_ || eof_) return false;
        len_ = std::fread(buf_.data(), 1, buf_.size(), f_);
        pos_ = 0;
        if (len_ == 0) {
            eof_ = true;
            return false;
        }
        return true;
    }
    FILE *f_ = nullptr;
    std::vector<char> buf_;
    size_t pos_ = 0, len_ = 0;
    bool eof_ = false, tooBig_ = false;
};

// Opens the contestant output; rejects missing/oversized files.
inline void checkOutputFile(Reader &out) {
    if (out.tooBig()) reject("output file larger than 1 GiB");
}

// Reads the whole (small, trusted) reference file; returns "" if unavailable.
inline std::string slurp(const char *path) {
    std::string s;
    if (!path) return s;
    FILE *f = std::fopen(path, "rb");
    if (!f) return s;
    char b[4096];
    size_t k;
    while ((k = std::fread(b, 1, sizeof b, f)) > 0 && s.size() < (1u << 20)) s.append(b, k);
    std::fclose(f);
    return s;
}

// Value of "key" in a reference file made of "key value" pairs; returns false if absent.
inline bool refValue(const std::string &ref, const std::string &key, std::string &val) {
    size_t i = 0, n = ref.size();
    auto ws = [&](size_t j) { return isws((unsigned char)ref[j]); };
    while (i < n) {
        while (i < n && ws(i)) ++i;
        size_t a = i;
        while (i < n && !ws(i)) ++i;
        std::string k = ref.substr(a, i - a);
        while (i < n && ws(i)) ++i;
        size_t b = i;
        while (i < n && !ws(i)) ++i;
        std::string v = ref.substr(b, i - b);
        if (k == key && !v.empty()) {
            val = v;
            return true;
        }
    }
    return false;
}

// Points for the common "lower band, then logarithmic bonus" rule.
// lowBand is the problem-specific lower-band value; r is the improvement factor (>1 when the
// lower band exceeds 60).
inline double bandScore(double lowBand, double r) {
    if (lowBand <= 60.0) return std::max(0.0, lowBand);
    double P = 60.0 + std::log(r);
    if (!(P >= 60.0)) P = 60.0;
    return std::min(100.0, P);
}

inline void usageCheck(int argc) {
    if (argc < 3) {
        std::printf("usage: check <input> <output> [reference]\n");
        finish(0.0, "checker called with too few arguments");
    }
}

}  // namespace chk

#endif
