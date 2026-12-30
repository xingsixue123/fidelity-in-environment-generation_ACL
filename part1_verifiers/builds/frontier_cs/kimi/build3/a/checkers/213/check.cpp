#include <algorithm>
#include <cmath>
#include <cstdio>
#include <iostream>
#include <string>
#include <vector>

struct Reader {
    FILE* file;
    explicit Reader(const char* name) { file = std::fopen(name, "rb"); }
    ~Reader() { if (file) std::fclose(file); }
    bool integer(long long& value) {
        if (!file) return false;
        int ch;
        do { ch = std::fgetc(file); } while (ch != EOF && ch <= 32);
        if (ch == EOF) return false;
        bool negative = ch == '-';
        if (negative || ch == '+') ch = std::fgetc(file);
        if (ch < '0' || ch > '9') return false;
        value = 0;
        do {
            if (value > 1000000000000000LL) return false;
            value = value * 10 + ch - '0';
            ch = std::fgetc(file);
        } while (ch >= '0' && ch <= '9');
        if (ch != EOF && ch > 32) return false;
        if (negative) value = -value;
        return true;
    }
};

static int fail(const std::string& message) {
    std::cerr << message << '\n';
    std::cout << "POINTS 0\n";
    return 0;
}

int main(int argc, char** argv) {
    if (argc != 4) return fail("wrong checker arguments");
    Reader input(argv[1]);
    long long nll;
    if (!input.integer(nll) || nll < 1 || nll > 1000) return fail("bad input");
    int n = static_cast<int>(nll);
    std::vector<int> permutation(n);
    for (int& value : permutation) {
        long long item;
        if (!input.integer(item)) return fail("bad input permutation");
        value = static_cast<int>(item);
    }
    Reader output(argv[2]);
    long long xll, count;
    if (!output.integer(xll) || !output.integer(count) || xll < 1 || xll > n || count < 0 || count > 230LL * n) {
        return fail("invalid segment length or operation count");
    }
    int x = static_cast<int>(xll);
    for (long long operation = 0; operation < count; ++operation) {
        long long left, right, direction;
        if (!output.integer(left) || !output.integer(right) || !output.integer(direction)) return fail("truncated operations");
        if (left < 1 || right > n || right - left + 1 != x || (direction != 0 && direction != 1)) {
            return fail("invalid rotation");
        }
        auto begin = permutation.begin() + left - 1;
        if (direction == 0) std::rotate(begin, begin + 1, begin + x);
        else std::rotate(begin, begin + x - 1, begin + x);
    }
    long long extra;
    if (output.integer(extra)) return fail("extra output");
    if (!std::is_sorted(permutation.begin(), permutation.end())) return fail("permutation is not sorted");
    double score;
    if (count == 0) score = 100.0;
    else {
        double low = 60.0 * std::max(0.0, (230.0 * n - count) / (207.0 * n));
        score = low <= 60.0 ? low : std::min(100.0, 60.0 + std::log(23.0 * n / count));
    }
    std::cout << "POINTS " << score << '\n';
}
