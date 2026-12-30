#include "../common.hpp"
using namespace std;
using checker::Reader;

int main(int argc, char **argv) {
    try {
        if (argc < 3) return checker::finish(0, "missing arguments");
        Reader input(argv[1]), output(argv[2]);
        long long scenarios;
        if (!input.integer(scenarios) || scenarios <= 0 || scenarios > 100000)
            return checker::finish(0, "bad input");
        double total = 0;
        for (long long test = 0; test < scenarios; ++test) {
            int n, m;
            if (!input.integer(n) || !input.integer(m) || n < 1 || n > 40 || m < 0)
                return checker::finish(0, "bad scenario");
            vector<vector<unsigned char>> adjacent(n + 1, vector<unsigned char>(n + 1));
            for (int i = 0; i < m; ++i) {
                int a, b;
                if (!input.integer(a) || !input.integer(b) || a < 1 || b > n || a >= b)
                    return checker::finish(0, "bad edge");
                adjacent[a][b] = adjacent[b][a] = 1;
            }
            int k;
            if (!output.integer(k) || k < 1 || k > 240)
                return checker::finish(0, "invalid map dimension");
            vector<int> lengths(k);
            for (int &length : lengths)
                if (!output.integer(length) || length != k)
                    return checker::finish(0, "map is not square");
            vector<vector<int>> cells(k, vector<int>(k));
            vector<unsigned char> present(n + 1);
            for (int r = 0; r < k; ++r) for (int c = 0; c < k; ++c) {
                if (!output.integer(cells[r][c]) || cells[r][c] < 1 || cells[r][c] > n)
                    return checker::finish(0, "invalid color");
                present[cells[r][c]] = 1;
            }
            for (int color = 1; color <= n; ++color)
                if (!present[color]) return checker::finish(0, "missing color");
            auto seenAdjacent = adjacent;
            for (int r = 0; r < k; ++r) for (int c = 0; c < k; ++c) {
                for (auto [dr, dc] : {pair<int,int>{1,0}, {0,1}}) {
                    int rr = r + dr, cc = c + dc;
                    if (rr >= k || cc >= k) continue;
                    int a = cells[r][c], b = cells[rr][cc];
                    if (a != b && !adjacent[a][b])
                        return checker::finish(0, "forbidden adjacency");
                    if (a != b) seenAdjacent[a][b] = seenAdjacent[b][a] = 1;
                }
            }
            for (int a = 1; a <= n; ++a) for (int b = a + 1; b <= n; ++b)
                if (adjacent[a][b] && !seenAdjacent[a][b])
                    return checker::finish(0, "missing required adjacency");
            long double low = 60.0L * max(0.0L, (6.0L - (long double)k / n) / 4.5L);
            double points;
            if (low <= 60) points = low;
            else points = min(100.0L, 60.0L + log(1.5L * n / k));
            total += points;
        }
        if (!output.finished()) return checker::finish(0, "trailing output");
        return checker::finish(total / scenarios);
    } catch (const exception &error) {
        return checker::finish(0, error.what());
    } catch (...) { return checker::finish(0); }
}
