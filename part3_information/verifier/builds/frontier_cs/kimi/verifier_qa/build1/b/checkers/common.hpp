#pragma once

#include <algorithm>
#include <cerrno>
#include <charconv>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>

namespace checker {

class Tokens {
public:
    explicit Tokens(const char* path) : input(path) {}

    bool next(std::string& token) {
        return static_cast<bool>(input >> token);
    }

    bool integer(long long& value) {
        std::string token;
        if (!next(token) || token.empty()) return false;
        std::size_t start = 0;
        if (token[0] == '-') {
            if (token.size() == 1 || (token.size() > 1 && token[1] == '0')) return false;
            start = 1;
        } else if (token.size() > 1 && token[0] == '0') {
            return false;
        }
        for (std::size_t i = start; i < token.size(); ++i) {
            if (token[i] < '0' || token[i] > '9') return false;
        }
        const char* first = token.data();
        const char* last = first + token.size();
        auto result = std::from_chars(first, last, value);
        return result.ec == std::errc() && result.ptr == last;
    }

    bool integer(int& value) {
        long long parsed;
        if (!integer(parsed) || parsed < std::numeric_limits<int>::min() ||
            parsed > std::numeric_limits<int>::max()) return false;
        value = static_cast<int>(parsed);
        return true;
    }

    bool real(double& value) {
        std::string token;
        if (!next(token) || token.empty()) return false;
        std::size_t pos = 0;
        if (token[pos] == '+' || token[pos] == '-') {
            if (++pos == token.size()) return false;
        }
        bool digit = false;
        while (pos < token.size() && token[pos] >= '0' && token[pos] <= '9') {
            digit = true;
            ++pos;
        }
        if (pos < token.size() && token[pos] == '.') {
            ++pos;
            while (pos < token.size() && token[pos] >= '0' && token[pos] <= '9') {
                digit = true;
                ++pos;
            }
        }
        if (!digit) return false;
        if (pos < token.size() && (token[pos] == 'e' || token[pos] == 'E')) {
            ++pos;
            if (pos < token.size() && (token[pos] == '+' || token[pos] == '-')) ++pos;
            std::size_t exponentStart = pos;
            while (pos < token.size() && token[pos] >= '0' && token[pos] <= '9') ++pos;
            if (pos == exponentStart) return false;
        }
        if (pos != token.size()) return false;
        char* end = nullptr;
        errno = 0;
        value = std::strtod(token.c_str(), &end);
        return end == token.c_str() + token.size() && std::isfinite(value);
    }

    bool done() {
        std::string extra;
        return !next(extra);
    }

private:
    std::ifstream input;
};

inline int reject(const std::string& reason) {
    std::cout << "REJECT " << reason << '\n';
    std::cout << "POINTS 0\n";
    return 0;
}

inline int award(long double points) {
    if (!std::isfinite(points) || points < 0) points = 0;
    if (points > 100) points = 100;
    std::cout << std::fixed << std::setprecision(10)
              << "POINTS " << static_cast<double>(points) << '\n';
    return 0;
}

inline long double logarithmicScore(long double objective, long double reference,
                                    long double low, bool maximize) {
    if (low <= 60) return std::max(0.0L, low);
    if (objective == 0) return 100;
    long double ratio = maximize ? objective / reference : reference / objective;
    return std::min(100.0L, 60.0L + std::log(ratio));
}

}  // namespace checker
