#include "../scoring.hpp"
#include <cctype>
#include <fstream>
#include <queue>
#include <string>
#include <vector>

using namespace std;

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]), output(argv[2]);
        if (!input || !output) throw GraderError("cannot open input/output");
        long long n, m, sr, sc, er, ec;
        input >> n >> m;
        if (n < 1 || n > 30 || m < 1 || m > 30) throw GraderError("bad input dimensions");
        vector<string> grid(n);
        vector<vector<char>> blank(n, vector<char>(m, 0));
        long long blanks = 0;
        for (long long r = 0; r < n; r++) {
            input >> grid[r];
            if ((long long)grid[r].size() != m) throw GraderError("bad input row");
            for (long long c = 0; c < m; c++) {
                if (grid[r][c] != '0' && grid[r][c] != '1') throw GraderError("bad input cell");
                blank[r][c] = grid[r][c] == '1';
                blanks += blank[r][c];
            }
        }
        input >> sr >> sc >> er >> ec;
        --sr; --sc; --er; --ec;
        if (!blank[sr][sc] || !blank[er][ec]) throw GraderError("bad input endpoints");

        const size_t output_limit = 2 << 20;
        string first_line, line;
        if (!getline(output, first_line)) first_line.clear();
        if (first_line.size() >= 2 && first_line.back() == '\r') first_line.pop_back();
        if (first_line.size() > 1000000) throw OutputError("move string too long");
        size_t bytes = first_line.size() + 1;
        while (getline(output, line)) {
            bytes += line.size() + 1;
            if (bytes > output_limit) throw OutputError("output too large");
            if (!line.empty() && line.back() == '\r') line.pop_back();
            for (unsigned char ch : line) if (!isspace(ch)) throw OutputError("extra content after moves");
        }

        if (first_line == "-1") {
            vector<vector<char>> component(n, vector<char>(m, 0));
            queue<pair<int,int>> q;
            q.push({(int)sr, (int)sc});
            component[sr][sc] = 1;
            int dx[] = {-1, 1, 0, 0}, dy[] = {0, 0, -1, 1};
            while (!q.empty()) {
                auto [r, c] = q.front(); q.pop();
                for (int d = 0; d < 4; d++) {
                    int nr = r + dx[d], nc = c + dy[d];
                    if (nr >= 0 && nr < n && nc >= 0 && nc < m && blank[nr][nc] && !component[nr][nc]) {
                        component[nr][nc] = 1;
                        q.push({nr, nc});
                    }
                }
            }
            if (component[er][ec]) throw OutputError("false impossibility certificate");
            print_points(100);
            return 0;
        }

        long long length = (long long)first_line.size();
        for (size_t i = 0, j = length - 1; i < length; i++, j--) {
            if (first_line[i] != first_line[j]) throw OutputError("moves are not a palindrome");
        }
        vector<vector<char>> visited(n, vector<char>(m, 0));
        long long r = sr, c = sc, seen = 0;
        visited[r][c] = 1; seen++;
        for (char ch : first_line) {
            long long nr = r, nc = c;
            if (ch == 'U') nr--;
            else if (ch == 'D') nr++;
            else if (ch == 'L') nc--;
            else if (ch == 'R') nc++;
            if (nr >= 0 && nr < n && nc >= 0 && nc < m && blank[nr][nc]) {
                r = nr; c = nc;
                if (!visited[r][c]) { visited[r][c] = 1; seen++; }
            }
        }
        if (seen != blanks || r != er || c != ec) throw OutputError("invalid palindrome walk");
        double reference = 12.0 * blanks * max(n, m);
        print_points(lower_log_score((double)length, reference));
    } catch (const OutputError& e) {
        cerr << "invalid: " << e.what() << '\n';
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
