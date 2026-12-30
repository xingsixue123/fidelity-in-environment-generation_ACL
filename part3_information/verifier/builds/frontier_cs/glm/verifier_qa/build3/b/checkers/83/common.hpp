#pragma once

#include <cctype>
#include <charconv>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

inline void reject(const std::string& message = "invalid output") {
    std::cout << "POINTS 0\n";
    std::cerr << message << '\n';
    std::exit(0);
}

inline bool is_plain_integer(const std::string& token) {
    if (token.empty()) return false;
    std::size_t start = 0;
    if (token[0] == '-') {
        if (token.size() == 1) return false;
        start = 1;
    }
    if (start >= token.size()) return false;
    for (std::size_t index = start; index < token.size(); ++index) {
        if (token[index] < '0' || token[index] > '9') return false;
    }
    if (token[start] == '0' && token.size() > start + 1) return false;
    if (token.size() > 1 && token[0] == '-' && token[1] == '0') return false;
    return true;
}

inline bool parse_integer(const std::string& token, long long& value) {
    if (!is_plain_integer(token)) return false;
    const char* begin = token.data();
    const char* end = begin + token.size();
    const auto result = std::from_chars(begin, end, value, 10);
    return result.ec == std::errc{} && result.ptr == end;
}

inline bool is_decimal_real(const std::string& token) {
    if (token.empty()) return false;
    std::size_t position = 0;
    if (token[position] == '+' || token[position] == '-') ++position;
    bool digits_before = false;
    bool digits_after = false;
    bool decimal_point = false;
    while (position < token.size() && std::isdigit(static_cast<unsigned char>(token[position]))) {
        digits_before = true;
        ++position;
    }
    if (position < token.size() && token[position] == '.') {
        decimal_point = true;
        ++position;
        while (position < token.size() && std::isdigit(static_cast<unsigned char>(token[position]))) {
            digits_after = true;
            ++position;
        }
    }
    if (!digits_before && !digits_after) return false;
    if (position < token.size() && (token[position] == 'e' || token[position] == 'E')) {
        ++position;
        if (position < token.size() && (token[position] == '+' || token[position] == '-')) ++position;
        if (position >= token.size()) return false;
        while (position < token.size() && std::isdigit(static_cast<unsigned char>(token[position]))) ++position;
    }
    return position == token.size();
}

inline bool parse_real(const std::string& token, double& value) {
    if (!is_decimal_real(token)) return false;
    const char* begin = token.c_str();
    char* end = nullptr;
    errno = 0;
    value = std::strtod(begin, &end);
    return end == begin + token.size() && std::isfinite(value);
}

inline bool read_integer_token(std::istream& input, long long& value) {
    std::string token;
    if (!(input >> token)) return false;
    return parse_integer(token, value);
}

inline bool next_integer_token(std::istream& input, long long& value, const std::string& context = "integer") {
    if (!read_integer_token(input, value)) reject("missing or malformed " + context);
    return true;
}
