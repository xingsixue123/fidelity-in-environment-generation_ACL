#include <bits/stdc++.h>
using namespace std;

int main(int argc, char **argv) {
    double points = 0;
    try {
        if (argc != 4) throw 0;
        ifstream input(argv[1]);
        int n, m;
        if (!(input >> n >> m) || n < 1 || m < 0) throw 0;
        vector<pair<int,int>> edges;
        edges.reserve(m);
        for (int i = 0; i < m; ++i) {
            int u, v;
            if (!(input >> u >> v) || u < 1 || u > n || v < 1 || v > n) throw 0;
            if (u > v) swap(u, v);
            edges.push_back({u - 1, v - 1});
        }
        sort(edges.begin(), edges.end());
        edges.erase(unique(edges.begin(), edges.end()), edges.end());
        ifstream reference_file(argv[3]);
        long long reference;
        if (!(reference_file >> reference) || reference <= 0) throw 0;
        ifstream output(argv[2]);
        vector<unsigned char> selected(n);
        long long count = 0;
        string token;
        for (int i = 0; i < n; ++i) {
            if (!(output >> token) || token.size() > 1 || (token[0] != '0' && token[0] != '1')) throw 0;
            selected[i] = token[0] - '0';
            count += selected[i];
        }
        if (output >> token) throw 0;
        for (auto [u, v] : edges)
            if (selected[u] && selected[v]) throw 0;
        double low = 60.0 * count / reference;
        points = low <= 60 ? max(0.0, low) : min(100.0, 60.0 + log((double)count / reference));
    } catch (...) { points = 0; }
    printf("POINTS %.6f\n", points);
    return 0;
}
