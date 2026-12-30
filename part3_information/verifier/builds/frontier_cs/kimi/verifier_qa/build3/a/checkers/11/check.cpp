#include "../common.hpp"
#include <vector>

static bool blank_line(const std::string &line) {
    for (unsigned char character : line) if (character != ' ' && character != '\t' && character != '\r' && character != '\n' && character != '\f' && character != '\v') return false;
    return true;
}
int main(int argc, char **argv) {
    if (argc < 3) return points(0);
    FILE *input_file = std::fopen(argv[1], "rb");
    long long n, m;
    if (!input_file || std::fscanf(input_file, "%lld %lld", &n, &m) != 2 || n < 1 || m < 1 || n > 30 || m > 30) return points(0);
    std::vector<std::string> grid(n);
    int blank_count = 0;
    for (int i = 0; i < n; ++i) {
        char row[64];
        if (std::fscanf(input_file, "%63s", row) != 1) { std::fclose(input_file); return points(0); }
        grid[i] = row;
        if (static_cast<int>(grid[i].size()) != m) { std::fclose(input_file); return points(0); }
        for (char cell : grid[i]) blank_count += cell == '1';
    }
    int start_row, start_column, exit_row, exit_column;
    if (std::fscanf(input_file, "%d %d %d %d", &start_row, &start_column, &exit_row, &exit_column) != 4) { std::fclose(input_file); return points(0); }
    std::fclose(input_file);
    --start_row; --start_column; --exit_row; --exit_column;
    FILE *output_file = std::fopen(argv[2], "rb");
    if (!output_file) return points(0);
    struct stat information {};
    if (fstat(fileno(output_file), &information) == 0 && information.st_size > (4LL << 20)) { std::fclose(output_file); return points(0); }
    std::string data, line;
    char buffer[65536];
    size_t amount;
    while ((amount = std::fread(buffer, 1, sizeof buffer, output_file)) != 0) data.append(buffer, amount);
    std::fclose(output_file);
    size_t newline = data.find('\n');
    if (newline == std::string::npos) { line = data; data.clear(); }
    else { line = data.substr(0, newline); data.erase(0, newline + 1); }
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line == "-1") {
        if (!blank_line(data)) return points(0);
        std::vector<bool> visited(n * m);
        std::vector<std::pair<int,int>> stack = {{start_row, start_column}};
        visited[start_row * m + start_column] = true;
        int reached = 0;
        const int dr[4] = {-1,1,0,0}, dc[4] = {0,0,-1,1};
        while (!stack.empty()) {
            auto [row,column] = stack.back(); stack.pop_back(); ++reached;
            for (int direction = 0; direction < 4; ++direction) {
                int next_row = row + dr[direction], next_column = column + dc[direction];
                if (next_row >= 0 && next_row < n && next_column >= 0 && next_column < m && grid[next_row][next_column] == '1' && !visited[next_row * m + next_column]) {
                    visited[next_row * m + next_column] = true; stack.push_back({next_row,next_column});
                }
            }
        }
        return points(reached != blank_count ? 100 : 0);
    }
    if (line.size() > 1000000 || !blank_line(data)) return points(0);
    for (size_t i = 0; i < line.size() / 2; ++i) if (line[i] != line[line.size() - 1 - i]) return points(0);
    std::vector<bool> visited(n * m);
    int row = start_row, column = start_column, reached = 1;
    visited[row * m + column] = true;
    for (unsigned char move : line) {
        int next_row = row, next_column = column;
        if (move == 'L') --next_column;
        else if (move == 'R') ++next_column;
        else if (move == 'U') --next_row;
        else if (move == 'D') ++next_row;
        if (next_row >= 0 && next_row < n && next_column >= 0 && next_column < m && grid[next_row][next_column] == '1') { row = next_row; column = next_column; }
        if (!visited[row * m + column]) { visited[row * m + column] = true; ++reached; }
    }
    if (row != exit_row || column != exit_column || reached != blank_count) return points(0);
    long long length = line.size();
    double baseline = 12.0 * blank_count * std::max(n,m);
    double low = 60.0 * std::max(0.0, 2.0 - length / baseline);
    return points(minimizing_score(length, baseline, low));
}
