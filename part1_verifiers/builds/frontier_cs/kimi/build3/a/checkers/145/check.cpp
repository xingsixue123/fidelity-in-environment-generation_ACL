#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <unordered_map>
#include <stdexcept>

static const std::array<std::string, 12> clue_template = {
    "?   ?   ??? ", "?? ??  ?   ?", "? ? ?  ?   ?", "? ? ?  ???? ",
    "? ? ?  ?    ", "?   ?  ?    ", "            ", "?  ?   ?????",
    "? ?      ?  ", "??   ? ? ?  ", "? ?  ? ? ?  ", "?  ? ??? ?  "
};
struct State {
    std::array<uint8_t, 14> labels{};
    std::array<uint8_t, 13> top{};
    std::array<uint8_t, 13> left{};
    uint8_t carry_top = 0, carry_left = 0;
};
using Key = unsigned __int128;
struct KeyHash {
    size_t operator()(Key key) const {
        uint64_t value = static_cast<uint64_t>(key) ^ static_cast<uint64_t>(key >> 64);
        value ^= value >> 33; value *= 0xff51afd7ed558ccdULL; value ^= value >> 33;
        return value;
    }
};
using Table = std::unordered_map<Key, uint8_t, KeyHash>;
static int fail(const std::string& message) {
    std::cerr << message << '\n';
    std::cout << "POINTS 0\n";
    return 0;
}
static Key pack(State state, bool closed) {
    uint8_t next = 1;
    std::array<uint8_t, 15> rename{};
    Key key = (closed ? (Key(1) << 84) : 0) | (Key(state.carry_top) << 82) | (Key(state.carry_left) << 83);
    for (int i = 0; i < 14; ++i) {
        if (state.labels[i]) {
            if (!rename[state.labels[i]]) rename[state.labels[i]] = next++;
            state.labels[i] = rename[state.labels[i]];
        }
        key |= Key(state.labels[i]) << (4 * i);
    }
    for (int i = 0; i < 13; ++i) key |= Key(state.top[i]) << (56 + i);
    for (int i = 0; i < 13; ++i) key |= Key(state.left[i]) << (69 + i);
    return key;
}
static State unpack(Key key) {
    State state;
    for (int i = 0; i < 14; ++i) state.labels[i] = (key >> (4 * i)) & 15;
    for (int i = 0; i < 13; ++i) state.top[i] = (key >> (56 + i)) & 1;
    for (int i = 0; i < 13; ++i) state.left[i] = (key >> (69 + i)) & 1;
    state.carry_top = (key >> 82) & 1;
    state.carry_left = (key >> 83) & 1;
    return state;
}
static void add(Table& table, Key key, uint8_t count) {
    if (table.size() >= 500000 && table.find(key) == table.end()) throw std::runtime_error("loop DP state cap");
    auto found = table.find(key);
    if (found == table.end()) table.emplace(key, count);
    else found->second = std::min(6, static_cast<int>(found->second) + count);
}
static void put_bits(State& state, int col, int top, int left) {
    state.top[col] = top;
    state.left[col] = left;
}

