#include "../common.hpp"
#include <array>
#include <cstdint>
#include <unordered_map>

static const std::array<std::string, 12> puzzle_template = {
    "?   ?   ??? ", "?? ??  ?   ?", "? ? ?  ?   ?", "? ? ?  ???? ",
    "? ? ?  ?    ", "?   ?  ?    ", "            ", "?  ?   ?????",
    "? ?      ?  ", "??   ? ? ?  ", "? ?  ? ? ?  ", "?  ? ??? ?  "
};

using State = unsigned __int128;
using Slots = std::array<unsigned char, 13>;
using Partials = std::array<unsigned char, 12>;
static constexpr State closed_bit = State(1) << 126;

struct StateHash {
    std::size_t operator()(State state) const {
        const std::uint64_t low = static_cast<std::uint64_t>(state);
        const std::uint64_t high = static_cast<std::uint64_t>(state >> 64);
        return low ^ (high + 0x9e3779b97f4a7c15ULL + (low << 6) + (low >> 2));
    }
};

static Slots unpack_slots(State state) {
    Slots slots{};
    for (int index = 0; index < 13; ++index) slots[index] = (state >> (4 * index)) & 15;
    return slots;
}

static Partials unpack_partials(State state) {
    Partials partials{};
    for (int index = 0; index < 12; ++index) partials[index] = (state >> (52 + 2 * index)) & 3;
    return partials;
}

static State canonical(const Slots& slots, const Partials& partials, int carry, bool closed) {
    unsigned char relabel[16] = {};
    unsigned char next_label = 1;
    State result = closed ? closed_bit : 0;
    for (int index = 0; index < 13; ++index) {
        const unsigned char old_label = slots[index];
        if (!old_label) continue;
        if (!relabel[old_label]) relabel[old_label] = next_label++;
        result |= State(relabel[old_label]) << (4 * index);
    }
    for (int index = 0; index < 12; ++index) result |= State(partials[index]) << (52 + 2 * index);
    result |= State(carry) << 76;
    return result;
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        std::ifstream input(argv[1]);
        int mode;
        if (!(input >> mode) || (mode != 0 && mode != 1)) return emit_points(0);
        std::ifstream output(argv[2], std::ios::binary | std::ios::ate);
        if (!output) return emit_points(0);
        const std::streamoff size = output.tellg();
        if (size < 0 || size > 1024 * 1024) return emit_points(0);
        output.seekg(0);
        std::string data(static_cast<std::size_t>(size), '\0');
        if (!data.empty()) output.read(data.data(), size);
        std::vector<std::string> lines;
        std::size_t position = 0;
        for (int row = 0; row < 12; ++row) {
            if (position > data.size()) return emit_points(0);
            std::size_t end = data.find('\n', position);
            if (end == std::string::npos) end = data.size();
            std::string line = data.substr(position, end - position);
            auto allowed = [](char character) { return character == ' ' || (character >= '0' && character <= '3'); };
            std::size_t first = 0, last = line.size();
            while (first < last && !allowed(line[first])) ++first;
            while (last > first && !allowed(line[last - 1])) --last;
            line = line.substr(first, last - first);
            if (line.size() != 12) return emit_points(0);
            for (int column = 0; column < 12; ++column) {
                if (puzzle_template[row][column] == ' ') {
                    if (line[column] != ' ') return emit_points(0);
                } else if (line[column] < '0' || line[column] > '3' || (mode == 1 && line[column] == '0'))
                    return emit_points(0);
            }
            lines.push_back(line);
            if (end == data.size()) { position = data.size() + 1; break; }
            position = end + 1;
        }
        while (position <= data.size()) {
            std::size_t end = data.find('\n', position);
            if (end == std::string::npos) end = data.size();
            std::string line = data.substr(position, end - position);
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (!line.empty()) return emit_points(0);
            if (end == data.size()) break;
            position = end + 1;
        }

        auto clue_at = [&](int row, int column) -> int {
            if (row < 0 || row >= 12 || column < 0 || column >= 12 || puzzle_template[row][column] != '?') return -1;
            return lines[row][column] - '0';
        };
        std::unordered_map<State, unsigned char, StateHash> current, next;
        current.reserve(1024);
        current[0] = 1;
        for (int row = 0; row <= 12; ++row) for (int column = 0; column <= 12; ++column) {
            next.clear();
            for (const auto& [state, ways] : current) {
                Slots slots = unpack_slots(state);
                Partials partials = unpack_partials(state);
                const int carry = (state >> 76) & 3;
                const bool already_closed = (state & closed_bit) != 0;
                const int top = slots[column] != 0;
                const int left = slots[12] != 0;
                for (int right = 0; right <= 1; ++right) for (int down = 0; down <= 1; ++down) {
                    if ((column == 12 && right) || (row == 12 && down)) continue;
                    const int degree = top + left + right + down;
                    if (degree != 0 && degree != 2) continue;
                    if (already_closed && degree != 0) continue;
                    bool valid = true;
                    const int above_clue = clue_at(row - 1, column);
                    if (above_clue >= 0 && partials[column] + right != above_clue) valid = false;
                    Partials changed_partials = partials;
                    const int left_clue = clue_at(row, column - 1);
                    if (left_clue >= 0) {
                        const int sum = carry + down;
                        if (sum > left_clue) valid = false;
                        changed_partials[column - 1] = sum;
                    }
                    int next_carry = 0;
                    const int current_clue = clue_at(row, column);
                    if (current_clue >= 0) {
                        next_carry = right + down;
                        if (next_carry > current_clue) valid = false;
                    }
                    if (!valid) continue;
                    Slots changed = slots;
                    bool closed = already_closed;
                    if (top && left) {
                        const unsigned char top_label = changed[column], left_label = changed[12];
                        changed[column] = changed[12] = 0;
                        if (top_label == left_label) {
                            for (unsigned char label : changed) if (label) valid = false;
                            if (!valid || closed) continue;
                            closed = true;
                        } else {
                            for (unsigned char& label : changed) if (label == left_label) label = top_label;
                        }
                    } else if (top || left) {
                        const unsigned char label = top ? changed[column] : changed[12];
                        changed[column] = down ? label : 0;
                        changed[12] = right ? label : 0;
                    } else {
                        if (right != down) continue;
                        if (right) {
                            if (closed) continue;
                            changed[column] = changed[12] = 15;
                        }
                    }
                    const State result = canonical(changed, changed_partials, next_carry, closed);
                    auto& destination = next[result];
                    destination = std::min(6, destination + ways);
                }
            }
            current.swap(next);
            if (std::getenv("DEBUG_LOOP")) std::cerr << row << ' ' << column << ' ' << current.size() << '\n';
            if (current.empty()) break;
        }
        auto found = current.find(closed_bit);
        const int solutions = found == current.end() ? 0 : found->second;
        int ones = 0;
        for (int row = 0; row < 12; ++row) for (int column = 0; column < 12; ++column)
            if (puzzle_template[row][column] == '?' && lines[row][column] == '1') ++ones;
        const double fraction = static_cast<double>(ones) / 56.0;
        double points = 0;
        if (solutions >= 6) points = 1 + 9 * fraction;
        else if (solutions == 5) points = 10 + 10 * fraction;
        else if (solutions == 4) points = 20 + 10 * fraction;
        else if (solutions == 3) points = 30 + 10 * fraction;
        else if (solutions == 2) points = 40 + 10 * fraction;
        else if (solutions == 1) {
            const int deficit = 56 - ones;
            points = minimizing_score(deficit, 44.8, 50 + 50 * fraction);
        }
        return emit_points(points);
    } catch (...) {
        return emit_points(0);
    }
}
