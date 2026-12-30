#include <algorithm>
#include <fstream>
#include <iostream>
#include <cmath>
#include <numeric>
#include <queue>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>

using namespace std;

static void fail() {
    cout << "POINTS 0\n";
    exit(0);
}

int main(int argc, char **argv) {
    if (argc != 4) fail();
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) fail();
    int n;
    if (!(in >> n) || n < 4 || n > 100000) fail();
    vector<vector<int>> adj(n + 1);
    for (int v = 2; v <= n; ++v) {
        int parent;
        if (!(in >> parent) || parent < 1 || parent >= v) fail();
        adj[parent].push_back(v);
        adj[v].push_back(parent);
    }
    string extra;
    if (in >> extra) fail();

    vector<int> leaves;
    for (int v = 1; v <= n; ++v) if (adj[v].size() == 1) leaves.push_back(v);
    sort(leaves.begin(), leaves.end());
    set<pair<int,int>> requiredEdges;
    vector<int> parent(n + 1, 0);
    for (int v = 2; v <= n; ++v) parent[v] = adj[v][0];
    for (int v = 2; v <= n; ++v) requiredEdges.insert({min(parent[v], v), max(parent[v], v)});
    for (size_t i = 0; i < leaves.size(); ++i) {
        int u = leaves[i], v = leaves[(i + 1) % leaves.size()];
        requiredEdges.insert({min(u, v), max(u, v)});
    }

    long long k;
    if (!(out >> k) || k < 1 || k > 4LL * n) fail();
    vector<vector<int>> bags(k + 1);
    vector<vector<int>> occurrences(n + 1);
    for (int i = 1; i <= k; ++i) {
        int size;
        if (!(out >> size) || size < 0 || size > 4) fail();
        bags[i].reserve(size);
        for (int j = 0; j < size; ++j) {
            int value;
            if (!(out >> value) || value < 1 || value > n) fail();
            bags[i].push_back(value);
            occurrences[value].push_back(i);
        }
    }
    vector<pair<int,int>> newEdges;
    newEdges.reserve(max(0LL, k - 1));
    for (int i = 0; i + 1 < k; ++i) {
        int a, b;
        if (!(out >> a >> b) || a < 1 || a > k || b < 1 || b > k || a == b) fail();
        newEdges.push_back({a, b});
    }
    if (out >> extra) fail();

    vector<int> dsu(k + 1);
    iota(dsu.begin(), dsu.end(), 0);
    auto find = [&](int v) {
        while (dsu[v] != v) v = dsu[v] = dsu[dsu[v]];
        return v;
    };
    for (const auto &edge : newEdges) {
        int a = find(edge.first), b = find(edge.second);
        if (a == b) fail();
        dsu[a] = b;
    }
    int roots = 0;
    for (int i = 1; i <= k; ++i) if (find(i) == i) ++roots;
    if (roots != 1) fail();

    vector<vector<int>> induced(k + 1);
    vector<int> stamp(n + 1, 0), membership(k + 1, 0);
    int generation = 0;
    for (const auto &edge : newEdges) {
        int a = edge.first, b = edge.second;
        if (bags[a].size() > bags[b].size()) swap(a, b);
        ++generation;
        for (int value : bags[a]) membership[value] = generation;
        for (int value : bags[b]) if (membership[value] == generation) {
            induced[a].push_back(b);
            induced[b].push_back(a);
        }
    }
    vector<pair<int,int>> coveredPairs;
    coveredPairs.reserve(6 * k);
    for (int bag = 1; bag <= k; ++bag) {
        for (size_t a = 0; a < bags[bag].size(); ++a) {
            for (size_t b = a + 1; b < bags[bag].size(); ++b) {
                coveredPairs.push_back({min(bags[bag][a], bags[bag][b]), max(bags[bag][a], bags[bag][b])});
            }
        }
    }
    sort(coveredPairs.begin(), coveredPairs.end());
    for (const auto &edge : requiredEdges) {
        if (!binary_search(coveredPairs.begin(), coveredPairs.end(), edge)) fail();
    }
    for (int value = 1; value <= n; ++value) {
        if (occurrences[value].empty()) fail();
        unordered_map<int,int> occurrenceIndex;
        occurrenceIndex.reserve(occurrences[value].size() * 2);
        for (size_t i = 0; i < occurrences[value].size(); ++i) occurrenceIndex[occurrences[value][i]] = i;
        vector<int> parentOcc(occurrences[value].size(), -1);
        queue<int> q;
        parentOcc[0] = 0;
        q.push(occurrences[value][0]);
        while (!q.empty()) {
            int u = q.front(); q.pop();
            for (int bag : induced[u]) {
                auto it = occurrenceIndex.find(bag);
                if (it != occurrenceIndex.end() && parentOcc[it->second] == -1) {
                    parentOcc[it->second] = u; q.push(bag);
                }
            }
        }
        for (int reached : parentOcc) if (reached == -1) fail();
    }

    double x = k, reference = 3.0 * n;
    double lower = 60.0 * max(0.0, (5.0 * n - x) / (2.0 * n));
    double points = (lower <= 60.0) ? lower : min(100.0, 60.0 + log(reference / x));
    points = max(0.0, min(100.0, points));
    cout << "POINTS " << points << '\n';
    return 0;
}
