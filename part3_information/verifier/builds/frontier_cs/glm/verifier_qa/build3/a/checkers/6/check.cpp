#include "../scoring.hpp"
#include <iostream>
#include <map>
#include <unordered_set>
#include <vector>

using namespace std;

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]);
        ifstream output(argv[2]);
        if (!input || !output) throw GraderError("cannot open input/output");
        Reader in(input, 1 << 22), out(output, 64 << 20);

        long long scenarios = in.next_ll(0, 1000);
        if (scenarios != 1) throw GraderError("unsupported scenario count");
        long long n = in.next_ll(1, 40);
        long long m = in.next_ll(0, n * (n - 1) / 2);
        map<pair<long long,long long>,long long> edges;
        vector<pair<long long,long long>> edge_list;
        for (long long i = 0; i < m; i++) {
        long long a = in.next_ll(1, n), b = in.next_ll(1, n);
            if (a >= b) throw GraderError("bad input edge");
            if (edges.emplace(make_pair(a,b), (long long)edge_list.size()).second) edge_list.push_back({a, b});
        }

        long long k = out.next_ll(1, 240);
        for (long long i = 0; i < k; i++) {
            if (out.next_ll() != k) throw OutputError("bad row-length line");
        }
        vector<vector<int>> grid(k, vector<int>(k));
        vector<long long> count(n + 1, 0);
        for (long long r = 0; r < k; r++) {
            for (long long c = 0; c < k; c++) {
                long long color = out.next_ll(1, n);
                grid[r][c] = (int)color;
                count[color]++;
            }
        }
        out.expect_eof();
        for (int color = 1; color <= n; color++) {
            if (!count[color]) throw OutputError("missing color");
        }
        vector<char> have(m + 1, 0);
        for (long long r = 0; r < k; r++) {
            for (long long c = 0; c < k; c++) {
                if (c + 1 < k && grid[r][c] != grid[r][c+1]) {
                    long long a = min(grid[r][c], grid[r][c+1]);
                    long long b = max(grid[r][c], grid[r][c+1]);
                    auto it = edges.find({a, b});
                    if (it == edges.end()) throw OutputError("unauthorized adjacency");
                    have[it->second] = 1;
                }
                if (r + 1 < k && grid[r][c] != grid[r+1][c]) {
                    long long a = min(grid[r][c], grid[r+1][c]);
                    long long b = max(grid[r][c], grid[r+1][c]);
                    auto it = edges.find({a, b});
                    if (it == edges.end()) throw OutputError("unauthorized adjacency");
                    have[it->second] = 1;
                }
            }
        }
        for (long long i = 0; i < (long long)edge_list.size(); i++) {
            if (!have[i]) throw OutputError("missing adjacency");
        }
        print_points(lower_log_score((double)k, 1.5 * n));
    } catch (const OutputError& e) {
        cerr << "invalid: " << e.what() << '\n';
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
