#pragma once

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>

class Tokens {
    static constexpr int BUFFER_SIZE = 1 << 16;
    static constexpr size_t MAX_TOKEN = 200000;
    FILE *file;
    char buffer[BUFFER_SIZE];
    int at = 0, available = 0;
    bool failed = false;

    int get() {
        if (at == available) {
            available = static_cast<int>(fread(buffer, 1, BUFFER_SIZE, file));
            at = 0;
            if (!available) return EOF;
        }
        return buffer[at++];
    }

public:
    explicit Tokens(const char *path) : file(fopen(path, "rb")) {}
    ~Tokens() { if (file) fclose(file); }
    bool open() const { return file != nullptr; }

    bool next(std::string &token) {
        token.clear();
        if (!file) return false;
        int ch;
        do {
            ch = get();
            if (ch == EOF) return false;
        } while (ch == ' ' || ch == '\n' || ch == '\r' || ch == '\t' || ch == '\f' || ch == '\v');
        do {
            if (token.size() == MAX_TOKEN) {
                token.clear();
                failed = true;
                return false;
            }
            token.push_back(static_cast<char>(ch));
            ch = get();
        } while (ch != EOF && !(ch == ' ' || ch == '\n' || ch == '\r' || ch == '\t' || ch == '\f' || ch == '\v'));
        return true;
    }

    bool integer(long long &value) {
        std::string token;
        if (!next(token)) return false;
        char *end = nullptr;
        errno = 0;
        long long result = strtoll(token.c_str(), &end, 10);
        if (errno == ERANGE || end != token.c_str() + token.size()) return false;
        value = result;
        return true;
    }

    bool real(double &value) {
        std::string token;
        if (!next(token)) return false;
        char *end = nullptr;
        errno = 0;
        double result = strtod(token.c_str(), &end);
        if (end != token.c_str() + token.size()) return false;
        value = result;
        return true;
    }

    bool finished() {
        std::string extra;
        bool extra_present = next(extra);
        return !failed && !extra_present;
    }
};

inline int points(double value) {
    if (!std::isfinite(value)) value = 0;
    value = std::max(0.0, std::min(100.0, value));
    std::cout << "POINTS " << std::fixed << std::setprecision(12) << value << '\n';
    return 0;
}

inline double maximize_score(double objective, double reference, double lower) {
    if (lower <= 60) return std::max(0.0, lower);
    if (objective <= 0 || reference <= 0) return 0;
    return std::min(100.0, 60.0 + std::log(objective / reference));
}

inline double minimize_score(double objective, double reference, double lower) {
    if (objective == 0) return 100;
    if (lower <= 60) return std::max(0.0, lower);
    if (objective <= 0 || reference <= 0) return 0;
    return std::min(100.0, 60.0 + std::log(reference / objective));
}
