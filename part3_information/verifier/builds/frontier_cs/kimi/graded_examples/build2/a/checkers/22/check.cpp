#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <numeric>
#include <string>
#include <utility>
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
        do {
            ch = in.get();
            if (ch == EOF) return false;
        } while (ch == ' ' || ch == '\n' || ch == '\r' || ch == '\t');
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

struct DSU {
    std::vector<int> parent, size;
    explicit DSU(int n) : parent(n + 1), size(n + 1, 1) { std::iota(parent.begin(), parent.end(), 0); }
    int root(int x) { while (parent[x] != x) { parent[x] = parent[parent[x]]; x = parent[x]; } return x; }
    bool join(int a, int b) {
        a = root(a); b = root(b);
        if (a == b) return false;
        if (size[a] < size[b]) std::swap(a, b);
        parent[b] = a; size[a] += size[b]; return true;
    }
};

int main(int argc, char **argv) {
    struct rlimit checker_limit{8, 8};
    setrlimit(RLIMIT_CPU, &checker_limit);
    checker_limit = {240ULL * 1024 * 1024, 240ULL * 1024 * 1024};
    if (argc < 3) { std::puts("POINTS 0"); return 0; }
    Scanner input(argv[1]), output(argv[2]);
    int n;
    if (!input.integer(n) || n < 4 || n > 100000) { std::puts("POINTS 0"); return 0; }
    std::vector<int> parent(n + 1), degree(n + 1, 0);
    for (int v = 2; v <= n; ++v) {
        if (!input.integer(parent[v]) || parent[v] < 1 || parent[v] >= v) { std::puts("POINTS 0"); return 0; }
        ++degree[parent[v]]; ++degree[v];
    }
    int k;
    if (!output.integer(k) || k < 1 || k > 4 * n) { std::puts("POINTS 0"); return 0; }
    std::vector<std::vector<int>> bags(k + 1), occurrences(n + 1);
    std::vector<unsigned long long> covered;
    covered.reserve(6ULL * k);
    for (int i = 1; i <= k; ++i) {
        int size;
        if (!output.integer(size) || size < 0 || size > 4) { std::puts("POINTS 0"); return 0; }
        bags[i].resize(size);
        for (int j = 0; j < size; ++j) {
            int value;
            if (!output.integer(value) || value < 1 || value > n) { std::puts("POINTS 0"); return 0; }
            for (int old : bags[i]) if (old == value) { std::puts("POINTS 0"); return 0; }
            bags[i][j] = value;
            occurrences[value].push_back(i);
        }
        std::sort(bags[i].begin(), bags[i].end());
        for (int a = 0; a < size; ++a)
            for (int b = a + 1; b < size; ++b)
                covered.push_back((unsigned long long)(unsigned)bags[i][a] << 32 | (unsigned)bags[i][b]);
    }
    std::vector<std::vector<int>> adjacency(k + 1);
    DSU tree(k);
    for (int i = 1; i < k; ++i) {
        int a, b;
        if (!output.integer(a) || !output.integer(b) || a < 1 || a > k || b < 1 || b > k || !tree.join(a, b)) {
            std::puts("POINTS 0"); return 0;
        }
        adjacency[a].push_back(b); adjacency[b].push_back(a);
    }
    if (!output.finished()) { std::puts("POINTS 0"); return 0; }
    std::sort(covered.begin(), covered.end());
    auto has_pair = [&](int a, int b) {
        if (a > b) std::swap(a, b);
        unsigned long long key = (unsigned long long)(unsigned)a << 32 | (unsigned)b;
        return std::binary_search(covered.begin(), covered.end(), key);
    };
    for (int v = 2; v <= n; ++v) if (!has_pair(parent[v], v)) { std::puts("POINTS 0"); return 0; }
    std::vector<int> leaves;
    for (int v = 1; v <= n; ++v) if (degree[v] == 1) leaves.push_back(v);
    for (int i = 0; i < (int)leaves.size(); ++i)
        if (!has_pair(leaves[i], leaves[(i + 1) % leaves.size()])) { std::puts("POINTS 0"); return 0; }
    std::vector<int> in_set(k + 1, 0), visited(k + 1, 0), stack;
    for (int label = 1; label <= n; ++label) {
        const auto &vertices = occurrences[label];
        if (vertices.empty()) { std::puts("POINTS 0"); return 0; }
        for (int v : vertices) in_set[v] = label;
        stack.clear(); stack.push_back(vertices[0]); visited[vertices[0]] = label;
        int count = 0;
        while (!stack.empty()) {
            int v = stack.back(); stack.pop_back(); ++count;
            for (int to : adjacency[v]) if (in_set[to] == label && visited[to] != label) {
                visited[to] = label; stack.push_back(to);
            }
        }
        if (count != (int)vertices.size()) { std::puts("POINTS 0"); return 0; }
    }
    double low = 60.0 * std::max(0.0, (5.0 * n - k) / (2.0 * n));
    double score = low <= 60.0 ? low : std::min(100.0, 60.0 + std::log(3.0 * n / k));
    std::printf("POINTS %.10f\n", score);
    return 0;
}
