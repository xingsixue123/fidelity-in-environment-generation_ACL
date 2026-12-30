#include "../common.hpp"
#include <numeric>
#include <unordered_set>

struct DisjointSet {
    std::vector<int> parent, size;
    explicit DisjointSet(int count) : parent(count), size(count, 1) { std::iota(parent.begin(), parent.end(), 0); }
    int find(int vertex) { while (parent[vertex] != vertex) { parent[vertex] = parent[parent[vertex]]; vertex = parent[vertex]; } return vertex; }
    bool join(int first, int second) {
        first = find(first); second = find(second);
        if (first == second) return false;
        if (size[first] < size[second]) std::swap(first, second);
        parent[second] = first; size[first] += size[second]; return true;
    }
};

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        std::ifstream input(argv[1]);
        int original_count;
        if (!(input >> original_count) || original_count < 4 || original_count > 100000) return emit_points(0);
        std::vector<int> parent(original_count + 1), degree(original_count + 1);
        std::unordered_set<unsigned long long> uncovered;
        uncovered.reserve(2 * original_count);
        auto encode = [](int first, int second) {
            if (first > second) std::swap(first, second);
            return (static_cast<unsigned long long>(first) << 32) | static_cast<unsigned int>(second);
        };
        for (int vertex = 2; vertex <= original_count; ++vertex) {
            input >> parent[vertex];
            ++degree[parent[vertex]]; ++degree[vertex];
            uncovered.insert(encode(parent[vertex], vertex));
        }
        std::vector<int> leaves;
        for (int vertex = 1; vertex <= original_count; ++vertex) if (degree[vertex] == 1) leaves.push_back(vertex);
        for (std::size_t index = 0; index < leaves.size(); ++index)
            uncovered.insert(encode(leaves[index], leaves[(index + 1) % leaves.size()]));
        if (!input) return emit_points(0);

        std::vector<char> data;
        if (!load_output(argv[2], data)) return emit_points(0);
        TokenReader reader(data);
        long long count_value;
        if (!reader.integer(count_value) || count_value < 1 || count_value > 4LL * original_count) return emit_points(0);
        const int count = static_cast<int>(count_value);
        std::vector<std::vector<int>> bags(count);
        std::vector<int> occurrences(original_count + 1);
        for (int vertex = 0; vertex < count; ++vertex) {
            long long bag_size;
            if (!reader.integer(bag_size) || bag_size < 0 || bag_size > 100000000) return emit_points(0);
            bags[vertex].reserve(std::min<long long>(bag_size, 5));
            for (long long index = 0; index < bag_size; ++index) {
                long long element;
                if (!reader.integer(element) || element < 1 || element > original_count) return emit_points(0);
                bags[vertex].push_back(static_cast<int>(element));
            }
            auto& bag = bags[vertex];
            std::sort(bag.begin(), bag.end());
            bag.erase(std::unique(bag.begin(), bag.end()), bag.end());
            if (bag.size() > 4) return emit_points(0);
            for (int element : bag) ++occurrences[element];
            for (std::size_t first = 0; first < bag.size(); ++first)
                for (std::size_t second = first + 1; second < bag.size(); ++second)
                    uncovered.erase(encode(bag[first], bag[second]));
        }
        if (!uncovered.empty()) return emit_points(0);
        for (int vertex = 1; vertex <= original_count; ++vertex) if (occurrences[vertex] == 0) return emit_points(0);
        std::vector<int> common(original_count + 1, 0);
        DisjointSet components(count);
        for (int edge = 0; edge < count - 1; ++edge) {
            long long first_value, second_value;
            if (!reader.integer(first_value) || !reader.integer(second_value) || first_value < 1 ||
                second_value < 1 || first_value > count || second_value > count) return emit_points(0);
            const int first = static_cast<int>(first_value - 1), second = static_cast<int>(second_value - 1);
            if (!components.join(first, second)) return emit_points(0);
            std::size_t left = 0, right = 0;
            while (left < bags[first].size() && right < bags[second].size()) {
                if (bags[first][left] == bags[second][right]) {
                    ++common[bags[first][left]]; ++left; ++right;
                } else if (bags[first][left] < bags[second][right]) ++left;
                else ++right;
            }
        }
        if (!reader.finished()) return emit_points(0);
        for (int vertex = 1; vertex <= original_count; ++vertex)
            if (common[vertex] != occurrences[vertex] - 1) return emit_points(0);
        const double low = 60.0 * std::max(0.0, (5.0 * original_count - count) / (2.0 * original_count));
        return emit_points(minimizing_score(count, 3.0 * original_count, low));
    } catch (...) {
        return emit_points(0);
    }
}

