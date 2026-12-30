#include "../common.hpp"
#include <array>
#include <chrono>
#include <vector>

struct Solver {
    struct State { std::array<signed char,312> edge{}; };
    std::array<std::array<int,4>,144> cell_edges{};
    std::array<int,144> clue{};
    std::array<std::vector<int>,169> vertex_edges;
    std::array<std::array<int,2>,312> endpoints{};
    std::chrono::steady_clock::time_point deadline;
    int solutions = 0;
    bool timed_out = false;

    bool possible(const State &state) const {
        for (int cell = 0; cell < 144; ++cell) {
            if (clue[cell] < 0) continue;
            int selected = 0, unknown = 0;
            for (int edge : cell_edges[cell]) {
                if (state.edge[edge] == 1) ++selected;
                else if (state.edge[edge] < 0) ++unknown;
            }
            if (selected > clue[cell] || selected + unknown < clue[cell]) return false;
        }
        return true;
    }
    void extend(State state, std::array<bool,169> &visited, int current, int start, int first, int depth) {
        if (solutions >= 6 || timed_out) return;
        if (std::chrono::steady_clock::now() > deadline) { timed_out = true; return; }
        for (int edge : vertex_edges[current]) {
            if (edge < first || state.edge[edge] == 0) continue;
            int a = endpoints[edge][0], b = endpoints[edge][1];
            int next = a == current ? b : a;
            bool closing = next == start;
            if (visited[next] && !closing) continue;
            if (closing && depth < 3) continue;
            State next_state = state;
            next_state.edge[edge] = 1;
            for (int other : vertex_edges[current]) if (other != edge && next_state.edge[other] < 0) next_state.edge[other] = 0;
            if (closing) {
                for (int other : vertex_edges[start]) if (other != edge && other != first && next_state.edge[other] < 0) next_state.edge[other] = 0;
                if (possible(next_state)) {
                    bool exact = true;
                    for (int cell = 0; cell < 144; ++cell) if (clue[cell] >= 0) {
                        int selected = 0;
                        for (int item : cell_edges[cell]) selected += next_state.edge[item] == 1;
                        if (selected != clue[cell]) { exact = false; break; }
                    }
                    if (exact) ++solutions;
                }
            } else {
                if (!possible(next_state)) continue;
                visited[next] = true;
                extend(next_state, visited, next, start, first, depth + 1);
                visited[next] = false;
            }
            if (solutions >= 6 || timed_out) return;
        }
    }
    int run() {
        deadline = std::chrono::steady_clock::now() + std::chrono::seconds(8);
        State forced;
        forced.edge.fill(-1);
        for (int cell = 0; cell < 144; ++cell) if (clue[cell] == 0)
            for (int edge : cell_edges[cell]) forced.edge[edge] = 0;
        for (int cell = 0; cell < 144; ++cell) if (clue[cell] > 0) {
            int available = 0;
            for (int edge : cell_edges[cell]) available += forced.edge[edge] != 0;
            if (available < clue[cell]) return 0;
        }
        for (int first = 0; first < 312 && solutions < 6 && !timed_out; ++first) {
            if (forced.edge[first] == 0) continue;
            State initial = forced;
            for (int edge = 0; edge < first; ++edge) initial.edge[edge] = 0;
            initial.edge[first] = 1;
            if (!possible(initial)) continue;
            int a = endpoints[first][0], b = endpoints[first][1];
            std::array<bool,169> visited{};
            visited[a] = true; visited[b] = true;
            extend(initial, visited, b, a, first, 1);
        }
        return timed_out ? -1 : solutions;
    }
};

static double award(int count, int ones) {
    if (count == 0) return 0;
    double u = ones / 56.0;
    if (count >= 6) return 1 + 9 * u;
    if (count == 5) return 10 + 10 * u;
    if (count == 4) return 20 + 10 * u;
    if (count == 3) return 30 + 10 * u;
    if (count == 2) return 40 + 10 * u;
    double base = 50 + 50 * u;
    int deficit = 56 - ones;
    if (deficit == 0) return 100;
    if (base <= 60) return base;
    return std::min(100.0, 60 + std::log(44.8 / deficit));
}
int main(int argc, char **argv) {
    if (argc < 3) return points(0);
    FILE *input = std::fopen(argv[1], "rb");
    int mode;
    if (!input || std::fscanf(input, "%d", &mode) != 1 || (mode != 0 && mode != 1)) return points(0);
    std::fclose(input);
    FILE *output = std::fopen(argv[2], "rb");
    if (!output) return points(0);
    struct stat info{};
    if (fstat(fileno(output), &info) == 0 && info.st_size > 1000000) { std::fclose(output); return points(0); }
    std::string data, buffer(4096,'\0'); size_t got;
    while ((got = std::fread(&buffer[0],1,buffer.size(),output)) != 0) data.append(buffer.data(),got);
    std::fclose(output);
    std::vector<std::string> lines; size_t start = 0;
    while (start <= data.size()) { size_t end = data.find('\n',start); if (end == std::string::npos) end = data.size(); lines.push_back(data.substr(start,end-start)); if (end == data.size()) break; start = end + 1; }
    if (lines.size() < 12) return points(0);
    const char *pattern[12] = {"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    std::vector<std::string> rows;
    for (int r = 0; r < 12; ++r) {
        std::string row = lines[r]; if (!row.empty() && row.back() == '\r') row.pop_back();
        auto allowed = [](char c) { return c == ' ' || (c >= '0' && c <= '3'); };
        while (!row.empty() && !allowed(row.back())) row.pop_back();
        size_t first = 0; while (first < row.size() && !allowed(row[first])) ++first;
        row = row.substr(first);
        if (row.size() != 12) return points(0);
        for (int c = 0; c < 12; ++c) {
            if (pattern[r][c] == ' ' && row[c] != ' ') return points(0);
            if (pattern[r][c] == '?' && (row[c] < (mode ? '1' : '0') || row[c] > '3')) return points(0);
        }
        rows.push_back(row);
    }
    for (size_t i = 12; i < lines.size(); ++i) if (lines[i] != "" && lines[i] != "\r") return points(0);
    Solver solver;
    for (int r = 0; r < 13; ++r) for (int c = 0; c < 12; ++c) {
        int e = r * 12 + c; solver.endpoints[e] = {r*13+c,r*13+c+1};
    }
    for (int r = 0; r < 12; ++r) for (int c = 0; c < 13; ++c) {
        int e = 156 + r * 13 + c; solver.endpoints[e] = {r*13+c,(r+1)*13+c};
    }
    for (int e = 0; e < 312; ++e) for (int v : solver.endpoints[e]) solver.vertex_edges[v].push_back(e);
    for (int r = 0; r < 12; ++r) for (int c = 0; c < 12; ++c) {
        int cell = r * 12 + c;
        solver.cell_edges[cell] = {r*12+c,(r+1)*12+c,156+r*13+c,156+r*13+c+1};
        solver.clue[cell] = rows[r][c] == ' ' ? -1 : rows[r][c] - '0';
    }
    int count = solver.run();
    if (count < 0) return points(0);
    int ones = 0; for (auto &row : rows) for (char c : row) ones += c == '1';
    return points(award(count, ones));
}
