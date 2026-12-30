#pragma once
#include <algorithm>
#include <array>
#include <cerrno>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

struct TokenReader {
    static constexpr size_t BUFFER_SIZE = 1 << 16;
    static constexpr size_t MAX_TOKEN = 1 << 20;
    FILE *file = nullptr;
    char buffer[BUFFER_SIZE];
    size_t position = 0, available = 0;
    bool bad = false;

    explicit TokenReader(const char *path) { file = std::fopen(path, "rb"); }
    ~TokenReader() { if (file) std::fclose(file); }
    int get() {
        if (position == available) {
            available = std::fread(buffer, 1, BUFFER_SIZE, file);
            position = 0;
            if (!available) return EOF;
        }
        return static_cast<unsigned char>(buffer[position++]);
    }
    bool token(std::string &result) {
        result.clear();
        if (!file || bad) return false;
        int ch;
        do { ch = get(); } while (ch != EOF && std::isspace(static_cast<unsigned char>(ch)));
        if (ch == EOF) return false;
        do {
            if (result.size() >= MAX_TOKEN) { bad = true; return false; }
            result.push_back(static_cast<char>(ch));
            ch = get();
        } while (ch != EOF && !std::isspace(static_cast<unsigned char>(ch)));
        return true;
    }
    bool integer(long long &value) {
        std::string s;
        if (!token(s)) return false;
        const char *first = s.data(), *last = first + s.size();
        auto parsed = std::from_chars(first, last, value);
        return parsed.ec == std::errc() && parsed.ptr == last;
    }
    bool real(double &value) {
        std::string s;
        if (!token(s)) return false;
        char *end = nullptr;
        errno = 0;
        value = std::strtod(s.c_str(), &end);
        return end == s.c_str() + s.size() && end != s.c_str() && std::isfinite(value);
    }
    bool done() {
        std::string extra;
        return !token(extra) && !bad;
    }
};

inline int award(double points) {
    if (!std::isfinite(points)) points = 0;
    points = std::max(0.0, std::min(100.0, points));
    std::cout << "POINTS " << std::setprecision(15) << points << '\n';
    return 0;
}
inline int reject() { return award(0); }
inline double upper_max(double value, double reference) {
    return std::min(100.0, 60.0 + std::log(value / reference));
}
inline double upper_min(double value, double reference) {
    return std::min(100.0, 60.0 + std::log(reference / value));
}
