#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <set>
#include <vector>

int main(int argc, char **argv) {
    if (argc != 4) return 2;
    std::ifstream in(argv[1]), out(argv[2]), ref(argv[3]);
    if (!in || !out || !ref) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    long long n;
    if (!(in >> n) || n < 1 || n > 10000000) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    long long m;
    if (!(out >> m) || m < 0 || m > n) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    std::vector<long long> values;
    values.reserve(m);
    std::set<long long> seen;
    for (long long i = 0; i < m; ++i) {
        long long value;
        if (!(out >> value) || value < 1 || value > n || !seen.insert(value).second) {
            std::cout << "POINTS 0\n";
            return 0;
        }
        values.push_back(value);
    }
    std::string extra;
    if (out >> extra) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    std::set<long long> xor_values;
    for (size_t i = 0; i < values.size(); ++i) {
        for (size_t j = i + 1; j < values.size(); ++j) {
            if (!xor_values.insert(values[i] ^ values[j]).second) {
                std::cout << "POINTS 0\n";
                return 0;
            }
        }
    }

    long long required = (long long)std::sqrt((double)n / 2.0);
    while ((required + 1) * (required + 1) <= n / 2) ++required;
    while (required * required > n / 2) --required;

    long long reference = 0;
    if (!(ref >> reference) || reference <= 0) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    long double points;
    long double lower = 60.0L * values.size() / reference;
    if (lower <= 60.0L) {
        points = std::max(0.0L, lower);
    } else {
        long double ratio = (long double)values.size() / reference;
        points = std::min(100.0L, 60.0L + std::log(ratio));
    }

    std::cout << std::fixed << std::setprecision(12) << "POINTS "
              << (double)points << '\n';
    return 0;
}
