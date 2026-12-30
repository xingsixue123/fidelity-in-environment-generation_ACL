#pragma once

#include <algorithm>
#include <array>
#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

namespace checker {

inline int result(double points, const std::string &reason = "") {
    if (!std::isfinite(points)) points = 0;
    points = std::max(0.0, std::min(100.0, points));
    if (!reason.empty()) std::cout << reason << '\n';
    std::cout.setf(std::ios::fixed);
    std::cout.precision(12);
    std::cout << "POINTS " << points << '\n';
    return 0;
}

inline double logarithmic_score(double low, double ratio) {
    if (low <= 60.0) return std::max(0.0, low);
    if (!(ratio > 0) || !std::isfinite(ratio)) return 0;
    return std::min(100.0, 60.0 + std::log(ratio));
}

class Input {
public:
    explicit Input(const char *path) : in(path) {}

    template <class T>
    bool integer(T &value) {
        std::string token;
        if (!(in >> std::setw(101) >> token) || token.size() > 100) return false;
        char *end = nullptr;
        errno = 0;
        long long parsed = std::strtoll(token.c_str(), &end, 10);
        if (errno == ERANGE || end != token.c_str() + token.size()) return false;
        if (parsed < static_cast<long long>(std::numeric_limits<T>::min()) ||
            parsed > static_cast<long long>(std::numeric_limits<T>::max())) return false;
        value = static_cast<T>(parsed);
        return true;
    }

    bool real(double &value) {
        std::string token;
        if (!(in >> std::setw(1001) >> token) || token.size() > 1000) return false;
        char *end = nullptr;
        errno = 0;
        value = std::strtod(token.c_str(), &end);
        if (end != token.c_str() + token.size() || !std::isfinite(value)) return false;
        return true;
    }

    bool word(std::string &value) { return static_cast<bool>(in >> std::setw(101) >> value); }
    bool done() {
        in >> std::ws;
        return in.eof();
    }
    explicit operator bool() const { return static_cast<bool>(in); }

private:
    std::ifstream in;
};

} // namespace checker
