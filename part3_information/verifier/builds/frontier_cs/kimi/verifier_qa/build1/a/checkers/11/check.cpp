#include "../common.hpp"
#include <queue>

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        std::ifstream input(argv[1]);
        int rows, columns;
        input >> rows >> columns;
        std::vector<std::string> grid(rows);
        for (auto& row : grid) input >> row;
        int start_row, start_column, exit_row, exit_column;
        input >> start_row >> start_column >> exit_row >> exit_column;
        --start_row; --start_column; --exit_row; --exit_column;
        if (!input) return emit_points(0);
        std::ifstream output(argv[2], std::ios::binary | std::ios::ate);
        if (!output) return emit_points(0);
        const std::streamoff size = output.tellg();
        if (size < 0 || size > 1000100) return emit_points(0);
        output.seekg(0);
        std::string data(static_cast<std::size_t>(size), '\0');
        if (!data.empty()) output.read(data.data(), size);
        std::size_t line_end = data.find('\n');
        std::string moves = data.substr(0, line_end);
        if (!moves.empty() && moves.back() == '\r') moves.pop_back();
        if (line_end != std::string::npos) {
            std::size_t position = line_end + 1;
            while (position < data.size()) {
                std::size_t next = data.find('\n', position);
                std::string line = data.substr(position, next - position);
                if (!line.empty() && line.back() == '\r') line.pop_back();
                if (!line.empty()) return emit_points(0);
                if (next == std::string::npos) break;
                position = next + 1;
            }
        }
        int traversable = 0;
        for (const auto& row : grid) for (char cell : row) traversable += cell == '1';
        if (moves == "-1") {
            std::vector<std::vector<bool>> reached(rows, std::vector<bool>(columns));
            std::queue<std::pair<int, int>> pending;
            reached[start_row][start_column] = true;
            pending.push({start_row, start_column});
            const int dr[] = {-1, 1, 0, 0}, dc[] = {0, 0, -1, 1};
            while (!pending.empty()) {
                auto [row, column] = pending.front(); pending.pop();
                for (int direction = 0; direction < 4; ++direction) {
                    int next_row = row + dr[direction], next_column = column + dc[direction];
                    if (next_row >= 0 && next_row < rows && next_column >= 0 && next_column < columns &&
                        grid[next_row][next_column] == '1' && !reached[next_row][next_column]) {
                        reached[next_row][next_column] = true;
                        pending.push({next_row, next_column});
                    }
                }
            }
            for (int row = 0; row < rows; ++row) for (int column = 0; column < columns; ++column)
                if (grid[row][column] == '1' && !reached[row][column]) return emit_points(100);
            return emit_points(0);
        }
        if (moves.size() > 1000000) return emit_points(0);
        for (std::size_t index = 0; index < moves.size() / 2; ++index)
            if (moves[index] != moves[moves.size() - 1 - index]) return emit_points(0);
        std::vector<std::vector<bool>> visited(rows, std::vector<bool>(columns));
        int row = start_row, column = start_column;
        visited[row][column] = true;
        for (char move : moves) {
            int next_row = row, next_column = column;
            if (move == 'L') --next_column;
            else if (move == 'R') ++next_column;
            else if (move == 'U') --next_row;
            else if (move == 'D') ++next_row;
            if (next_row >= 0 && next_row < rows && next_column >= 0 && next_column < columns &&
                grid[next_row][next_column] == '1') {
                row = next_row; column = next_column;
            }
            visited[row][column] = true;
        }
        if (row != exit_row || column != exit_column) return emit_points(0);
        for (int row_index = 0; row_index < rows; ++row_index)
            for (int column_index = 0; column_index < columns; ++column_index)
                if (grid[row_index][column_index] == '1' && !visited[row_index][column_index]) return emit_points(0);
        const double reference = 12.0 * traversable * std::max(rows, columns);
        const double low = 60.0 * std::max(0.0, 2.0 - moves.size() / reference);
        return emit_points(minimizing_score(moves.size(), reference, low));
    } catch (...) {
        return emit_points(0);
    }
}
