#pragma once

#include <algorithm>
#include <array>
#include <cerrno>
#include <charconv>
#include <chrono>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <numeric>
#include <queue>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <type_traits>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace checker {

class Reader {
    static constexpr std::size_t BUFFER_SIZE = 1u << 20;
    FILE *file_ = nullptr;
    std::vector<char> buffer_ = std::vector<char>(BUFFER_SIZE);
    std::size_t position_ = 0, available_ = 0;

    int get() {
        if (position_ == available_) {
            available_ = fread(buffer_.data(), 1, buffer_.size(), file_);
            position_ = 0;
            if (!available_) return EOF;
        }
        return static_cast<unsigned char>(buffer_[position_++]);
    }

public:
    explicit Reader(const char *path) {
        file_ = fopen(path, "rb");
        if (!file_) throw std::runtime_error("cannot open file");
    }
    ~Reader() { if (file_) fclose(file_); }
    Reader(const Reader &) = delete;
    Reader &operator=(const Reader &) = delete;

    bool token(std::string &result) {
        result.clear();
        int ch = get();
        while (ch != EOF && std::isspace(ch)) ch = get();
        if (ch == EOF) return false;
        while (ch != EOF && !std::isspace(ch)) {
            if (result.size() >= (1u << 20)) throw std::runtime_error("oversized token");
            result.push_back(static_cast<char>(ch));
            ch = get();
        }
        return true;
    }

    template<class T>
    bool integer(T &value) {
        std::string text;
        if (!token(text)) return false;
        if constexpr (std::is_unsigned_v<T>) {
            if (!text.empty() && text[0] == '-') return false;
        }
        auto parsed = std::from_chars(text.data(), text.data() + text.size(), value);
        return parsed.ec == std::errc() && parsed.ptr == text.data() + text.size();
    }

    bool real(long double &value) {
        std::string text;
        if (!token(text)) return false;
        if (text.size() > 1000) return false;
        char *end = nullptr;
        errno = 0;
        value = strtold(text.c_str(), &end);
        if (end != text.c_str() + text.size() || end == text.c_str()) return false;
        return std::isfinite(value);
    }

    bool finished() {
        std::string extra;
        return !token(extra);
    }
};

inline int finish(double points, const std::string &reason = "") {
    if (!std::isfinite(points)) points = 0;
    points = std::max(0.0, std::min(100.0, points));
    if (!reason.empty()) std::cerr << reason << '\n';
    std::cout.setf(std::ios::fixed);
    std::cout.precision(10);
    std::cout << "POINTS " << points << '\n';
    return 0;
}

inline double logarithmic_minimize(long long value, long long reference,
                                   long double low) {
    if (value == 0) return 100;
    if (low <= 60) return std::max(0.0L, low);
    return std::min(100.0L, 60.0L + std::log(static_cast<long double>(reference) / value));
}

} // namespace checker
