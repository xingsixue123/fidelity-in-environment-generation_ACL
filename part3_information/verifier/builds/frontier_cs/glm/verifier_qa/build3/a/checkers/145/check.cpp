#include "../scoring.hpp"
#include <array>
#include <cctype>
#include <fstream>
#include <map>
#include <functional>
#include <string>
#include <tuple>
#include <vector>

using namespace std;

static const int ROWS = 12, COLS = 12, VERTS = ROWS + 1;

static const array<string, ROWS> template_rows = {
    "?   ?   ??? ",
    "?? ??  ?   ?",
    "? ? ?  ?   ?",
    "? ? ?  ???? ",
    "? ? ?  ?    ",
    "?   ?  ?    ",
    "            ",
    "?  ?   ?????",
    "? ?      ?  ",
    "??   ? ? ?  ",
    "? ?  ? ? ?  ",
    "?  ? ??? ?  "
};

static bool clue_mask[ROWS][COLS];
static int clue_value[ROWS][COLS];

struct StateKey {
    int row, hcurr, prevv, cycles;
    unsigned long long connectivity;
    bool operator<(const StateKey& other) const {
        return tie(row, hcurr, prevv, cycles, connectivity) <
               tie(other.row, other.hcurr, other.prevv, other.cycles, other.connectivity);
    }
};

struct Frontier {
    array<int, VERTS> label;
};

static unsigned long long encode(const Frontier& frontier) {
    unsigned long long value = 0;
    for (int vertex = 0; vertex < VERTS; vertex++) {
        value |= (unsigned long long)frontier.label[vertex] << (4 * vertex);
    }
    return value;
}

struct UnionFind {
    array<int, 2 * VERTS> parent;
    UnionFind(const Frontier& old) {
        for (int vertex = 0; vertex < VERTS; vertex++) parent[vertex] = old.label[vertex];
        for (int vertex = VERTS; vertex < 2 * VERTS; vertex++) parent[vertex] = vertex;
    }
    int find(int vertex) { return parent[vertex] == vertex ? vertex : parent[vertex] = find(parent[vertex]); }
    void unite(int a, int b) { parent[find(a)] = find(b); }
};

static pair<Frontier,long long> advance_frontier(const Frontier& old, int hcurr, int vcurr, long long cycles) {
    UnionFind dsu(old);
    for (int c = 0; c + 1 < COLS; c++) if (hcurr & (1 << c)) dsu.unite(c, c + 1);
    for (int c = 0; c < VERTS; c++) if (vcurr & (1 << c)) dsu.unite(c, VERTS + c);
    Frontier next;
    next.label.fill(0);
    map<int, long long> closed_components;
    for (int c = 0; c < VERTS; c++) {
        int root = dsu.find(c);
        int future = 0;
        for (int d = 0; d < VERTS; d++) if (dsu.find(d) == root && (vcurr & (1 << d))) future |= 1 << d;
        if (future == 0) closed_components[root]++;
    }
    int label = 0;
    map<int, int> new_label;
    for (int c = 0; c < VERTS; c++) {
        if (!(vcurr & (1 << c))) continue;
        int root = dsu.find(c);
        auto it = new_label.find(root);
        if (it == new_label.end()) it = new_label.emplace(root, ++label).first;
        next.label[c] = it->second;
    }
    cycles += closed_components.size();
    return {next, cycles};
}

static long long finish(int hcurr, int prevv, const Frontier& frontier, long long cycles) {
    for (int c = 0; c < VERTS; c++) {
        int degree = (c > 0 && (hcurr & (1 << (c-1)))) +
                     (c < COLS && (hcurr & (1 << c))) +
                     ((prevv & (1 << c)) ? 1 : 0);
        if (degree != 0 && degree != 2) return 0;
    }
    UnionFind dsu(frontier);
    for (int c = 0; c + 1 < COLS; c++) if (hcurr & (1 << c)) dsu.unite(c, c + 1);
    map<int,bool> closed;
    for (int c = 0; c < VERTS; c++) {
        bool selected = (prevv & (1 << c)) ||
                        (c > 0 && (hcurr & (1 << (c-1)))) ||
                        (c < COLS && (hcurr & (1 << c)));
        if (selected) closed[dsu.find(c)] = true;
    }
    cycles += closed.size();
    return cycles == 1 ? 1 : 0;
}

static map<StateKey,long long> memo;

