#include "../common.hpp"
using namespace std;
using checker::Reader;

struct Dsu {
    vector<int> parent;
    explicit Dsu(int n) : parent(n, -1) {}
    int find(int x) { return parent[x] < 0 ? x : parent[x] = find(parent[x]); }
    bool join(int a, int b) {
        a = find(a); b = find(b);
        if (a == b) return false;
        if (parent[a] > parent[b]) swap(a, b);
        parent[a] += parent[b]; parent[b] = a;
        return true;
    }
};

struct Bag {
    array<int,4> value{};
    int size = 0;
};

int main(int argc, char **argv) {
    try {
        if (argc < 3) return checker::finish(0);
        Reader input(argv[1]), output(argv[2]);
        int n;
        if (!input.integer(n) || n < 4) return checker::finish(0);
        vector<int> degree(n + 1);
        vector<pair<int,int>> required;
        required.reserve(2*n);
        for (int v = 2; v <= n; ++v) {
            int p;
            if (!input.integer(p) || p < 1 || p >= v) return checker::finish(0);
            required.push_back({p, v});
            ++degree[p]; ++degree[v];
        }
        vector<int> leaves;
        for (int v = 1; v <= n; ++v) if (degree[v] == 1) leaves.push_back(v);
        for (size_t i = 0; i < leaves.size(); ++i)
            required.push_back({leaves[i], leaves[(i+1)%leaves.size()]});
        unordered_set<uint64_t> missing;
        missing.reserve(required.size()*2);
        for (auto [a, b] : required) {
            if (a > b) swap(a, b);
            missing.insert((uint64_t)(uint32_t)a << 32 | (uint32_t)b);
        }
        int k;
        if (!output.integer(k) || k < 1 || k > 4*n)
            return checker::finish(0, "invalid K");
        vector<Bag> bags(k);
        vector<int> occurrences(n + 1), linked(n + 1);
        for (Bag &bag : bags) {
            if (!output.integer(bag.size) || bag.size < 0 || bag.size > 4)
                return checker::finish(0, "invalid bag size");
            for (int j = 0; j < bag.size; ++j) {
                if (!output.integer(bag.value[j]) || bag.value[j] < 1 || bag.value[j] > n)
                    return checker::finish(0, "invalid bag entry");
                for (int h = 0; h < j; ++h) if (bag.value[h] == bag.value[j])
                    return checker::finish(0, "duplicate bag entry");
                ++occurrences[bag.value[j]];
            }
            for (int i = 0; i < bag.size; ++i) for (int j = i+1; j < bag.size; ++j) {
                int a = min(bag.value[i], bag.value[j]), b = max(bag.value[i], bag.value[j]);
                missing.erase((uint64_t)(uint32_t)a << 32 | (uint32_t)b);
            }
        }
        if (!missing.empty()) return checker::finish(0, "uncovered city edge");
        Dsu dsu(k);
        vector<pair<int,int>> edges(k - 1);
        for (auto &[a, b] : edges) {
            if (!output.integer(a) || !output.integer(b) || a < 1 || a > k || b < 1 || b > k ||
                !dsu.join(a-1, b-1)) return checker::finish(0, "new graph is not a tree");
        }
        if (!output.finished()) return checker::finish(0, "trailing output");
        for (auto [a, b] : edges) {
            const Bag &u = bags[a-1], &v = bags[b-1];
            for (int i = 0; i < u.size; ++i) for (int j = 0; j < v.size; ++j)
                if (u.value[i] == v.value[j]) ++linked[u.value[i]];
        }
        for (int value = 1; value <= n; ++value)
            if (occurrences[value] == 0 || occurrences[value] != linked[value] + 1)
                return checker::finish(0, "a revolutionary set is empty or disconnected");
        long double low = 60.0L * max(0.0L, (5.0L*n-k)/(2.0L*n));
        return checker::finish(checker::logarithmic_minimize(k, 3LL*n, low));
    } catch (const exception &error) { return checker::finish(0, error.what()); }
      catch (...) { return checker::finish(0); }
}
