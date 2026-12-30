#pragma once
#include <cctype>
#include <cerrno>
#include <climits>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

class BoundedReader {
public:
    BoundedReader(const char* path, uint64_t max_bytes = (128ULL << 20))
        : fp_(nullptr), pos_(0), len_(0), total_read_(0), max_bytes_(max_bytes), overflowed_(false) {
        if (path) fp_ = std::fopen(path, "rb");
    }
    ~BoundedReader() {
        if (fp_) std::fclose(fp_);
    }
    BoundedReader(const BoundedReader&) = delete;
    BoundedReader& operator=(const BoundedReader&) = delete;

    bool isOpen() const { return fp_ != nullptr; }
    bool overflowed() const { return overflowed_; }

    inline int nextByte() {
        if (pos_ >= len_) {
            if (!fp_) return EOF;
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
        }
        if (total_read_ >= max_bytes_) {
            overflowed_ = true;
            return EOF;
        }
        total_read_++;
        return static_cast<unsigned char>(buf_[pos_++]);
    }

    static inline bool isWs(int c) {
        return c == ' ' || c == '\t' || c == '\r' || c == '\n' || c == '\v' || c == '\f';
    }

    bool readToken(char* out, int max_len, int& out_len) {
        out_len = 0;
        int c = nextByte();
        while (c != EOF && isWs(c)) c = nextByte();
        if (c == EOF) return false;
        while (c != EOF && !isWs(c)) {
            if (out_len >= max_len) return false;
            out[out_len++] = static_cast<char>(c);
            c = nextByte();
        }
        if (overflowed_) return false;
        out[out_len] = '\0';
        return true;
    }

    bool readString(std::string& out, size_t max_len) {
        out.clear();
        int c = nextByte();
        while (c != EOF && isWs(c)) c = nextByte();
        if (c == EOF) return false;
        while (c != EOF && !isWs(c)) {
            if (out.size() >= max_len) return false;
            out.push_back(static_cast<char>(c));
            c = nextByte();
        }
        if (overflowed_) return false;
        return true;
    }

    bool readInt64(int64_t& val) {
        char tok[80];
        int n = 0;
        if (!readToken(tok, 64, n)) return false;
        int i = 0;
        bool neg = false;
        if (tok[i] == '-') { neg = true; i++; }
        else if (tok[i] == '+') { i++; }
        if (i >= n) return false;
        uint64_t acc = 0;
        uint64_t lim = neg ? (static_cast<uint64_t>(INT64_MAX) + 1ULL) : static_cast<uint64_t>(INT64_MAX);
        for (; i < n; i++) {
            unsigned char ch = static_cast<unsigned char>(tok[i]);
            if (ch < '0' || ch > '9') return false;
            uint64_t d = static_cast<uint64_t>(ch - '0');
            if (acc > (lim - d) / 10ULL) return false;
            acc = acc * 10ULL + d;
        }
        if (neg) {
            if (acc == static_cast<uint64_t>(INT64_MAX) + 1ULL) val = INT64_MIN;
            else val = -static_cast<int64_t>(acc);
        } else {
            val = static_cast<int64_t>(acc);
        }
        return true;
    }

    bool readDouble(double& val) {
        char tok[160];
        int n = 0;
        if (!readToken(tok, 128, n)) return false;
        for (int i = 0; i < n; i++) {
            unsigned char ch = static_cast<unsigned char>(tok[i]);
            if (ch == 0 || ch < 33 || ch > 126) return false;
        }
        errno = 0;
        char* endp = nullptr;
        double v = std::strtod(tok, &endp);
        if (endp != tok + n) return false;
        if (!std::isfinite(v)) return false;
        val = v;
        return true;
    }

    bool expectEOF() {
        int c = nextByte();
        while (c != EOF && isWs(c)) c = nextByte();
        if (overflowed_) return false;
        return c == EOF;
    }

private:
    FILE* fp_;
    unsigned char buf_[65536];
    size_t pos_;
    size_t len_;
    uint64_t total_read_;
    uint64_t max_bytes_;
    bool overflowed_;
};

[[noreturn]] inline void fail_zero(const char* reason) {
    if (reason) std::fprintf(stderr, "INVALID: %s\n", reason);
    std::printf("POINTS 0\n");
    std::exit(0);
}

[[noreturn]] inline void emit_points(double pts, const char* info = nullptr) {
    if (info) std::fprintf(stderr, "%s\n", info);
    if (!std::isfinite(pts) || pts <= 0.0) {
        std::printf("POINTS 0\n");
    } else {
        if (pts > 100.0) pts = 100.0;
        std::printf("POINTS %.12f\n", pts);
    }
    std::exit(0);
}
