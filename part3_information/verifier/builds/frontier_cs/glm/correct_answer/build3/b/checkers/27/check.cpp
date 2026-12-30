#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <unordered_set>
#include <vector>

int main(int argc, char **argv) {
    if (argc != 4) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::ifstream input(argv[1]), output(argv[2]);
    if (!input || !output) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    long long rows, columns;
    if (!(input >> rows >> columns) || rows < 1 || columns < 1 ||
        rows > 100000 / columns) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    long long count;
    if (!(output >> count) || count < 0 || count > rows * columns) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    std::vector<std::vector<int>> by_row(rows + 1);
    std::unordered_set<long long> seen;
    seen.reserve(count * 2);
    for (long long i = 0; i < count; ++i) {
        long long row, column;
        if (!(output >> row >> column) || row < 1 || row > rows ||
            column < 1 || column > columns) {
            std::cout << "POINTS 0\n";
            return 0;
        }
        if (!seen.insert(row * columns + column - 1).second) {
            std::cout << "POINTS 0\n";
            return 0;
        }
        by_row[row].push_back((int)column);
    }
    std::string extra;
    if (output >> extra) {
        std::cout << "POINTS 0\n";
        return 0;
    }

    std::unordered_set<uint64_t> column_pairs;
    column_pairs.reserve(count * 2);
    for (int row = 1; row <= rows; ++row) {
        auto &points = by_row[row];
        for (size_t left = 0; left < points.size(); ++left) {
            for (size_t right = left + 1; right < points.size(); ++right) {
                uint64_t pair = ((uint64_t)points[left] << 32) |
                                (uint32_t)points[right];
                if (!column_pairs.insert(pair).second) {
                    std::cout << "POINTS 0\n";
                    return 0;
                }
            }
        }
    }

    if (count == 0) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    double maximum = std::min(
        std::floor(rows * std::sqrt((double)columns) + columns),
        std::floor(columns * std::sqrt((double)rows) + rows));
    maximum = std::min(maximum, (double)rows * columns);
    double reference = 0.9 * maximum;
    double low = 100.0 * std::min(1.0, std::max(0.0, count / (1.5 * maximum)));
    double points;
    if (low <= 60.0) {
        points = std::max(0.0, low);
    } else {
        points = std::min(100.0, 60.0 + std::log(count / reference));
    }
    std::cout << std::fixed << std::setprecision(12) << "POINTS " << points
              << '\n';
    return 0;
}
