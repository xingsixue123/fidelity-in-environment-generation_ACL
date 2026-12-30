#include "../common.hpp"
#include <set>

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        struct Scenario { int countries; std::vector<std::pair<int, int>> edges; };
        std::ifstream input(argv[1]);
        int scenarios;
        if (!(input >> scenarios) || scenarios < 1 || scenarios > 10000) return emit_points(0);
        std::vector<Scenario> descriptions(scenarios);
        for (int scenario = 0; scenario < scenarios; ++scenario) {
            int countries, road_count;
            input >> countries >> road_count;
            descriptions[scenario].countries = countries;
            for (int road = 0; road < road_count; ++road) {
                int first, second;
                input >> first >> second;
                if (first > second) std::swap(first, second);
                descriptions[scenario].edges.push_back({first, second});
            }
        }
        if (!input) return emit_points(0);
        std::vector<char> data;
        if (!load_output(argv[2], data)) return emit_points(0);
        TokenReader reader(data);
        double total = 0;
        for (int scenario = 0; scenario < scenarios; ++scenario) {
            const int countries = descriptions[scenario].countries;
            long long dimension_value;
            if (!reader.integer(dimension_value) || dimension_value < 1 || dimension_value > 240)
                return emit_points(0);
            const int dimension = static_cast<int>(dimension_value);
            for (int row = 0; row < dimension; ++row) {
                long long length;
                if (!reader.integer(length) || length != dimension) return emit_points(0);
            }
            std::vector<std::vector<int>> grid(dimension, std::vector<int>(dimension));
            std::vector<bool> seen_color(countries + 1, false);
            for (auto& row : grid) for (int& color : row) {
                long long value;
                if (!reader.integer(value) || value < 1 || value > countries) return emit_points(0);
                color = static_cast<int>(value);
                seen_color[color] = true;
            }
            for (int color = 1; color <= countries; ++color) if (!seen_color[color]) return emit_points(0);
            bool adjacent[41][41] = {};
            std::set<std::pair<int, int>> required;
            for (auto [first, second] : descriptions[scenario].edges) {
                adjacent[first][second] = adjacent[second][first] = true;
                required.insert({first, second});
            }
            std::set<std::pair<int, int>> realized;
            for (int row = 0; row < dimension; ++row) for (int column = 0; column < dimension; ++column) {
                const int first = grid[row][column];
                if (row + 1 < dimension) {
                    int second = grid[row + 1][column];
                    if (first != second) {
                        if (!adjacent[first][second]) return emit_points(0);
                        realized.insert(std::minmax(first, second));
                    }
                }
                if (column + 1 < dimension) {
                    int second = grid[row][column + 1];
                    if (first != second) {
                        if (!adjacent[first][second]) return emit_points(0);
                        realized.insert(std::minmax(first, second));
                    }
                }
            }
            if (realized != required) return emit_points(0);
            const double low = 60.0 * std::max(0.0, (6.0 - double(dimension) / countries) / 4.5);
            total += minimizing_score(dimension, 1.5 * countries, low);
        }
        if (!reader.finished()) return emit_points(0);
        return emit_points(total / scenarios);
    } catch (...) {
        return emit_points(0);
    }
}
