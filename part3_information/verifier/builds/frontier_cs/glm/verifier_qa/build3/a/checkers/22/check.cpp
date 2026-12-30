#include "../scoring.hpp"
#include <algorithm>
#include <fstream>
#include <numeric>
#include <set>
#include <tuple>
#include <unordered_map>
#include <vector>

using namespace std;

struct DSU {
    vector<long long> parent;
    DSU(long long n) : parent(n) { iota(parent.begin(), parent.end(), 0); }
    long long find(long long x) { return parent[x] == x ? x : parent[x] = find(parent[x]); }
    bool unite(long long a, long long b) {
        a = find(a); b = find(b);
        if (a == b) return false;
        parent[b] = a;
        return true;
    }
};

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]), output(argv[2]);
        if (!input || !output) throw GraderError("cannot open input/output");
        Reader in(input, 4 << 20), out(output, 128 << 20);
        long long n = in.next_ll(4, 100000);
        vector<long long> parent(n + 1), degree(n + 1, 0);
        vector<pair<long long,long long>> tree_edges;
        for (long long vertex = 2; vertex <= n; vertex++) {
            parent[vertex] = in.next_ll(1, vertex - 1);
            tree_edges.push_back({min(parent[vertex], vertex), max(parent[vertex], vertex)});
            degree[parent[vertex]]++; degree[vertex]++;
        }
        sort(tree_edges.begin(), tree_edges.end());
        vector<long long> leaves;
        for (long long vertex = 1; vertex <= n; vertex++) if (degree[vertex] == 1) leaves.push_back(vertex);
        if (leaves.size() < 2) throw GraderError("input has too few leaves");
        vector<pair<long long,long long>> required_edges = tree_edges;
        long long tree_edge_count = (long long)tree_edges.size();
        for (size_t i = 0; i < leaves.size(); i++) {
            long long a = leaves[i], b = leaves[(i + 1) % leaves.size()];
            if (a > b) swap(a, b);
            if (find(tree_edges.begin(), tree_edges.end(), make_pair(a,b)) != tree_edges.end()) continue;
            required_edges.push_back({a, b});
        }
        for (auto& edge : required_edges) if (edge.first > edge.second) swap(edge.first, edge.second);
        sort(required_edges.begin(), required_edges.end());
        vector<pair<long long,long long>> deduplicated_edges;
        for (const auto& edge : required_edges) {
            if (deduplicated_edges.empty() || deduplicated_edges.back() != edge) deduplicated_edges.push_back(edge);
        }
        required_edges.swap(deduplicated_edges);
        if (false) {
            throw GraderError("duplicate required edge");
        }

        long long k = out.next_ll(1, 4 * n);
        vector<vector<long long>> bags(k);
        vector<char> edge_covered(required_edges.size(), 0);
        vector<vector<long long>> new_adj(k + 1);
        vector<long long> new_degree(k + 1, 0);
        vector<pair<long long,long long>> covered_edges;
        for (long long bag_id = 0; bag_id < k; bag_id++) {
            long long listed = out.next_ll(0, 1024);
            set<long long> elements;
            for (long long j = 0; j < listed; j++) {
                long long value = out.next_ll(1, n);
                elements.insert(value);
            }
            if (elements.size() > 4) throw OutputError("bag has more than four elements");
            bags[bag_id] = vector<long long>(elements.begin(), elements.end());
            for (size_t a = 0; a < bags[bag_id].size(); a++) {
                for (size_t b = a + 1; b < bags[bag_id].size(); b++) {
                    auto edge = make_pair(bags[bag_id][a], bags[bag_id][b]);
                    if (edge.first > edge.second) swap(edge.first, edge.second);
                    auto it = lower_bound(required_edges.begin(), required_edges.end(), edge);
                    if (it != required_edges.end() && *it == edge) edge_covered[it - required_edges.begin()] = 1;
                }
            }
        }
        for (long long i = 0; i < k - 1; i++) {
            long long a = out.next_ll(1, k), b = out.next_ll(1, k);
            if (a == b) throw OutputError("self edge in new tree");
            if (a > b) swap(a, b);
            if (binary_search(covered_edges.begin(), covered_edges.end(), make_pair(a,b))) throw OutputError("duplicate new-tree edge");
            covered_edges.push_back({a,b});
            new_adj[a].push_back(b); new_adj[b].push_back(a);
            new_degree[a]++; new_degree[b]++;
        }
        sort(covered_edges.begin(), covered_edges.end());
        out.expect_eof();
        for (long long i = 0; i < (long long)required_edges.size(); i++) {
            if (!edge_covered[i]) {
                throw OutputError("required edge not covered");
            }
        }
        DSU dsu(k + 1);
        long long components = k;
        for (long long a = 1; a <= k; a++) {
            for (long long b : new_adj[a]) if (a < b && dsu.unite(a, b)) components--;
        }
        if (k != 0 && components != 1) throw OutputError("new graph is not a tree");
        if (k == 1 && new_degree[1] != 0) throw OutputError("new graph is not a tree");

        vector<vector<long long>> containing(n + 1);
        for (long long bag_id = 0; bag_id < k; bag_id++) {
            for (long long value : bags[bag_id]) containing[value].push_back(bag_id + 1);
        }
        vector<long long> visited(k + 1, 0);
        long long stamp = 0;
        vector<long long> stack;
        for (long long value = 1; value <= n; value++) {
            const auto& revolutionary_set = containing[value];
            if (revolutionary_set.empty()) throw OutputError("original vertex not covered");
            stamp++;
            for (long long vertex : revolutionary_set) {
                if (visited[vertex] == stamp) throw OutputError("duplicate element in revolutionary set");
                visited[vertex] = stamp;
            }
            stack.clear();
            stack.push_back(revolutionary_set[0]);
            long long reached = 0;
            while (!stack.empty()) {
                long long vertex = stack.back(); stack.pop_back(); reached++;
                for (long long next : new_adj[vertex]) {
                    if (visited[next] != stamp) {
                        visited[next] = stamp;
                        stack.push_back(next);
                    }
                }
            }
            if (reached != (long long)revolutionary_set.size()) throw OutputError("revolutionary set not connected");
        }

        double low = 60.0 * max(0.0, (5.0 * n - k) / (2.0 * n));
        double points;
        if (k == 0) points = 100;
        else if (low <= 60) points = low;
        else points = min(100.0, 60.0 + log((3.0 * n) / k));
        print_points(points);
    } catch (const OutputError& e) {
        cerr << "invalid: " << e.what() << '\n';
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
