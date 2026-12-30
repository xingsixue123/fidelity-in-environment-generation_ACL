#include "../common.hpp"
#include <sstream>

struct Fighter {
    int row, column, fuel_capacity, missile_capacity;
    long long fuel = 0, missiles = 0;
    bool moved = false;
};

struct Base {
    long long fuel_supply, missile_supply;
    int defense, value;
    long long received = 0;
    bool destroyed = false;
};

static bool parse_integer(std::string_view text, long long& value) {
    if (text.empty()) return false;
    auto parsed = std::from_chars(text.data(), text.data() + text.size(), value);
    return parsed.ec == std::errc() && parsed.ptr == text.data() + text.size();
}

static std::vector<std::string_view> split_line(std::string_view line) {
    std::vector<std::string_view> words;
    std::size_t position = 0;
    while (position < line.size()) {
        while (position < line.size() && (line[position] == ' ' || line[position] == '\t' || line[position] == '\r')) ++position;
        if (position == line.size()) break;
        std::size_t end = position;
        while (end < line.size() && line[end] != ' ' && line[end] != '\t' && line[end] != '\r') ++end;
        words.push_back(line.substr(position, end - position));
        position = end;
    }
    return words;
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) return emit_points(0);
        std::ifstream input(argv[1]);
        int rows, columns;
        input >> rows >> columns;
        std::vector<std::string> grid(rows);
        for (auto& row : grid) input >> row;
        int blue_count;
        input >> blue_count;
        std::vector<Base> blue(blue_count), red;
        std::vector<int> blue_at(rows * columns, -1), red_at(rows * columns, -1);
        for (int index = 0; index < blue_count; ++index) {
            int row, column;
            input >> row >> column >> blue[index].fuel_supply >> blue[index].missile_supply >> blue[index].defense >> blue[index].value;
            blue_at[row * columns + column] = index;
        }
        int red_count;
        input >> red_count;
        red.resize(red_count);
        long long total_value = 0;
        for (int index = 0; index < red_count; ++index) {
            int row, column;
            input >> row >> column >> red[index].fuel_supply >> red[index].missile_supply >> red[index].defense >> red[index].value;
            red_at[row * columns + column] = index;
            red[index].destroyed = red[index].defense == 0;
            total_value += red[index].value;
        }
        int fighter_count;
        input >> fighter_count;
        std::vector<Fighter> fighters(fighter_count);
        for (auto& fighter : fighters) input >> fighter.row >> fighter.column >> fighter.fuel_capacity >> fighter.missile_capacity;
        if (!input) return emit_points(0);

        std::ifstream output(argv[2], std::ios::binary | std::ios::ate);
        if (!output) return emit_points(0);
        const std::streamoff output_size = output.tellg();
        if (output_size < 0 || output_size > 64 * 1024 * 1024) return emit_points(0);
        output.seekg(0);
        std::string data(static_cast<std::size_t>(output_size), '\0');
        if (!data.empty()) output.read(data.data(), output_size);
        const int delta_row[] = {-1, 1, 0, 0}, delta_column[] = {0, 0, -1, 1};
        long long score_value = 0;
        int frames = 0;
        bool after_last_frame = false;
        std::size_t position = 0;
        while (position <= data.size() && !after_last_frame) {
            std::size_t end = data.find('\n', position);
            if (end == std::string::npos) end = data.size();
            std::string_view line(data.data() + position, end - position);
            auto words = split_line(line);
            if (words.size() == 1 && words[0] == "OK") {
                ++frames;
                for (auto& fighter : fighters) fighter.moved = false;
                if (frames == 15000) after_last_frame = true;
            } else if (!words.empty()) {
                long long identifier = -1, direction = -1, amount = -1;
                bool shape = false;
                if (words[0] == "move") shape = words.size() == 3 && parse_integer(words[1], identifier) && parse_integer(words[2], direction);
                else if (words[0] == "fuel" || words[0] == "missile")
                    shape = words.size() == 3 && parse_integer(words[1], identifier) && parse_integer(words[2], amount);
                else if (words[0] == "attack") shape = words.size() == 4 && parse_integer(words[1], identifier) &&
                    parse_integer(words[2], direction) && parse_integer(words[3], amount);
                if (shape && identifier >= 0 && identifier < fighter_count) {
                    Fighter& fighter = fighters[identifier];
                    if (words[0] == "move") {
                        if (!fighter.moved && direction >= 0 && direction < 4 && fighter.fuel > 0) {
                            const int next_row = fighter.row + delta_row[direction];
                            const int next_column = fighter.column + delta_column[direction];
                            if (next_row >= 0 && next_row < rows && next_column >= 0 && next_column < columns) {
                                const int target = red_at[next_row * columns + next_column];
                                if (target < 0 || red[target].destroyed) {
                                    fighter.row = next_row; fighter.column = next_column;
                                    --fighter.fuel; fighter.moved = true;
                                }
                            }
                        }
                    } else if (words[0] == "fuel" || words[0] == "missile") {
                        const int base_index = blue_at[fighter.row * columns + fighter.column];
                        if (base_index >= 0 && amount > 0) {
                            Base& base = blue[base_index];
                            if (words[0] == "fuel") {
                                if (amount <= base.fuel_supply && amount <= fighter.fuel_capacity - fighter.fuel) {
                                    base.fuel_supply -= amount; fighter.fuel += amount;
                                }
                            } else if (amount <= base.missile_supply && amount <= fighter.missile_capacity - fighter.missiles) {
                                base.missile_supply -= amount; fighter.missiles += amount;
                            }
                        }
                    } else if (words[0] == "attack" && direction >= 0 && direction < 4 && amount > 0 && amount <= fighter.missiles) {
                        const int target_row = fighter.row + delta_row[direction];
                        const int target_column = fighter.column + delta_column[direction];
                        if (target_row >= 0 && target_row < rows && target_column >= 0 && target_column < columns) {
                            const int target = red_at[target_row * columns + target_column];
                            if (target >= 0 && !red[target].destroyed) {
                                fighter.missiles -= amount;
                                red[target].received += amount;
                                if (red[target].received >= red[target].defense) {
                                    red[target].destroyed = true;
                                    score_value += red[target].value;
                                }
                            }
                        }
                    }
                }
            }
            if (end == data.size()) { position = data.size(); break; }
            position = end + 1;
        }
        if (after_last_frame) {
            for (; position < data.size(); ++position)
                if (!std::isspace(static_cast<unsigned char>(data[position]))) return emit_points(0);
        }
        const double low = total_value > 0 ? 100.0 * score_value / total_value : 0.0;
        const double points = low <= 60.0 ? std::max(0.0, low) :
            std::min(100.0, 60.0 + std::log(static_cast<double>(score_value) / (0.6 * total_value)));
        return emit_points(points);
    } catch (...) {
        return emit_points(0);
    }
}