static int count_loops(const std::array<std::string, 12>& clues) {
    Table current, next;
    current.reserve(200000); next.reserve(200000);
    current.emplace(0, 1);
    for (int row = 0; row <= 12; ++row) {
        for (int col = 0; col <= 12; ++col) {
            int clue = -1;
            if (row && col && clue_template[row - 1][col - 1] == '?') clue = clues[row - 1][col - 1] - '0';
            next.clear();
            for (const auto& entry : current) {
                bool closed = (entry.first >> 84) & 1;
                State state = unpack(entry.first);
                int left_edge = col ? state.top[col - 1] : 0;
                int up_edge = state.left[col];
                uint8_t left_label = state.labels[0], up_label = state.labels[col + 1];
                int inputs = left_edge + up_edge;
                for (int right_edge = 0; right_edge <= (col == 12 ? 0 : 1); ++right_edge) {
                    for (int down_edge = 0; down_edge <= (row == 12 ? 0 : 1); ++down_edge) {
                        int outputs = right_edge + down_edge;
                        if (!((inputs == 0 && (outputs == 0 || outputs == 2)) ||
                              (inputs == 1 && outputs == 1) || (inputs == 2 && outputs == 0))) continue;
                        if (closed && outputs) continue;
                        if (clue >= 0) {
                            int sum = state.carry_top + state.carry_left + left_edge + up_edge;
                            if (sum != clue) continue;
                        }
                        State changed = state;
                        changed.carry_top = state.top[col];
                        changed.carry_left = state.left[col];
                        changed.labels[0] = changed.labels[col + 1] = 0;
                        bool now_closed = closed;
                        uint8_t label = 0;
                        if (inputs == 0 && outputs == 2) {
                            label = 1;
                            for (uint8_t value : changed.labels) if (value) label = std::max(label, static_cast<uint8_t>(value + 1));
                        } else if (inputs == 1) {
                            label = left_edge ? left_label : up_label;
                        } else if (inputs == 2) {
                            if (left_label == up_label) {
                                bool others = false;
                                for (uint8_t value : changed.labels) others |= value != 0;
                                if (others) continue;
                                now_closed = true;
                            } else {
                                for (uint8_t& value : changed.labels) if (value == up_label) value = left_label;
                            }
                        }
                        if (right_edge) changed.labels[0] = label;
                        if (down_edge) changed.labels[col + 1] = label;
                        put_bits(changed, col, right_edge, down_edge);
                        for (int index = 0; index < 13; ++index) {
                            if (index < col - 1 || index > col) changed.top[index] = 0;
                        }
                        add(next, pack(changed, now_closed), entry.second);
                    }
                }
            }
            current.swap(next);
            if (current.empty()) return 0;
        }
    }
    auto found = current.find(Key(1) << 84);
    return found == current.end() ? 0 : found->second;
}

int main(int argc, char** argv) {
    if (argc != 4) return fail("wrong checker arguments");
    std::ifstream input(argv[1]);
    int mode;
    if (!(input >> mode) || (mode != 0 && mode != 1)) return fail("bad input");
    std::ifstream output(argv[2], std::ios::binary);
    std::array<std::string, 12> clues;
    std::string line;
    int ones = 0;
    for (int row = 0; row < 12; ++row) {
        if (!std::getline(output, line)) return fail("fewer than 12 lines");
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.size() != 12) return fail("line is not 12 characters");
        for (int col = 0; col < 12; ++col) {
            if (clue_template[row][col] == ' ') {
                if (line[col] != ' ') return fail("template space changed");
            } else if (line[col] < '0' || line[col] > '3' || (mode == 1 && line[col] == '0')) {
                return fail("invalid clue digit");
            } else ones += line[col] == '1';
        }
        clues[row] = line;
    }
    if (std::getline(output, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (!line.empty()) return fail("extra output");
        if (std::getline(output, line)) return fail("extra output");
    }
    int solutions;
    try {
        solutions = count_loops(clues);
    } catch (const std::exception&) {
        return fail("loop count exceeded checker resource cap");
    }
    double u = ones / 56.0, score;
    if (solutions == 0) score = 0;
    else if (solutions >= 6) score = 1 + 9 * u;
    else if (solutions == 5) score = 10 + 10 * u;
    else if (solutions == 4) score = 20 + 10 * u;
    else if (solutions == 3) score = 30 + 10 * u;
    else if (solutions == 2) score = 40 + 10 * u;
    else {
        score = 50 + 50 * u;
        if (ones == 56) score = 100;
        else if (score > 60) score = std::min(100.0, 60.0 + std::log(44.8 / (56 - ones)));
    }
    std::cout << "POINTS " << score << '\n';
}
