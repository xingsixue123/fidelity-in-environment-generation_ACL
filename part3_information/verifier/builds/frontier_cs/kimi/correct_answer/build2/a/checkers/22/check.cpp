#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;

static uint64_t edge_key(int a, int b) {
    if (a > b) swap(a,b);
    return (uint64_t(uint32_t(a)) << 32) | uint32_t(b);
}

int main(int argc, char **argv) {
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    struct stat st;
    if (stat(argv[2], &st) != 0 || st.st_size > 67108864) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    int n;
    if (!(in >> n)) { cout << "POINTS 0\n"; return 0; }
    vector<int> degree(n+1,0);
    vector<uint64_t> required;
    required.reserve(2*n);
    for (int i = 2; i <= n; ++i) {
        int p; in >> p;
        ++degree[p]; ++degree[i];
        required.push_back(edge_key(p,i));
    }
    vector<int> leaves;
    for (int i = 1; i <= n; ++i) if (degree[i] == 1) leaves.push_back(i);
    for (int i = 0; i < int(leaves.size()); ++i)
        required.push_back(edge_key(leaves[i], leaves[(i+1)%leaves.size()]));
    sort(required.begin(), required.end());
    required.erase(unique(required.begin(), required.end()), required.end());
    unordered_map<uint64_t,int> edge_id;
    edge_id.reserve(required.size()*2);
    for (int i = 0; i < int(required.size()); ++i) edge_id[required[i]] = i;
    vector<char> covered(required.size(),0);

    ifstream out(argv[2]);
    long long kll;
    if (!(out >> kll) || kll < 1 || kll > 4LL*n) { cout << "POINTS 0\n"; return 0; }
    int k = int(kll);
    vector<array<int,4>> bag(k);
    vector<unsigned char> size(k);
    vector<int> occurrence(n+1,0), roots(n+1,0);
    for (int i = 0; i < k; ++i) {
        int s;
        if (!(out >> s) || s < 0 || s > 4) { cout << "POINTS 0\n"; return 0; }
        size[i] = s;
        for (int j = 0; j < s; ++j) {
            if (!(out >> bag[i][j]) || bag[i][j] < 1 || bag[i][j] > n) { cout << "POINTS 0\n"; return 0; }
            for (int z = 0; z < j; ++z) if (bag[i][z] == bag[i][j]) { cout << "POINTS 0\n"; return 0; }
            ++occurrence[bag[i][j]];
        }
        for (int a = 0; a < s; ++a) for (int b = a+1; b < s; ++b) {
            auto it = edge_id.find(edge_key(bag[i][a],bag[i][b]));
            if (it != edge_id.end()) covered[it->second] = 1;
        }
    }
    for (int i = 1; i <= n; ++i) if (!occurrence[i]) { cout << "POINTS 0\n"; return 0; }
    for (char c : covered) if (!c) { cout << "POINTS 0\n"; return 0; }

    vector<int> dsu(k), rank(k,0);
    iota(dsu.begin(),dsu.end(),0);
    function<int(int)> find = [&](int x) { while (dsu[x] != x) x = dsu[x] = dsu[dsu[x]]; return x; };
    vector<vector<int>> tree(k);
    for (int i = 0; i < k-1; ++i) {
        int a,b;
        if (!(out >> a >> b) || a < 1 || a > k || b < 1 || b > k || a == b) { cout << "POINTS 0\n"; return 0; }
        --a; --b;
        int ra = find(a), rb = find(b);
        if (ra == rb) { cout << "POINTS 0\n"; return 0; }
        if (rank[ra] < rank[rb]) swap(ra,rb);
        dsu[rb] = ra;
        if (rank[ra] == rank[rb]) ++rank[ra];
        tree[a].push_back(b); tree[b].push_back(a);
    }
    string extra;
    if (out >> extra || find(0) != find(k-1)) { cout << "POINTS 0\n"; return 0; }
    vector<int> parent(k,-2), order;
    order.reserve(k);
    parent[0] = -1;
    order.push_back(0);
    for (int at = 0; at < int(order.size()); ++at) {
        int u = order[at];
        for (int v : tree[u]) if (parent[v] == -2) { parent[v] = u; order.push_back(v); }
    }
    if (int(order.size()) != k) { cout << "POINTS 0\n"; return 0; }
    auto contains = [&](int u, int value) {
        for (int j = 0; j < size[u]; ++j) if (bag[u][j] == value) return true;
        return false;
    };
    for (int u = 0; u < k; ++u) for (int j = 0; j < size[u]; ++j) {
        int value = bag[u][j];
        if (parent[u] == -1 || !contains(parent[u],value)) ++roots[value];
    }
    for (int i = 1; i <= n; ++i) if (roots[i] != 1) { cout << "POINTS 0\n"; return 0; }

    double low = 60.0 * max(0.0, (5.0*n-k)/(2.0*n));
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(3.0*n/k));
    cout << setprecision(12) << "POINTS " << points << '\n';
}
