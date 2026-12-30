#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string>
#include <unordered_set>
#include <vector>

static bool fail() {
    std::cout << "POINTS 0\n";
    return false;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        std::cout << "POINTS 0\n";
        return 0;
    }
    std::ifstream in(argv[1]), out(argv[2]), ref(argv[3]);
    if (!in || !out || !ref) return fail();

    long long n, edge_count;
    if (!(in >> n >> edge_count) || n < 2 || edge_count < 1) return fail();
    if (edge_count > 500000) return fail();

    std::vector<std::vector<int>> adjacency(n + 1);
    for (long long i = 0; i < edge_count; ++i) {
        int u, v;
        if (!(in >> u >> v) || u < 1 || u > n || v < 1 || v > n || u == v)
            return fail();
        adjacency[u].push_back(v);
        adjacency[v].push_back(u);
    }

    std::vector<char> selected(n + 1, 0);
    for (long long i = 1; i <= n; ++i) {
        int value;
        if (!(out >> value) || (value != 0 && value != 1)) return fail();
        selected[i] = (char)value;
    }
    std::string extra;
    if (out >> extra) return fail();

    long long size = 0;
    for (int u = 1; u <= n; ++u) {
        if (!selected[u]) continue;
        ++size;
        for (int v : adjacency[u]) {
            if (selected[v]) return fail();
        }
    }

    long long reference = 0;
    if (!(ref >> reference) || reference <= 0) return fail();

    long double points;
    long double lower = 60.0L * size / reference;
    if (lower <= 60.0L) {
        points = std::max(0.0L, lower);
    } else {
        points = std::min(100.0L,
                          60.0L + std::log((long double)size / reference));
    }
    std::cout << std::fixed << std::setprecision(12) << "POINTS "
              << (double)points << '\n';
    return 0;
}
