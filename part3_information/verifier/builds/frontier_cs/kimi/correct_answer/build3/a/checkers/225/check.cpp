#include "../common.hpp"
using namespace std;
using checker::Reader;

static uint64_t mix(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

struct Node {
    uint64_t first = 0, second = 0;
    int minimum = 0, maximum = 0;
    uint32_t size = 0;
};

struct Query {
    uint64_t first, second;
    uint32_t size;
};

int main(int argc, char **argv) {
    try {
        if (argc < 3) return checker::finish(0);
        Reader input(argv[1]), output(argv[2]);
        int n, q;
        if (!input.integer(n) || !input.integer(q) || n < 1 || n > 4096 || q < 1)
            return checker::finish(0);
        vector<int> a(n + 1);
        vector<uint64_t> prefixFirst(n + 1), prefixSecond(n + 1);
        for (int i = 1; i <= n; ++i) {
            if (!input.integer(a[i])) return checker::finish(0);
            prefixFirst[i] = prefixFirst[i-1] + mix(a[i] * 2 + 17);
            prefixSecond[i] = prefixSecond[i-1] + mix(a[i] * 2 + 1000003);
        }
        vector<Query> queries(q);
        for (Query &query : queries) {
            int l, r;
            if (!input.integer(l) || !input.integer(r) || l < 1 || r > n || l > r)
                return checker::finish(0);
            query.first = prefixFirst[r] - prefixFirst[l-1];
            query.second = prefixSecond[r] - prefixSecond[l-1];
            query.size = r-l+1;
        }
        int count;
        if (!output.integer(count) || count < n || count > 2200000)
            return checker::finish(0, "invalid set count");
        vector<Node> nodes;
        nodes.reserve(count + 1);
        nodes.push_back({});
        for (int i = 1; i <= n; ++i) {
            Node node;
            node.first = mix(a[i] * 2 + 17);
            node.second = mix(a[i] * 2 + 1000003);
            node.minimum = node.maximum = a[i];
            node.size = 1;
            nodes.push_back(node);
        }
        for (int id = n + 1; id <= count; ++id) {
            int u, v;
            if (!output.integer(u) || !output.integer(v) || u < 1 || v < 1 || u >= id || v >= id)
                return checker::finish(0, "invalid merge reference");
            const Node &left = nodes[u], &right = nodes[v];
            if (left.maximum >= right.minimum || left.size + right.size > (uint32_t)n)
                return checker::finish(0, "infeasible merge");
            Node node;
            node.first = left.first + right.first;
            node.second = left.second + right.second;
            node.minimum = left.minimum;
            node.maximum = right.maximum;
            node.size = left.size + right.size;
            nodes.push_back(node);
        }
        for (const Query &query : queries) {
            int id;
            if (!output.integer(id) || id < 1 || id > count)
                return checker::finish(0, "invalid answer id");
            const Node &node = nodes[id];
            if (node.size != query.size || node.first != query.first || node.second != query.second)
                return checker::finish(0, "required set does not match");
        }
        if (!output.finished()) return checker::finish(0, "trailing output");
        long double low = 100.0L * (1.0L - (long double)count / 2200000);
        return checker::finish(checker::logarithmic_minimize(count, 880000, low));
    } catch (const exception &error) { return checker::finish(0, error.what()); }
      catch (...) { return checker::finish(0); }
}
