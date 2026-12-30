#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <vector>

using namespace std;

static void fail() {
    cout << "POINTS 0\n";
    exit(0);
}

template<class T>
static bool readValue(ifstream &in, T &value) {
    return static_cast<bool>(in >> value);
}

int main(int argc, char **argv) {
    if (argc != 4) fail();
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) fail();

    int scenarios;
    if (!readValue(in, scenarios) || scenarios != 1) fail();

    int n, m;
    if (!readValue(in, n) || !readValue(in, m) || n < 1 || n > 40 || m < 0) fail();
    vector<pair<int,int>> edges;
    set<pair<int,int>> edgeSet;
    for (int i = 0; i < m; ++i) {
        int a, b;
        if (!readValue(in, a) || !readValue(in, b) || a < 1 || b > n || a >= b) fail();
        if (!edgeSet.insert({a, b}).second) fail();
        edges.push_back({a, b});
    }

    long long p;
    if (!(out >> p) || p < 1 || p > 240) fail();
    for (int i = 0; i < p; ++i) {
        long long rowLength;
        if (!(out >> rowLength) || rowLength != p) fail();
    }
    vector<vector<int>> grid(p, vector<int>(p));
    for (int i = 0; i < p; ++i) {
        for (int j = 0; j < p; ++j) {
            if (!(out >> grid[i][j]) || grid[i][j] < 1 || grid[i][j] > n) fail();
        }
    }
    string extra;
    if (out >> extra) fail();

    vector<char> seen(n + 1, 0);
    for (const auto &row : grid) for (int v : row) seen[v] = 1;
    for (int v = 1; v <= n; ++v) if (!seen[v]) fail();

    for (int i = 0; i < p; ++i) {
        for (int j = 0; j < p; ++j) {
            if (j + 1 < p && grid[i][j] != grid[i][j + 1]) {
                int a = min(grid[i][j], grid[i][j + 1]);
                int b = max(grid[i][j], grid[i][j + 1]);
                if (!edgeSet.count({a, b})) fail();
            }
            if (i + 1 < p && grid[i][j] != grid[i + 1][j]) {
                int a = min(grid[i][j], grid[i + 1][j]);
                int b = max(grid[i][j], grid[i + 1][j]);
                if (!edgeSet.count({a, b})) fail();
            }
        }
    }
    for (const auto &edge : edges) {
        bool found = false;
        for (int i = 0; i < p && !found; ++i) {
            for (int j = 0; j < p && !found; ++j) {
                if (j + 1 < p && ((grid[i][j] == edge.first && grid[i][j + 1] == edge.second) ||
                                  (grid[i][j] == edge.second && grid[i][j + 1] == edge.first))) found = true;
                if (i + 1 < p && ((grid[i][j] == edge.first && grid[i + 1][j] == edge.second) ||
                                  (grid[i][j] == edge.second && grid[i + 1][j] == edge.first))) found = true;
            }
        }
        if (!found) fail();
    }

    double x = p, reference = 1.5 * n;
    double lower = 60.0 * max(0.0, (6.0 - x / n) / 4.5);
    double points;
    if (lower <= 60.0) points = lower;
    else points = min(100.0, 60.0 + log(reference / x));
    points = max(0.0, min(100.0, points));
    cout << "POINTS " << points << '\n';
}
