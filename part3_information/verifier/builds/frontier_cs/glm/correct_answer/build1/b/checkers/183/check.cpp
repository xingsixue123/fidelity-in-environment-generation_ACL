#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <vector>

using namespace std;

static bool parse_selection(istream &in, int n, const vector<vector<int>> &adj,
                            long long &selected_count) {
    selected_count = 0;
    vector<char> selected(n, 0);
    for (int vertex = 0; vertex < n; ++vertex) {
        long long bit;
        if (!(in >> bit) || bit < 0 || bit > 1) return false;
        if (bit == 1) {
            selected[vertex] = 1;
            ++selected_count;
        }
    }
    for (int vertex = 0; vertex < n; ++vertex) {
        if (!selected[vertex]) continue;
        for (int neighbor : adj[vertex]) {
            if (selected[neighbor]) return false;
        }
    }
    in >> ws;
    return in.eof();
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    ifstream input(argv[1]), output(argv[2]), reference(argv[3]);
    int n = 0, m = 0;
    if (!input || !output || !reference || !(input >> n >> m) ||
        n < 2 || m < 1) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    vector<vector<int>> adj(n);
    for (int edge = 0; edge < m; ++edge) {
        int u = 0, v = 0;
        if (!(input >> u >> v) || u < 1 || v < 1 || u > n || v > n || u == v) {
            cout << "POINTS 0.000000000000\n";
            return 0;
        }
        --u; --v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    long long submitted_size = 0, reference_size = 0;
    if (!parse_selection(output, n, adj, submitted_size) ||
        !parse_selection(reference, n, adj, reference_size) ||
        reference_size <= 0) {
        cout << "POINTS 0.000000000000\n";
        return 0;
    }

    double ratio = (double)submitted_size / (double)reference_size;
    double lower = 60.0 * ratio;
    double points = lower <= 60.0
        ? max(0.0, lower)
        : min(100.0, 60.0 + log(ratio));
    cout << "POINTS " << fixed << setprecision(12) << points << '\n';
}
