#pragma once

#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <string>

struct SafeReader {
    FILE* fp = nullptr;
    static constexpr size_t BUF_SZ = 1 << 16;
    unsigned char buf[BUF_SZ];
    size_t pos = 0, len = 0;
    uint64_t bytes_read = 0;
    uint64_t max_bytes = 128ULL * 1024ULL * 1024ULL;
    bool eof_flag = false;
    bool limit_exceeded = false;

    explicit SafeReader(const char* path, uint64_t byte_cap = 128ULL * 1024ULL * 1024ULL)
        : max_bytes(byte_cap) {
        fp = std::fopen(path, "rb");
    }

    ~SafeReader() {
        if (fp) std::fclose(fp);
    }

    SafeReader(const SafeReader&) = delete;
    SafeReader& operator=(const SafeReader&) = delete;

    bool ok() const { return fp != nullptr; }

    int next_byte() {
        if (eof_flag || limit_exceeded) return -1;
        if (pos >= len) {
            if (bytes_read >= max_bytes) {
                limit_exceeded = true;
                return -1;
            }
            size_t to_read = BUF_SZ;
            if (bytes_read + to_read > max_bytes) {
                to_read = static_cast<size_t>(max_bytes - bytes_read);
            }
            len = std::fread(buf, 1, to_read, fp);
            pos = 0;
            bytes_read += len;
            if (len == 0) {
                eof_flag = true;
                return -1;
            }
        }
        return buf[pos++];
    }

    static bool is_ws(int c) {
        return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
    }

    bool read_token(std::string& out, size_t max_len = 64) {
        out.clear();
        int c = next_byte();
        while (c != -1 && is_ws(c)) {
            c = next_byte();
        }
        if (c == -1) return false;
        while (c != -1 && !is_ws(c)) {
            if (c == 0) return false; // reject NUL bytes
            if (out.size() >= max_len) return false;
            out.push_back(static_cast<char>(c));
            c = next_byte();
        }
        return !limit_exceeded && !out.empty();
    }

    bool expect_eof() {
        int c = next_byte();
        while (c != -1 && is_ws(c)) {
            c = next_byte();
        }
        return c == -1 && !limit_exceeded;
    }

    bool read_i64(int64_t& out) {
        std::string tok;
        if (!read_token(tok, 32)) return false;
        size_t i = 0;
        bool neg = false;
        if (tok[i] == '-') {
            neg = true;
            i++;
        } else if (tok[i] == '+') {
            i++;
        }
        if (i >= tok.size()) return false;
        uint64_t val = 0;
        uint64_t limit = neg ? (static_cast<uint64_t>(std::numeric_limits<int64_t>::max()) + 1ULL)
                             : static_cast<uint64_t>(std::numeric_limits<int64_t>::max());
        for (; i < tok.size(); i++) {
            unsigned char ch = static_cast<unsigned char>(tok[i]);
            if (ch < '0' || ch > '9') return false;
            uint64_t d = static_cast<uint64_t>(ch - '0');
            if (val > (limit - d) / 10ULL) return false;
            val = val * 10ULL + d;
        }
        if (neg) {
            if (val == static_cast<uint64_t>(std::numeric_limits<int64_t>::max()) + 1ULL) {
                out = std::numeric_limits<int64_t>::min();
            } else {
                out = -static_cast<int64_t>(val);
            }
        } else {
            out = static_cast<int64_t>(val);
        }
        return true;
    }

    bool read_i128(__int128& out) {
        std::string tok;
        if (!read_token(tok, 48)) return false;
        size_t i = 0;
        bool neg = false;
        if (tok[i] == '-') {
            neg = true;
            i++;
        } else if (tok[i] == '+') {
            i++;
        }
        if (i >= tok.size()) return false;
        unsigned __int128 val = 0;
        unsigned __int128 max_pos = (static_cast<unsigned __int128>(1) << 126) - 1 +
                                    (static_cast<unsigned __int128>(1) << 126);
        unsigned __int128 limit = neg ? (max_pos + 1) : max_pos;
        for (; i < tok.size(); i++) {
            unsigned char ch = static_cast<unsigned char>(tok[i]);
            if (ch < '0' || ch > '9') return false;
            unsigned __int128 d = static_cast<unsigned __int128>(ch - '0');
            if (val > (limit - d) / 10) return false;
            val = val * 10 + d;
        }
        if (neg) {
            out = -static_cast<__int128>(val);
        } else {
            out = static_cast<__int128>(val);
        }
        return true;
    }

    bool read_double(double& out) {
        std::string tok;
        if (!read_token(tok, 64)) return false;
        // Strict decimal floating-point grammar: [+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?
        size_t i = 0, n = tok.size();
        if (i < n && (tok[i] == '+' || tok[i] == '-')) i++;
        bool has_digits = false;
        while (i < n && tok[i] >= '0' && tok[i] <= '9') {
            has_digits = true;
            i++;
        }
        if (i < n && tok[i] == '.') {
            i++;
            while (i < n && tok[i] >= '0' && tok[i] <= '9') {
                has_digits = true;
                i++;
            }
        }
        if (!has_digits) return false;
        if (i < n && (tok[i] == 'e' || tok[i] == 'E')) {
            i++;
            if (i < n && (tok[i] == '+' || tok[i] == '-')) i++;
            bool exp_digits = false;
            while (i < n && tok[i] >= '0' && tok[i] <= '9') {
                exp_digits = true;
                i++;
            }
            if (!exp_digits) return false;
        }
        if (i != n) return false;

        char* endptr = nullptr;
        double v = std::strtod(tok.c_str(), &endptr);
        if (endptr != tok.c_str() + n) return false;
        if (!std::isfinite(v)) return false;
        out = v;
        return true;
    }
};

inline void finish_points(double pts, const char* msg = nullptr) {
    if (msg) {
        std::fprintf(stderr, "%s\n", msg);
    }
    if (!std::isfinite(pts) || pts <= 0.0) {
        std::printf("POINTS 0\n");
    } else if (pts >= 100.0) {
        std::printf("POINTS 100\n");
    } else {
        std::printf("POINTS %.12f\n", pts);
    }
    std::exit(0);
}
