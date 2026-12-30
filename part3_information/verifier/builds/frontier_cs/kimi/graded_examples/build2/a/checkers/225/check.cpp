#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <vector>
#include <unistd.h>
#include <sys/resource.h>

struct Scanner {
    std::ifstream in;
    explicit Scanner(const char *path) : in(path) {}
    bool integer(int &value) {
        long long result = 0;
        bool negative = false, any = false;
        int ch;
        do { ch = in.get(); if (ch == EOF) return false; } while (ch == ' ' || ch == '\n' || ch == '\r' || ch == '\t');
        if (ch == '-') { negative = true; ch = in.get(); }
        int length = 0;
        while (ch >= '0' && ch <= '9') {
            any = true;
            if (++length > 10) return false;
            result = result * 10 + ch - '0';
            ch = in.get();
        }
        if (!any || (ch != EOF && ch != ' ' && ch != '\n' && ch != '\r' && ch != '\t')) return false;
        value = negative ? -result : result;
        return true;
    }
    bool finished() {
        int ch;
        while ((ch = in.get()) != EOF)
            if (ch != ' ' && ch != '\n' && ch != '\r' && ch != '\t') return false;
        return true;
    }
};

int main(int argc, char **argv) {
    struct rlimit checker_limit{8, 8};
    setrlimit(RLIMIT_CPU, &checker_limit);
    checker_limit = {240ULL * 1024 * 1024, 240ULL * 1024 * 1024};
    if (argc < 3) { std::puts("POINTS 0"); return 0; }
    Scanner input(argv[1]), output(argv[2]);
    int n, q;
    if (!input.integer(n) || !input.integer(q) || n < 1 || n > 4096 || q < 1 || q > 65536) {
        std::puts("POINTS 0"); return 0;
    }
    std::vector<int> position(n + 1), left(q), right(q);
    for (int i = 1; i <= n; ++i) {
        int value;
        if (!input.integer(value) || value < 1 || value > n) { std::puts("POINTS 0"); return 0; }
        position[i] = value;
    }
    std::vector<int> at_position(n + 1);
    for (int i = 1; i <= n; ++i) at_position[position[i]] = i;
    for (int i = 0; i < q; ++i)
        if (!input.integer(left[i]) || !input.integer(right[i])) { std::puts("POINTS 0"); return 0; }
    int count;
    if (!output.integer(count) || count < n || count > 2200000) { std::puts("POINTS 0"); return 0; }
    std::vector<unsigned short> min_value(count + 1), max_value(count + 1), min_pos(count + 1), max_pos(count + 1), cardinality(count + 1);
    for (int i = 1; i <= n; ++i) {
        min_value[i] = max_value[i] = position[i];
        min_pos[i] = max_pos[i] = i;
        cardinality[i] = 1;
    }
    for (int i = n + 1; i <= count; ++i) {
        int a, b;
        if (!output.integer(a) || !output.integer(b) || a < 1 || a >= i || b < 1 || b >= i || max_value[a] >= min_value[b]) {
            std::puts("POINTS 0"); return 0;
        }
        min_value[i] = min_value[a]; max_value[i] = max_value[b];
        min_pos[i] = std::min(min_pos[a], min_pos[b]); max_pos[i] = std::max(max_pos[a], max_pos[b]);
        cardinality[i] = cardinality[a] + cardinality[b];
    }
    for (int i = 0; i < q; ++i) {
        int id;
        if (!output.integer(id) || id < 1 || id > count) { std::puts("POINTS 0"); return 0; }
        int length = right[i] - left[i] + 1;
        if (cardinality[id] != length || min_pos[id] < left[i] || max_pos[id] > right[i]) {
            std::puts("POINTS 0"); return 0;
        }
    }
    if (!output.finished()) { std::puts("POINTS 0"); return 0; }
    double low = 100.0 * (1.0 - count / 2200000.0);
    double score = low <= 60.0 ? std::max(0.0, low) : std::min(100.0, 60.0 + std::log(880000.0 / count));
    std::printf("POINTS %.10f\n", score);
    return 0;
}
