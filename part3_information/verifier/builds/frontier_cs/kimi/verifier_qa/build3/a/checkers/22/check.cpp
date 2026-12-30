#include "../common.hpp"
#include <numeric>
#include <unordered_set>
#include <vector>

struct DisjointSet {
    std::vector<int> parent;
    explicit DisjointSet(int n) : parent(n) { std::iota(parent.begin(), parent.end(), 0); }
    int root(int value) { while (parent[value] != value) { parent[value] = parent[parent[value]]; value = parent[value]; } return value; }
    bool join(int a, int b) { a = root(a); b = root(b); if (a == b) return false; parent[a] = b; return true; }
};
static unsigned long long edge_code(int a, int b) {
    if (a > b) std::swap(a,b);
    return (static_cast<unsigned long long>(a) << 32) | static_cast<unsigned>(b);
}
int main(int argc, char **argv) {
    if (argc < 3) return points(0);
    FILE *input_file = std::fopen(argv[1], "rb");
    long long n_value;
    if (!input_file || std::fscanf(input_file, "%lld", &n_value) != 1 || n_value < 4 || n_value > 100000) return points(0);
    int n = n_value;
    std::vector<int> original_parent(n + 1), degree(n + 1);
    std::unordered_set<unsigned long long> required;
    required.reserve(2 * n);
    for (int vertex = 2; vertex <= n; ++vertex) {
        if (std::fscanf(input_file, "%d", &original_parent[vertex]) != 1) { std::fclose(input_file); return points(0); }
        ++degree[original_parent[vertex]]; ++degree[vertex];
        required.insert(edge_code(original_parent[vertex], vertex));
    }
    std::fclose(input_file);
    std::vector<int> leaves;
    for (int vertex = 1; vertex <= n; ++vertex) if (degree[vertex] == 1) leaves.push_back(vertex);
    for (size_t i = 0; i < leaves.size(); ++i) required.insert(edge_code(leaves[i], leaves[(i + 1) % leaves.size()]));
    TokenReader output(argv[2]);
    long long k_value;
    if (!output.integer(k_value) || k_value < 1 || k_value > 4LL * n) return points(0);
    int k = k_value;
    std::vector<std::vector<int>> occurrences(n + 1);
    for (int bag = 1; bag <= k; ++bag) {
        long long size;
        if (!output.integer(size) || size < 0 || size > 100) return points(0);
        std::vector<int> elements;
        for (long long i = 0; i < size; ++i) {
            long long element;
            if (!output.integer(element) || element < 1 || element > n) return points(0);
            if (std::find(elements.begin(), elements.end(), static_cast<int>(element)) == elements.end()) elements.push_back(element);
        }
        if (elements.size() > 4) return points(0);
        for (int element : elements) occurrences[element].push_back(bag);
        for (size_t i = 0; i < elements.size(); ++i) for (size_t j = i + 1; j < elements.size(); ++j) required.erase(edge_code(elements[i], elements[j]));
    }
    if (!required.empty()) return points(0);
    std::vector<std::vector<int>> tree(k + 1);
    DisjointSet components(k + 1);
    for (int edge = 0; edge < k - 1; ++edge) {
        long long a, b;
        if (!output.integer(a) || !output.integer(b) || a < 1 || b < 1 || a > k || b > k || a == b || !components.join(a,b)) return points(0);
        tree[a].push_back(b); tree[b].push_back(a);
    }
    if (!output.finished()) return points(0);
    for (int vertex = 1; vertex <= n; ++vertex) if (occurrences[vertex].empty()) return points(0);
    std::vector<int> parent(k + 1), depth(k + 1), order;
    order.reserve(k);
    parent[1] = 1;
    for (size_t index = 0; index < order.size() || index == 0; ++index) {
        if (index == 0) order.push_back(1);
        int vertex = order[index];
        for (int next : tree[vertex]) if (next != parent[vertex]) { parent[next] = vertex; depth[next] = depth[vertex] + 1; order.push_back(next); }
        if (index + 1 == order.size() && index + 1 == k) break;
    }
    if (static_cast<int>(order.size()) != k) return points(0);
    int logarithm = 1;
    while ((1 << logarithm) <= k) ++logarithm;
    std::vector<std::vector<int>> up(logarithm, std::vector<int>(k + 1));
    up[0] = parent;
    for (int level = 1; level < logarithm; ++level) for (int vertex = 1; vertex <= k; ++vertex) up[level][vertex] = up[level - 1][up[level - 1][vertex]];
    auto lca = [&](int a, int b) {
        if (depth[a] < depth[b]) std::swap(a,b);
        int difference = depth[a] - depth[b];
        for (int level = 0; level < logarithm; ++level) if (difference & (1 << level)) a = up[level][a];
        if (a == b) return a;
        for (int level = logarithm - 1; level >= 0; --level) if (up[level][a] != up[level][b]) { a = up[level][a]; b = up[level][b]; }
        return parent[a];
    };
    auto distance = [&](int a, int b) { return depth[a] + depth[b] - 2 * depth[lca(a,b)]; };
    std::vector<int> tin(k + 1), tout(k + 1), euler;
    euler.reserve(k);
    std::vector<std::pair<int,int>> traversal = {{1,0}};
    int timer = 0;
    while (!traversal.empty()) {
        int vertex = traversal.back().first;
        int &child = traversal.back().second;
        if (child == 0) { tin[vertex] = timer; euler.push_back(vertex); ++timer; }
        if (child < static_cast<int>(tree[vertex].size())) {
            int next = tree[vertex][child++];
            if (next != parent[vertex]) traversal.push_back({next,0});
        } else { tout[vertex] = timer; traversal.pop_back(); }
    }
    std::vector<std::vector<int>> by_tin(k);
    for (int vertex = 1; vertex <= k; ++vertex) by_tin[tin[vertex]].push_back(vertex);
    std::vector<int> rank(k + 1);
    for (int index = 0; index < k; ++index) rank[euler[index]] = index;
    for (int label = 1; label <= n; ++label) {
        auto &nodes = occurrences[label];
        std::sort(nodes.begin(), nodes.end(), [&](int a, int b) { return rank[a] < rank[b]; });
        long long tour = 0;
        for (size_t i = 0; i < nodes.size(); ++i) tour += distance(nodes[i], nodes[(i + 1) % nodes.size()]);
        if (tour / 2 + 1 != static_cast<long long>(nodes.size())) return points(0);
    }
    double low = 60.0 * std::max(0.0, static_cast<double>(5LL * n - k) / (2.0 * n));
    return points(minimizing_score(k, 3.0 * n, low));
}
