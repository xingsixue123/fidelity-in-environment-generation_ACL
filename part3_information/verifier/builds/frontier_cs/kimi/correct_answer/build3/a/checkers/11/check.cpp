#include "../common.hpp"
using namespace std;
using checker::Reader;

int main(int argc, char **argv) {
    try {
        if (argc < 3) return checker::finish(0);
        Reader input(argv[1]), output(argv[2]);
        int n, m;
        if (!input.integer(n) || !input.integer(m)) return checker::finish(0);
        vector<string> grid(n);
        for (auto &row : grid) if (!input.token(row)) return checker::finish(0);
        int sr, sc, er, ec;
        if (!input.integer(sr) || !input.integer(sc) || !input.integer(er) || !input.integer(ec))
            return checker::finish(0);
        --sr; --sc; --er; --ec;
        int blanks = 0;
        for (auto &row : grid) for (char ch : row) blanks += ch == '1';
        vector<unsigned char> reached(n * m);
        queue<pair<int,int>> todo;
        reached[sr * m + sc] = 1;
        todo.push({sr, sc});
        const int dr[4] = {-1, 0, 0, 1}, dc[4] = {0, -1, 1, 0};
        while (!todo.empty()) {
            auto [r, c] = todo.front(); todo.pop();
            for (int d = 0; d < 4; ++d) {
                int rr = r + dr[d], cc = c + dc[d];
                if (0 <= rr && rr < n && 0 <= cc && cc < m && grid[rr][cc] == '1' && !reached[rr*m+cc]) {
                    reached[rr*m+cc] = 1;
                    todo.push({rr, cc});
                }
            }
        }
        int reachedCount = accumulate(reached.begin(), reached.end(), 0);
        string moves;
        if (!output.token(moves)) moves.clear();
        if (moves == "-1") {
            if (!output.finished()) return checker::finish(0, "trailing output");
            bool impossible = reachedCount != blanks || !reached[er*m+ec];
            return checker::finish(impossible ? 100 : 0, impossible ? "" : "unjustified -1");
        }
        if (moves.size() > 1000000) return checker::finish(0, "walk too long");
        for (char move : moves) if (string("LRUD").find(move) == string::npos)
            return checker::finish(0, "invalid move");
        for (size_t i = 0; i < moves.size() / 2; ++i)
            if (moves[i] != moves[moves.size() - 1 - i])
                return checker::finish(0, "not a palindrome");
        vector<unsigned char> visited(n * m);
        int r = sr, c = sc;
        visited[r*m+c] = 1;
        for (char move : moves) {
            int d = move == 'U' ? 0 : move == 'L' ? 1 : move == 'R' ? 2 : 3;
            int rr = r + dr[d], cc = c + dc[d];
            if (0 <= rr && rr < n && 0 <= cc && cc < m && grid[rr][cc] == '1') r = rr, c = cc;
            visited[r*m+c] = 1;
        }
        if (r != er || c != ec) return checker::finish(0, "wrong exit");
        for (int i = 0; i < n * m; ++i)
            if (grid[i/m][i%m] == '1' && !visited[i]) return checker::finish(0, "unvisited cell");
        if (!output.finished()) return checker::finish(0, "trailing output");
        long long length = moves.size();
        long long baseline = 12LL * blanks * max(n, m);
        long double low = 60.0L * max(0.0L, 2.0L - (long double)length / baseline);
        double points = checker::logarithmic_minimize(length, baseline, low);
        return checker::finish(points);
    } catch (const exception &error) { return checker::finish(0, error.what()); }
      catch (...) { return checker::finish(0); }
}
