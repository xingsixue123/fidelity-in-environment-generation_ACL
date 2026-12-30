#pragma once
#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <sys/stat.h>

struct TokenReader {
    static constexpr size_t BUFFER_SIZE = 1 << 16;
    FILE *file;
    char buffer[BUFFER_SIZE];
    size_t position = 0, available = 0;
    bool good;

    explicit TokenReader(const char *path, long long maximum_size = 128LL << 20) : good(false) {
        file = std::fopen(path, "rb");
        if (!file) return;
        struct stat information {};
        if (fstat(fileno(file), &information) == 0 && information.st_size > maximum_size) {
            std::fclose(file); file = nullptr; return;
        }
        good = true;
    }
    ~TokenReader() { if (file) std::fclose(file); }
    bool next(std::string &token) {
        token.clear();
        if (!good) return false;
        bool started = false, too_long = false;
        while (true) {
            if (position == available) {
                available = std::fread(buffer, 1, BUFFER_SIZE, file);
                position = 0;
                if (!available) break;
            }
            unsigned char character = buffer[position++];
            if (character == ' ' || character == '\t' || character == '\n' || character == '\r' || character == '\f' || character == '\v') {
                if (started) break;
                continue;
            }
            started = true;
            if (token.size() < 256) token.push_back(static_cast<char>(character));
            else too_long = true;
        }
        if (too_long) { good = false; token.clear(); return false; }
        return started;
    }
    bool integer(long long &value) {
        std::string token;
        if (!next(token)) return false;
        if (token.empty()) return false;
        size_t index = 0;
        bool negative = false;
        if (token[index] == '+' || token[index] == '-') {
            negative = token[index++] == '-';
            if (index == token.size()) return false;
        }
        unsigned long long result = 0;
        const unsigned long long limit = negative ? (1ULL << 63) : static_cast<unsigned long long>(std::numeric_limits<long long>::max());
        for (; index < token.size(); ++index) {
            unsigned char character = token[index];
            if (character < '0' || character > '9') return false;
            unsigned digit = character - '0';
            if (result > (limit - digit) / 10) return false;
            result = result * 10 + digit;
        }
        value = negative ? (result == (1ULL << 63) ? std::numeric_limits<long long>::min() : -static_cast<long long>(result)) : static_cast<long long>(result);
        return true;
    }
    bool real(double &value) {
        std::string token;
        if (!next(token)) return false;
        char *end = nullptr;
        errno = 0;
        value = std::strtod(token.c_str(), &end);
        return end == token.c_str() + token.size() && end != token.c_str() && errno != ERANGE && std::isfinite(value);
    }
    bool finished() {
        std::string extra;
        if (next(extra)) return false;
        return good;
    }
};

inline double minimizing_score(long long objective, double reference, double low) {
    if (objective == 0) return 100.0;
    if (low <= 60.0) return std::max(0.0, low);
    return std::min(100.0, 60.0 + std::log(reference / static_cast<double>(objective)));
}
inline int points(double value) {
    if (!std::isfinite(value)) value = 0;
    value = std::max(0.0, std::min(100.0, value));
    std::cout << "POINTS " << std::setprecision(12) << value << '\n';
    return 0;
}
