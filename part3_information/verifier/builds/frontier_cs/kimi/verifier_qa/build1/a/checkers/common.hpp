#pragma once

#include <algorithm>
#include <charconv>
#include <cmath>
#include <cctype>
#include <cerrno>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <limits>
#include <string>
#include <string_view>
#include <vector>

inline bool load_output(const char* path, std::vector<char>& data,
                        std::size_t limit = 64 * 1024 * 1024) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    if (!input) return false;
    const std::streamoff size = input.tellg();
    if (size < 0 || static_cast<unsigned long long>(size) > limit) return false;
    data.resize(static_cast<std::size_t>(size));
    input.seekg(0);
    if (!data.empty()) input.read(data.data(), size);
    return static_cast<bool>(input) || (input.eof() && input.gcount() == size);
}

class TokenReader {
public:
    explicit TokenReader(const std::vector<char>& data)
        : data_(data.data()), size_(data.size()) {}

    bool token(std::string_view& result) {
        while (position_ < size_ && std::isspace(static_cast<unsigned char>(data_[position_]))) ++position_;
        if (position_ == size_) return false;
        const std::size_t start = position_;
        while (position_ < size_ && !std::isspace(static_cast<unsigned char>(data_[position_]))) ++position_;
        result = std::string_view(data_ + start, position_ - start);
        return true;
    }

    bool integer(long long& result) {
        std::string_view text;
        if (!token(text) || text.empty()) return false;
        const char* first = text.data();
        const char* last = first + text.size();
        auto parsed = std::from_chars(first, last, result);
        return parsed.ec == std::errc() && parsed.ptr == last;
    }

    bool real(double& result) {
        std::string_view text;
        if (!token(text) || text.empty() || text.size() > 1000) return false;
        std::string copy(text);
        char* end = nullptr;
        errno = 0;
        result = std::strtod(copy.c_str(), &end);
        return end == copy.c_str() + copy.size() && end != copy.c_str() &&
               errno != ERANGE && std::isfinite(result);
    }

    bool finished() {
        std::string_view extra;
        return !token(extra);
    }

private:
    const char* data_;
    std::size_t size_;
    std::size_t position_ = 0;
};

inline double minimizing_score(double objective, double reference, double low) {
    if (objective == 0) return 100.0;
    if (low <= 60.0) return std::max(0.0, low);
    return std::min(100.0, 60.0 + std::log(reference / objective));
}

inline int emit_points(double points) {
    if (!std::isfinite(points)) points = 0;
    points = std::clamp(points, 0.0, 100.0);
    std::cout.precision(12);
    std::cout << "POINTS " << points << '\n';
    return 0;
}

