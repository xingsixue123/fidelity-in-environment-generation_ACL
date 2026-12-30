#ifndef CHECKER_COMMON_HPP
#define CHECKER_COMMON_HPP

#include <bits/stdc++.h>
using namespace std;

// Outputs larger than this are treated as invalid rather than risking the
// checker's memory/time budget.  Every legitimate output for these problems
// is far below this limit.
static const size_t MAX_OUTPUT_BYTES = 64u * 1024u * 1024u;

static bool read_whole_file(const char* path, string& data) {
    ifstream f(path, ios::binary);
    if (!f) return false;
    f.seekg(0, ios::end);
    streamoff n = f.tellg();
    if (n < 0) return false;
    if ((unsigned long long)n > MAX_OUTPUT_BYTES) return false;
    f.seekg(0, ios::beg);
    data.resize((size_t)n);
    if (n > 0) f.read(&data[0], n);
    if (!f && n > 0) return false;
    return true;
}

struct Tokenizer {
    const string& s;
    size_t pos = 0;
    explicit Tokenizer(const string& str) : s(str) {}
    bool next(string& out) {
        while (pos < s.size() && isspace((unsigned char)s[pos])) ++pos;
        if (pos >= s.size()) return false;
        size_t st = pos;
        while (pos < s.size() && !isspace((unsigned char)s[pos])) ++pos;
        out.assign(s, st, pos - st);
        return true;
    }
};

// Plain decimal integer: optional '-' then digits.  '+' , leading zeroes
// (except the single digit 0) and "-0" are rejected.
static bool parse_int_plain(const string& t, long long& value) {
    if (t.empty()) return false;
    size_t i = 0;
    bool neg = false;
    if (t[0] == '-') {
        neg = true;
        i = 1;
        if (i == t.size()) return false;
    }
    if (t[i] == '0' && i + 1 < t.size()) return false;
    __int128 acc = 0;
    for (; i < t.size(); ++i) {
        unsigned char c = (unsigned char)t[i];
        if (c < '0' || c > '9') return false;
        acc = acc * 10 + (c - '0');
        if (acc > ((__int128)1 << 100)) return false;
    }
    if (neg) acc = -acc;
    if (neg && acc == 0) return false;  // "-0"
    if (acc > (__int128)LLONG_MAX || acc < (__int128)LLONG_MIN) return false;
    value = (long long)acc;
    return true;
}

// Decimal / exponent real number.  Accepts an optional sign, at least one
// digit in the mantissa, at most one '.', and an optional decimal exponent.
// Rejects hex floats, inf, nan and values that overflow to infinity.
static bool parse_real_decimal(const string& t, double& value) {
    if (t.empty()) return false;
    size_t i = 0, n = t.size();
    if (i < n && (t[i] == '+' || t[i] == '-')) ++i;
    bool mantissa_digit = false;
    while (i < n && t[i] >= '0' && t[i] <= '9') { ++i; mantissa_digit = true; }
    if (i < n && t[i] == '.') {
        ++i;
        while (i < n && t[i] >= '0' && t[i] <= '9') { ++i; mantissa_digit = true; }
    }
    if (!mantissa_digit) return false;
    if (i < n && (t[i] == 'e' || t[i] == 'E')) {
        ++i;
        if (i < n && (t[i] == '+' || t[i] == '-')) ++i;
        bool exp_digit = false;
        while (i < n && t[i] >= '0' && t[i] <= '9') { ++i; exp_digit = true; }
        if (!exp_digit) return false;
    }
    if (i != n) return false;
    errno = 0;
    char* end = nullptr;
    value = strtod(t.c_str(), &end);
    if (end != t.c_str() + n) return false;
    if (!isfinite(value)) return false;
    return true;
}

static void print_points(double p) {
    if (!isfinite(p) || p < 0.0) p = 0.0;
    if (p > 100.0) p = 100.0;
    printf("POINTS %.15f\n", p);
}

// Extract the numeric part of a test file name (e.g. ".../7.in" -> 7).
static int case_number_from_path(const string& path) {
    size_t end = path.size();
    size_t slash = path.find_last_of("/\\");
    size_t st = (slash == string::npos ? 0 : slash + 1);
    if (end >= st + 3 && path.compare(end - 3, 3, ".in") == 0) end -= 3;
    long long v = 0;
    bool any = false;
    for (size_t i = st; i < end; ++i) {
        if (path[i] >= '0' && path[i] <= '9') {
            any = true;
            v = v * 10 + (path[i] - '0');
            if (v > 1000000) return -1;
        }
    }
    return any ? (int)v : -1;
}

static bool read_reference_int(const char* path, long long& value) {
    if (!path || !*path) return false;
    ifstream f(path);
    string tok;
    if (!(f >> tok)) return false;
    if (!parse_int_plain(tok, value)) return false;
    string extra;
    if (f >> extra) return false;
    return true;
}

#endif
