#include "../common.hpp"

#include <vector>

using checker::Tokens;

int main(int argc, char** argv) {
    if (argc < 4) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n, m;
    if (!(input >> n >> m)) return checker::reject("input");
    std::vector<std::pair<int, int>> edges(m);
    for (auto& edge : edges) input >> edge.first >> edge.second;
    std::ifstream referenceFile(argv[3]);
    long long reference;
    if (!(referenceFile >> reference) || reference <= 0) return checker::reject("reference");
    Tokens output(argv[2]);
    std::vector<unsigned char> selected(n + 1, 0);
    long long size = 0;
    for (int i = 1; i <= n; ++i) {
        int x;
        if (!output.integer(x) || (x != 0 && x != 1)) return checker::reject("selection");
        selected[i] = static_cast<unsigned char>(x);
        size += x;
    }
    if (!output.done()) return checker::reject("trailing content");
    for (const auto& [u, v] : edges) {
        if (selected[u] && selected[v]) return checker::reject("selected edge");
    }
    long double lower = 60.0L * size / reference;
    return checker::award(checker::logarithmicScore(size, reference, lower, true));
}
