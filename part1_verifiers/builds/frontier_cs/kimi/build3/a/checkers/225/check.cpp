#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

struct Reader {
    FILE* file;
    explicit Reader(const char* name) { file = std::fopen(name, "rb"); }
    ~Reader() { if (file) std::fclose(file); }
    bool integer(int& value) {
        if (!file) return false;
        int ch;
        do { ch = std::fgetc(file); } while (ch != EOF && ch <= 32);
        if (ch == EOF) return false;
        bool negative = ch == '-';
        if (negative || ch == '+') ch = std::fgetc(file);
        if (ch < '0' || ch > '9') return false;
        long long result = 0;
        do {
            result = result * 10 + ch - '0';
            if (result > 3000000) return false;
            ch = std::fgetc(file);
        } while (ch >= '0' && ch <= '9');
        if (ch != EOF && ch > 32) return false;
        value = negative ? -static_cast<int>(result) : static_cast<int>(result);
        return true;
    }
};
struct Node {
    uint16_t low, high, size;
    uint64_t hash1, hash2;
};
static uint64_t mix(uint64_t value) {
    value += 0x9e3779b97f4a7c15ULL;
    value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9ULL;
    value = (value ^ (value >> 27)) * 0x94d049bb133111ebULL;
    return value ^ (value >> 31);
}
static int fail(const std::string& message) {
    std::cerr << message << '\n';
    std::cout << "POINTS 0\n";
    return 0;
}

int main(int argc, char** argv) {
    if (argc != 4) return fail("wrong checker arguments");
    Reader input(argv[1]);
    int n, q;
    if (!input.integer(n) || !input.integer(q) || n < 1 || n > 4096 || q < 1 || q > 65536) return fail("bad input");
    std::vector<int> permutation(n);
    for (int& value : permutation) if (!input.integer(value)) return fail("truncated permutation");
    std::vector<std::pair<int, int>> requirements(q);
    for (auto& requirement : requirements) {
        if (!input.integer(requirement.first) || !input.integer(requirement.second)) return fail("truncated requirements");
    }
    Reader output(argv[2]);
    int total;
    if (!output.integer(total) || total < n || total > 2200000) return fail("invalid total set count");
    std::vector<Node> nodes;
    nodes.reserve(total);
    for (int value : permutation) {
        nodes.push_back(Node{static_cast<uint16_t>(value), static_cast<uint16_t>(value), 1,
                             mix(value), mix(value + 0x1234567)});
    }
    for (int id = n + 1; id <= total; ++id) {
        int u, v;
        if (!output.integer(u) || !output.integer(v) || u < 1 || v < 1 || u >= id || v >= id) return fail("bad merge reference");
        const Node& left = nodes[u - 1];
        const Node& right = nodes[v - 1];
        if (left.high >= right.low) return fail("merge ordering condition violated");
        nodes.push_back(Node{left.low, right.high, static_cast<uint16_t>(left.size + right.size),
                             left.hash1 + right.hash1, left.hash2 + right.hash2});
    }
    for (auto [left, right] : requirements) {
        int id;
        if (!output.integer(id) || id < 1 || id > total) return fail("bad requirement ID");
        uint64_t hash1 = 0, hash2 = 0;
        int low = n + 1, high = 0;
        for (int position = left - 1; position < right; ++position) {
            int value = permutation[position];
            low = std::min(low, value); high = std::max(high, value);
            hash1 += mix(value); hash2 += mix(value + 0x1234567);
        }
        const Node& node = nodes[id - 1];
        if (node.size != right - left + 1 || node.low != low || node.high != high ||
            node.hash1 != hash1 || node.hash2 != hash2) return fail("requirement has wrong set");
    }
    int extra;
    if (output.integer(extra)) return fail("extra output");
    double low_score = 100.0 * (1.0 - total / 2200000.0);
    double score = low_score <= 60.0 ? std::max(0.0, low_score)
                                    : std::min(100.0, 60.0 + std::log(880000.0 / total));
    std::cout << "POINTS " << score << '\n';
}
