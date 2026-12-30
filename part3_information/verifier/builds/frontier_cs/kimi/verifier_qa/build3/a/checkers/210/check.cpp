#include "../common.hpp"
#include <sstream>
#include <vector>

struct Base { int x, y, fuel, missiles, defense, value, damage = 0; bool destroyed = false; };
struct Fighter { int x, y, capacity_fuel, capacity_missiles, fuel = 0, missiles = 0; bool moved = false; };
static bool parse_integer(const std::string &token, int &value) {
    if (token.empty()) return false;
    char *end = nullptr; errno = 0;
    long parsed = std::strtol(token.c_str(), &end, 10);
    if (errno == ERANGE || end != token.c_str() + token.size() || parsed < std::numeric_limits<int>::min() || parsed > std::numeric_limits<int>::max()) return false;
    value = parsed; return true;
}
int main(int argc, char **argv) {
    if (argc < 3) return points(0);
    FILE *input_file = std::fopen(argv[1], "rb");
    int n, m;
    if (!input_file || std::fscanf(input_file, "%d %d", &n, &m) != 2 || n < 1 || m < 1 || n > 200 || m > 200) return points(0);
    std::vector<std::string> grid(n);
    for (auto &row : grid) { char buffer[256]; if (std::fscanf(input_file, "%255s", buffer) != 1) { std::fclose(input_file); return points(0); } row = buffer; }
    auto read_bases = [&](int count, std::vector<Base> &bases) {
        for (int i = 0; i < count; ++i) {
            Base base;
            if (std::fscanf(input_file, "%d %d %d %d %d %d", &base.x, &base.y, &base.fuel, &base.missiles, &base.defense, &base.value) != 6) return false;
            bases.push_back(base);
        }
        return true;
    };
    int blue_count, red_count;
    if (std::fscanf(input_file, "%d", &blue_count) != 1) { std::fclose(input_file); return points(0); }
    std::vector<Base> blue;
    if (!read_bases(blue_count, blue) || std::fscanf(input_file, "%d", &red_count) != 1) { std::fclose(input_file); return points(0); }
    std::vector<Base> red;
    if (!read_bases(red_count, red)) { std::fclose(input_file); return points(0); }
    int fighter_count;
    if (std::fscanf(input_file, "%d", &fighter_count) != 1) { std::fclose(input_file); return points(0); }
    std::vector<Fighter> fighters(fighter_count);
    for (auto &fighter : fighters) if (std::fscanf(input_file, "%d %d %d %d", &fighter.x, &fighter.y, &fighter.capacity_fuel, &fighter.capacity_missiles) != 4) { std::fclose(input_file); return points(0); }
    std::fclose(input_file);
    std::vector<std::vector<int>> red_at(n, std::vector<int>(m, -1)), blue_at(n, std::vector<int>(m, -1));
    long long total_value = 0;
    for (int i = 0; i < red_count; ++i) {
        red_at[red[i].x][red[i].y] = i; total_value += red[i].value;
        if (red[i].defense == 0) red[i].destroyed = true;
    }
    for (int i = 0; i < blue_count; ++i) blue_at[blue[i].x][blue[i].y] = i;
    FILE *output_file = std::fopen(argv[2], "rb");
    if (!output_file) return points(0);
    struct stat information {};
    if (fstat(fileno(output_file), &information) == 0 && information.st_size > (64LL << 20)) { std::fclose(output_file); return points(0); }
    std::string data, buffer(65536, '\0');
    size_t amount;
    while ((amount = std::fread(&buffer[0], 1, buffer.size(), output_file)) != 0) data.append(buffer.data(), amount);
    std::fclose(output_file);
    size_t start = 0;
    int frames = 0;
    bool overflow = false;
    const int dx[4] = {-1,1,0,0}, dy[4] = {0,0,-1,1};
    while (start < data.size()) {
        size_t end = data.find('\n', start);
        if (end == std::string::npos) end = data.size();
        std::string line = data.substr(start, end - start);
        start = end + (end < data.size());
        if (!line.empty() && line.back() == '\r') line.pop_back();
        std::istringstream stream(line);
        std::string command;
        if (!(stream >> command)) continue;
        if (frames >= 15000) { overflow = true; break; }
        if (command == "OK") {
            std::string extra;
            if (stream >> extra) continue;
            ++frames;
            for (auto &fighter : fighters) fighter.moved = false;
            continue;
        }
        std::vector<std::string> tokens;
        std::string token;
        while (stream >> token) tokens.push_back(token);
        int id, direction, count;
        auto valid_id = [&]() { return id >= 0 && id < fighter_count; };
        if (command == "move" && tokens.size() == 2 && parse_integer(tokens[0], id) && parse_integer(tokens[1], direction) && valid_id() && direction >= 0 && direction < 4) {
            Fighter &fighter = fighters[id];
            if (fighter.moved || fighter.fuel <= 0) continue;
            int x = fighter.x + dx[direction], y = fighter.y + dy[direction];
            if (x < 0 || x >= n || y < 0 || y >= m) continue;
            int target = red_at[x][y];
            if (target >= 0 && !red[target].destroyed) continue;
            fighter.x = x; fighter.y = y; --fighter.fuel; fighter.moved = true;
        } else if (command == "attack" && tokens.size() == 3 && parse_integer(tokens[0], id) && parse_integer(tokens[1], direction) && parse_integer(tokens[2], count) && valid_id() && direction >= 0 && direction < 4 && count > 0) {
            Fighter &fighter = fighters[id];
            if (count > fighter.missiles) continue;
            int x = fighter.x + dx[direction], y = fighter.y + dy[direction];
            if (x < 0 || x >= n || y < 0 || y >= m) continue;
            int target = red_at[x][y];
            if (target < 0 || red[target].destroyed) continue;
            fighter.missiles -= count;
            red[target].damage += count;
            if (red[target].damage >= red[target].defense) red[target].destroyed = true;
        } else if ((command == "fuel" || command == "missile") && tokens.size() == 2 && parse_integer(tokens[0], id) && parse_integer(tokens[1], count) && valid_id() && count > 0) {
            Fighter &fighter = fighters[id];
            int base_id = blue_at[fighter.x][fighter.y];
            if (base_id < 0) continue;
            Base &base = blue[base_id];
            if (command == "fuel") {
                if (count > base.fuel || count > fighter.capacity_fuel - fighter.fuel) continue;
                base.fuel -= count; fighter.fuel += count;
            } else {
                if (count > base.missiles || count > fighter.capacity_missiles - fighter.missiles) continue;
                base.missiles -= count; fighter.missiles += count;
            }
        }
    }
    if (overflow) return points(0);
    long long destroyed_value = 0;
    for (const Base &base : red) if (base.destroyed && base.defense > 0) destroyed_value += base.value;
    double low = total_value > 0 ? 100.0 * destroyed_value / total_value : 0.0;
    double result = low <= 60.0 ? std::max(0.0, low) : std::min(100.0, 60.0 + std::log(static_cast<double>(destroyed_value) / (0.6 * total_value)));
    return points(result);
}
