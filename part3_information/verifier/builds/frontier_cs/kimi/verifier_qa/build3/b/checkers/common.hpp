#pragma once

#include <algorithm>
#include <cerrno>
#include <charconv>
#include <cmath>
#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <sys/stat.h>
#include <utility>
#include <vector>

namespace checker {

constexpr std::size_t MAX_OUTPUT_BYTES = 256ULL * 1024 * 1024;
constexpr std::size_t MAX_TOKEN_BYTES = 1024 * 1024;

class Tokens {
    static constexpr std::size_t BUFFER_SIZE = 1 << 16;
    FILE *file = nullptr;
    unsigned char buffer[BUFFER_SIZE];
    std::size_t position = 0, available = 0;
    bool failed = false;

    int get() {
        if (position == available) {
            available = std::fread(buffer, 1, BUFFER_SIZE, file);
            position = 0;
            if (available == 0) {
                if (std::ferror(file)) failed = true;
                return EOF;
            }
        }
        return buffer[position++];
    }

public:
    explicit Tokens(const char *path) {
        struct stat info {};
        if (::stat(path, &info) != 0 || (info.st_size >= 0 && static_cast<unsigned long long>(info.st_size) > MAX_OUTPUT_BYTES)) {
            failed = true;
            return;
        }
        file = std::fopen(path, "rb");
        if (!file) failed = true;
    }

    ~Tokens() {
        if (file) std::fclose(file);
    }

    bool next(std::string &token) {
        token.clear();
        if (failed) return false;
        int c = get();
        while (c != EOF && std::isspace(c)) c = get();
        if (c == EOF) return false;
        do {
            if (token.size() == MAX_TOKEN_BYTES) {
                failed = true;
                return false;
            }
            token.push_back(static_cast<char>(c));
            c = get();
        } while (c != EOF && !std::isspace(c));
        return !failed;
    }

    bool integer(long long &value) {
        std::string token;
        if (!next(token)) return false;
        std::size_t start = 0;
        if (token[0] == '-') {
            start = 1;
            if (token.size() == 1) return false;
        }
        if (token[start] == '0' && token.size() != start + 1) return false;
        if (start == 1 && token[start] == '0') return false;
        for (std::size_t i = start; i < token.size(); ++i) {
            if (token[i] < '0' || token[i] > '9') return false;
        }
        const char *first = token.data();
        const char *last = first + token.size();
        auto result = std::from_chars(first, last, value);
        return result.ec == std::errc() && result.ptr == last;
    }

    bool integerIn(long long &value, long long low, long long high) {
        return integer(value) && value >= low && value <= high;
    }

    bool real(double &value) {
        std::string token;
        if (!next(token)) return false;
        std::size_t i = 0;
        if (token[i] == '+' || token[i] == '-') ++i;
        bool digits = false;
        while (i < token.size() && token[i] >= '0' && token[i] <= '9') {
            digits = true;
            ++i;
        }
        if (i < token.size() && token[i] == '.') {
            ++i;
            while (i < token.size() && token[i] >= '0' && token[i] <= '9') {
                digits = true;
                ++i;
            }
        }
        if (!digits) return false;
        if (i < token.size() && (token[i] == 'e' || token[i] == 'E')) {
            ++i;
            if (i < token.size() && (token[i] == '+' || token[i] == '-')) ++i;
            std::size_t exponentStart = i;
            while (i < token.size() && token[i] >= '0' && token[i] <= '9') ++i;
            if (i == exponentStart) return false;
        }
        if (i != token.size()) return false;
        char *end = nullptr;
        errno = 0;
        value = std::strtod(token.c_str(), &end);
        return end == token.c_str() + token.size() && std::isfinite(value);
    }

    bool done() {
        std::string extra;
        return !next(extra) && !failed;
    }
};

inline double capped(double points) {
    if (!std::isfinite(points) || points <= 0) return 0;
    return std::min(100.0, points);
}

template <typename Function>
int entry(int argc, char **argv, Function function) {
    double points = 0;
    try {
        if (argc == 4) points = function(argv[1], argv[2], argv[3]);
    } catch (...) {
        points = 0;
    }
    std::cout << std::fixed << std::setprecision(10) << "POINTS " << capped(points) << '\n';
    return 0;
}

} // namespace checker