static long long solve(int row, int hcurr, int prevv, const Frontier& frontier, long long cycles) {
    if (cycles > 1) return 0;
    StateKey key{row, hcurr, prevv, (int)cycles, encode(frontier)};
    auto it = memo.find(key);
    if (it != memo.end()) return it->second;
    long long answer = 0;
    array<int,VERTS> vcurr{};
    bool valid = true;
    for (int c = 0; c < VERTS && valid; c++) {
        int degree_without_v = (c > 0 && (hcurr & (1 << (c-1)))) +
                               (c < COLS && (hcurr & (1 << c))) +
                               ((prevv & (1 << c)) ? 1 : 0);
        if (degree_without_v == 0 || degree_without_v == 2) vcurr[c] = 0;
        else if (degree_without_v == 1) vcurr[c] = 1;
        else valid = false;
    }
    if (valid) {
        array<int,COLS> hnext{};
        function<void(int)> construct = [&](int c) {
            if (answer >= 6) return;
            if (c == COLS) {
                int hbits = 0, vbits = 0;
                for (int i = 0; i < COLS; i++) if (hnext[i]) hbits |= 1 << i;
                for (int i = 0; i < VERTS; i++) if (vcurr[i]) vbits |= 1 << i;
                auto next = advance_frontier(frontier, hcurr, vbits, cycles);
                if (next.second <= 1) {
                    if (row + 1 < ROWS) answer += solve(row + 1, hbits, vbits, next.first, next.second);
                    else answer += finish(hbits, vbits, next.first, next.second);
                    if (answer > 6) answer = 6;
                }
                return;
            }
            if (!clue_mask[row][c]) {
                hnext[c] = 0; construct(c + 1);
                if (answer < 6) { hnext[c] = 1; construct(c + 1); }
            } else {
                int known = (c > 0 && (hcurr & (1 << (c-1)))) +
                            (c < COLS && (hcurr & (1 << c))) +
                            vcurr[c] + vcurr[c+1];
                int need = clue_value[row][c] - known;
                if (need == 0 || need == 1) {
                    hnext[c] = need;
                    construct(c + 1);
                }
            }
        };
        construct(0);
    }
    memo[key] = answer;
    return answer;
}

static vector<string> read_lines(const char* path, size_t byte_limit) {
    ifstream stream(path, ios::binary);
    if (!stream) throw GraderError("cannot open file");
    string data;
    char buffer[65536];
    while (stream.read(buffer, sizeof(buffer)) || stream.gcount()) {
        data.append(buffer, stream.gcount());
        if (data.size() > byte_limit) throw OutputError("output too large");
        if (!stream) break;
    }
    vector<string> lines;
    size_t start = 0;
    while (start <= data.size()) {
        size_t end = data.find('\n', start);
        if (end == string::npos) {
            lines.push_back(data.substr(start));
            break;
        }
        lines.push_back(data.substr(start, end - start));
        start = end + 1;
        if (start == data.size()) break;
    }
    for (auto& line : lines) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
    }
    return lines;
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]);
        if (!input) throw GraderError("cannot open input");
        Reader in(input, 1 << 10);
        int mode = (int)in.next_ll(0, 1);
        for (int r = 0; r < ROWS; r++) {
            for (int c = 0; c < COLS; c++) {
                clue_mask[r][c] = template_rows[r][c] == '?';
            }
        }
        vector<string> lines = read_lines(argv[2], 1 << 20);
        if (lines.size() < ROWS) throw OutputError("too few rows");
        for (int r = ROWS; r < (int)lines.size(); r++) {
            if (!lines[r].empty()) throw OutputError("extra line after grid");
        }
        vector<string> grid(ROWS);
        int ones = 0;
        for (int r = 0; r < ROWS; r++) {
            const string& original = lines[r];
            size_t left = 0, right = original.size();
            auto allowed_char = [](unsigned char ch) {
                return ch == ' ' || (ch >= '0' && ch <= '3');
            };
            while (left < right && !allowed_char(original[left])) left++;
            while (right > left && !allowed_char(original[right-1])) right--;
            grid[r] = original.substr(left, right - left);
            if (grid[r].size() != COLS) throw OutputError("bad row length");
            for (int c = 0; c < COLS; c++) {
                unsigned char ch = grid[r][c];
                if (!allowed_char(ch)) throw OutputError("bad grid character");
                if (template_rows[r][c] == ' ') {
                    if (ch != ' ') throw OutputError("template blank changed");
                } else {
                    if (ch == '0' && mode == 1) throw OutputError("zero clue not allowed");
                    if (ch < '0' || ch > '3') throw OutputError("bad clue");
                    clue_value[r][c] = ch - '0';
                    ones += ch == '1';
                }
            }
        }

        memo.clear();
        Frontier initial;
        initial.label.fill(0);
        long long capped = solve(0, 0, 0, initial, 0);
        double u = (double)ones / 56.0;
        double L;
        if (capped == 0) L = 0;
        else if (capped >= 6) L = 1.0 + 9.0 * u;
        else if (capped == 5) L = 10.0 + 10.0 * u;
        else if (capped == 4) L = 20.0 + 10.0 * u;
        else if (capped == 3) L = 30.0 + 10.0 * u;
        else if (capped == 2) L = 40.0 + 10.0 * u;
        else L = 50.0 + 50.0 * u;
        double points = L;
        if (capped == 1) {
            double deficit = 56.0 * (1.0 - u);
            if (deficit == 0) points = 100;
            else if (L <= 60) points = L;
            else points = min(100.0, 60.0 + log(44.8 / deficit));
        } else if (capped == 0) {
            points = 0;
        }
        print_points(points);
    } catch (const OutputError& e) {
        cerr << "invalid: " << e.what() << '\n';
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
