#pragma once

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>

struct OutputError : std::runtime_error {
    explicit OutputError(const char* what) : std::runtime_error(what) {}
};

struct GraderError : std::runtime_error {
    explicit GraderError(const char* what) : std::runtime_error(what) {}
};

class Reader {
public:
    explicit Reader(std::istream& stream, std::size_t byte_limit)
        : stream_(stream), byte_limit_(byte_limit) {}

    bool next(std::string& value, std::size_t max_length = 256) {
        int ch = get();
        while (ch != EOF && std::isspace(static_cast<unsigned char>(ch))) ch = get();
        if (ch == EOF) return false;
        value.clear();
        while (ch != EOF && !std::isspace(static_cast<unsigned char>(ch))) {
            if (value.size() >= max_length) throw OutputError("output token too long");
            value.push_back(static_cast<char>(ch));
            ch = get();
        }
        return true;
    }

    long long next_ll() {
        std::string token;
        if (!next(token)) throw OutputError("missing integer");
        return parse_ll(token);
    }

    long long next_ll(long long low, long long high) {
        long long value = next_ll();
        if (value < low || value > high) throw OutputError("integer out of range");
        return value;
    }

    double next_double() {
        std::string token;
        if (!next(token)) throw OutputError("missing real number");
        return parse_double(token);
    }

    void expect_eof() {
        std::string extra;
        if (next(extra)) throw OutputError("extra non-whitespace output");
    }

private:
    static long long parse_ll(const std::string& token) {
        if (token.empty()) throw OutputError("bad integer");
        std::size_t pos = 0;
        long long value = 0;
        try {
            value = std::stoll(token, &pos, 10);
        } catch (...) {
            throw OutputError("bad integer");
        }
        if (pos != token.size()) throw OutputError("bad integer");
        return value;
    }

    static double parse_double(const std::string& token) {
        if (token.empty()) throw OutputError("bad real number");
        std::size_t pos = 0;
        double value = 0;
        try {
            value = std::stod(token, &pos);
        } catch (...) {
            throw OutputError("bad real number");
        }
        if (pos != token.size() || !std::isfinite(value)) throw OutputError("bad real number");
        return value;
    }

    int get() {
        if (pos_ == length_) fill();
        if (pos_ == length_) return EOF;
        ++bytes_;
        if (bytes_ > byte_limit_) throw OutputError("output too large");
        return static_cast<unsigned char>(buffer_[pos_++]);
    }

    void fill() {
        stream_.read(buffer_, sizeof(buffer_));
        length_ = static_cast<std::size_t>(stream_.gcount());
        pos_ = 0;
    }

    std::istream& stream_;
    std::size_t byte_limit_;
    char buffer_[65536];
    std::size_t pos_ = 0;
    std::size_t length_ = 0;
    std::size_t bytes_ = 0;
};

inline void print_points(double points) {
    if (points < 0) points = 0;
    if (points > 100) points = 100;
    std::printf("POINTS %.6f\n", points);
}

inline double lower_log_score(double objective, double reference) {
    if (objective == 0) return 100;
    if (reference <= 0) throw GraderError("non-positive scoring reference");
    double low = 60.0 * std::max(0.0, 2.0 - objective / reference);
    if (low <= 60) return low;
    return std::min(100.0, 60.0 + std::log(reference / objective));
}

inline double ratio_score(double value, double best) {
    if (best <= 0) return 0;
    double low = 100.0 * value / best;
    if (low <= 60) return std::max(0.0, low);
    return std::min(100.0, 60.0 + std::log(value / (0.6 * best)));
}
