#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <string>
#include <unordered_map>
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
            if (result > 1000000000) return false;
            ch = std::fgetc(file);
        } while (ch >= '0' && ch <= '9');
        if (ch != EOF && ch > 32) return false;
        value = negative ? -static_cast<int>(result) : static_cast<int>(result);
        return true;
    }
};

struct DSU {
    std::vector<int> parent, size;
    explicit DSU(int n) : parent(n + 1), size(n + 1, 1) { std::iota(parent.begin(), parent.end(), 0); }
    int root(int a) { while (parent[a] != a) { parent[a] = parent[parent[a]]; a = parent[a]; } return a; }
    bool join(int a, int b) {
        a = root(a); b = root(b);
        if (a == b) return false;
        if (size[a] < size[b]) std::swap(a, b);
        parent[b] = a; size[a] += size[b];
        return true;
    }
};

static int fail(const std::string& message) {
    std::cerr << message << '\n';
    std::cout << "POINTS 0\n";
    return 0;
}
static uint64_t edge_key(int a, int b, int n) {
    if (a > b) std::swap(a, b);
    return static_cast<uint64_t>(a) * (n + 1ULL) + b;
}

int main(int argc, char** argv) {
    if (argc != 4) return fail("wrong checker arguments");
    Reader input(argv[1]);
    int n;
    if (!input.integer(n) || n < 4 || n > 100000) return fail("bad input");
    std::vector<int> degree(n + 1, 0);
    std::vector<std::pair<int, int>> roads;
    roads.reserve(2 * n);
    for (int vertex = 2; vertex <= n; ++vertex) {
        int parent;
        if (!input.integer(parent)) return fail("truncated input");
        roads.push_back({parent, vertex});
        ++degree[parent]; ++degree[vertex];
    }
    std::vector<int> leaves;
    for (int vertex = 1; vertex <= n; ++vertex) if (degree[vertex] == 1) leaves.push_back(vertex);
    for (size_t i = 0; i < leaves.size(); ++i) roads.push_back({leaves[i], leaves[(i + 1) % leaves.size()]});
    std::unordered_map<uint64_t, int> road_ids;
    road_ids.reserve(roads.size() * 2);
    for (size_t i = 0; i < roads.size(); ++i) road_ids[edge_key(roads[i].first, roads[i].second, n)] = i;

    Reader output(argv[2]);
    int k;
    if (!output.integer(k) || k < 1 || k > 4 * n) return fail("invalid K");
    std::vector<std::array<int, 4>> bags(k + 1);
    std::vector<int> bag_size(k + 1), occurrences(n + 1, 0);
    for (int vertex = 1; vertex <= k; ++vertex) {
        if (!output.integer(bag_size[vertex]) || bag_size[vertex] < 0 || bag_size[vertex] > 4) return fail("bad bag size");
        for (int j = 0; j < bag_size[vertex]; ++j) {
            int label;
            if (!output.integer(label) || label < 1 || label > n) return fail("bad bag label");
            for (int old = 0; old < j; ++old) if (bags[vertex][old] == label) return fail("duplicate bag label");
            bags[vertex][j] = label;
            ++occurrences[label];
        }
    }
    DSU components(k);
    std::vector<std::pair<int, int>> tree_edges;
    tree_edges.reserve(k - 1);
    for (int i = 0; i < k - 1; ++i) {
        int a, b;
        if (!output.integer(a) || !output.integer(b) || a < 1 || a > k || b < 1 || b > k || !components.join(a, b)) {
            return fail("new graph is not a tree");
        }
        tree_edges.push_back({a, b});
    }
    int extra;
    if (output.integer(extra)) return fail("extra output");
    for (int vertex = 1; vertex <= n; ++vertex) if (occurrences[vertex] == 0) return fail("missing original vertex");
    for (auto [a, b] : tree_edges) {
        for (int i = 0; i < bag_size[a]; ++i) {
            for (int j = 0; j < bag_size[b]; ++j) {
                if (bags[a][i] == bags[b][j]) --occurrences[bags[a][i]];
            }
        }
    }
    for (int vertex = 1; vertex <= n; ++vertex) {
        if (occurrences[vertex] != 1) return fail("a revolutionary set is disconnected");
    }
    std::vector<char> covered(roads.size(), 0);
    for (int vertex = 1; vertex <= k; ++vertex) {
        for (int i = 0; i < bag_size[vertex]; ++i) {
            for (int j = 0; j < i; ++j) {
                auto found = road_ids.find(edge_key(bags[vertex][i], bags[vertex][j], n));
                if (found != road_ids.end()) covered[found->second] = 1;
            }
        }
    }
    if (std::find(covered.begin(), covered.end(), 0) != covered.end()) return fail("an original/ring road is uncovered");
    double low = 60.0 * std::max(0.0, (5.0 * n - k) / (2.0 * n));
    double score = low <= 60.0 ? low : std::min(100.0, 60.0 + std::log(3.0 * n / k));
    std::cout << "POINTS " << score << '\n';
}
