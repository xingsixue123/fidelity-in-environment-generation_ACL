#include <bits/stdc++.h>
using namespace std;

struct Reader {
    FILE *f;
    bool integer(int &x) {
        long long v = 0;
        int c;
        do { c = fgetc(f); if (c == EOF) return false; } while (isspace(c));
        if (!isdigit(c)) return false;
        do {
            if (v > 100000000) return false;
            v = v * 10 + c - '0';
            c = fgetc(f);
        } while (isdigit(c));
        if (c != EOF && !isspace(c)) return false;
        x = int(v);
        return true;
    }
    bool done() {
        int c;
        do c = fgetc(f); while (c != EOF && isspace(c));
        return c == EOF;
    }
};

int main(int argc, char **argv) {
    auto fail = [] { puts("POINTS 0"); return 0; };
    if (argc < 3) return fail();
    ifstream in(argv[1]);
    int n;
    if (!(in >> n)) return fail();
    vector<int> degree(n + 1);
    vector<pair<int,int>> required;
    required.reserve(2*n);
    for (int v = 2; v <= n; ++v) {
        int p; in >> p;
        ++degree[v]; ++degree[p];
        required.push_back({p,v});
    }
    vector<int> leaves;
    for (int v = 1; v <= n; ++v) if (degree[v] == 1) leaves.push_back(v);
    for (int i = 0; i < (int)leaves.size(); ++i)
        required.push_back({leaves[i], leaves[(i+1)%leaves.size()]});
    unordered_set<uint64_t> uncovered;
    uncovered.reserve(required.size()*2);
    auto key = [](int a, int b) {
        if (a > b) swap(a,b);
        return (uint64_t(a) << 32) | uint32_t(b);
    };
    for (auto [a,b] : required) uncovered.insert(key(a,b));
    FILE *f = fopen(argv[2], "rb");
    if (!f) return fail();
    Reader out{f};
    int k;
    if (!out.integer(k) || k < 1 || k > 4*n) { fclose(f); return fail(); }
    vector<array<int,4>> bags(k);
    vector<unsigned char> sizes(k);
    vector<int> occurrences(n + 1), matched(n + 1);
    for (int i = 0; i < k; ++i) {
        int sz;
        if (!out.integer(sz) || sz < 0) { fclose(f); return fail(); }
        for (int j = 0; j < sz; ++j) {
            int v;
            if (!out.integer(v) || v < 1 || v > n) { fclose(f); return fail(); }
            bool duplicate = false;
            for (int z = 0; z < sizes[i]; ++z) duplicate |= bags[i][z] == v;
            if (!duplicate) {
                if (sizes[i] == 4) { fclose(f); return fail(); }
                bags[i][sizes[i]++] = v;
                ++occurrences[v];
            }
        }
        for (int a = 0; a < sizes[i]; ++a) for (int b = a+1; b < sizes[i]; ++b)
            uncovered.erase(key(bags[i][a],bags[i][b]));
    }
    for (int v = 1; v <= n; ++v) if (!occurrences[v]) { fclose(f); return fail(); }
    vector<int> dsu(k), treeSize(k,1);
    iota(dsu.begin(), dsu.end(), 0);
    auto root = [&](int x) { while (dsu[x] != x) { dsu[x] = dsu[dsu[x]]; x = dsu[x]; } return x; };
    vector<array<int,4>> commonLabels(k-1);
    vector<array<unsigned char,4>> commonCounts(k-1);
    vector<unsigned char> commonSizes(k-1);
    for (int i = 0; i < k-1; ++i) {
        int a,b;
        if (!out.integer(a) || !out.integer(b) || a < 1 || a > k || b < 1 || b > k || a == b) {
            fclose(f); return fail();
        }
        --a; --b;
        int ra = root(a), rb = root(b);
        if (ra == rb) { fclose(f); return fail(); }
        if (treeSize[ra] < treeSize[rb]) swap(ra,rb);
        dsu[rb] = ra; treeSize[ra] += treeSize[rb];
        for (int x = 0; x < sizes[a]; ++x) for (int y = 0; y < sizes[b]; ++y)
            if (bags[a][x] == bags[b][y]) {
                int v = bags[a][x], at = 0;
                while (at < commonSizes[i] && commonLabels[i][at] != v) ++at;
                if (at == commonSizes[i]) commonLabels[i][commonSizes[i]++] = v;
                ++commonCounts[i][at];
            }
    }
    if (!out.done()) { fclose(f); return fail(); }
    fclose(f);
    for (int i = 0; i < k-1; ++i) for (int j = 0; j < commonSizes[i]; ++j)
        matched[commonLabels[i][j]] += commonCounts[i][j];
    for (int v = 1; v <= n; ++v) if (matched[v] != occurrences[v] - 1) return fail();
    if (!uncovered.empty()) return fail();
    double x = k, a = 3.0*n;
    double low = 60 * max(0.0, (5.0*n-x)/(2.0*n));
    double points = low <= 60 ? low : min(100.0, 60 + log(a/x));
    printf("POINTS %.10f\n", points);
}
