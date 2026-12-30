#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <unordered_set>
#include <vector>

static int gf_mul(int a, int b, int modulus, int bits) {
    int answer = 0;
    while (b > 0) {
        if (b & 1) answer ^= a;
        b >>= 1;
        a <<= 1;
        if (a & (1 << bits)) a ^= modulus;
    }
    while (answer >= (1 << bits)) {
        int shift = 0;
        while ((answer >> shift) >= (1 << bits)) ++shift;
        answer ^= modulus << (shift - bits);
    }
    return answer;
}

static int field_size_for(long long n) {
    if (n < 3) return 1;
    int r = 0;
    while (r < 12 && (1LL << (2 * r + 2)) - 1 <= n) ++r;
    return 1 << r;
}

static int primitive_modulus(int r) {
    int low = 1 << r;
    int high = low << 1;
    for (int p = low + 1; p < high; p += 2) {
        int value = 2;
        int order = 1;
        bool ok = true;
        for (int step = 1; step < (1 << r); ++step) {
            value = gf_mul(value, 2, p, r);
            if (value == 2) {
                ok = (step + 1 == (1 << r));
                break;
            }
        }
        if (ok) return p;
    }
    return low + 1;
}

static int reference_size(long long n) {
    int q = field_size_for(n);
    if (q == 1) return 1;
    int r = 0;
    while ((1 << r) < q) ++r;
    return q;
}

static bool read_exact_integer(std::istream &in, long long &value) {
    std::string token;
    if (!(in >> token)) return false;
    try {
        size_t used = 0;
        long long parsed = std::stoll(token, &used, 10);
        if (used != token.size()) return false;
        value = parsed;
        return true;
    } catch (...) {
        return false;
    }
}

int main(int argc, char **argv) {
    if (argc != 4) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::ifstream input(argv[1]);
    std::ifstream output(argv[2]);
    long long n = -1;
    if (!read_exact_integer(input, n) || n < 1 || n > 10000000LL) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    long long claimed = -1;
    if (!read_exact_integer(output, claimed)) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    long long power = 1;
    while (power <= n) power <<= 1;
    long long possible_xors = power - 1;
    double max_m_d = (1.0 + std::sqrt(1.0 + 8.0 * static_cast<double>(possible_xors))) / 2.0;
    long long max_m = static_cast<long long>(max_m_d);
    while (max_m * (max_m - 1) / 2 > possible_xors) --max_m;
    if (claimed < 1 || claimed > max_m || claimed > n) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::vector<int> values(static_cast<size_t>(claimed));
    std::vector<bool> seen(static_cast<size_t>(n) + 1, false);
    for (long long i = 0; i < claimed; ++i) {
        long long value;
        if (!read_exact_integer(output, value) || value < 1 || value > n || seen[value]) {
            std::cout << "POINTS 0\n";
            return 0;
        }
        seen[value] = true;
        values[static_cast<size_t>(i)] = static_cast<int>(value);
    }
    std::string extra;
    if (output >> extra) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::unordered_set<int> xors;
    xors.reserve(static_cast<size_t>(claimed) * (static_cast<size_t>(claimed) - 1) / 2 * 2 + 1);
    for (size_t i = 0; i < values.size(); ++i) {
        for (size_t j = i + 1; j < values.size(); ++j) {
            if (!xors.insert(values[i] ^ values[j]).second) {
                std::cout << "POINTS 0\n";
                return 0;
            }
        }
    }
    double x = static_cast<double>(claimed);
    double reference = static_cast<double>(reference_size(n));
    double low = 60.0 * x / reference;
    double points = low;
    if (low > 60.0) points = std::min(100.0, 60.0 + std::log(x / reference));
    points = std::max(0.0, std::min(100.0, points));
    std::cout.precision(12);
    std::cout << std::fixed << "POINTS " << points << "\n";
}
