#include "../scoring.hpp"
#include <array>
#include <cctype>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

using namespace std;

struct Base {
    long long x = 0, y = 0, fuel = 0, missiles = 0, defense = 0, value = 0;
};

struct Fighter {
    long long x = 0, y = 0, capacity_fuel = 0, capacity_missiles = 0;
    long long fuel = 0, missiles = 0;
    bool moved = false;
};

static vector<string> split(const string& line) {
    vector<string> parts;
    istringstream stream(line);
    string token;
    while (stream >> token) {
        parts.push_back(token);
        if (parts.size() > 16) break;
    }
    return parts;
}

static bool parse_ll(const string& token, long long& value) {
    if (token.empty() || token.size() > 18) return false;
    size_t pos = 0;
    try {
        value = stoll(token, &pos, 10);
    } catch (...) {
        return false;
    }
    return pos == token.size();
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw GraderError("checker arguments");
        ifstream input(argv[1]), output(argv[2]);
        if (!input || !output) throw GraderError("cannot open input/output");
        Reader in(input, 4 << 20);
        long long n = in.next_ll(1, 200), m = in.next_ll(1, 200);
        vector<string> map(n);
        for (long long r = 0; r < n; r++) {
            string row;
            if (!in.next(row, 300)) throw GraderError("missing input row");
            map[r] = row;
            if ((long long)map[r].size() != m) throw GraderError("bad input row");
            for (char ch : map[r]) if (ch != '#' && ch != '*' && ch != '.') throw GraderError("bad input cell");
        }
        long long blue_count = in.next_ll(0, n * m);
        vector<Base> blue(blue_count);
        unordered_map<long long,long long> blue_at;
        for (long long i = 0; i < blue_count; i++) {
            blue[i].x = in.next_ll(0, n-1); blue[i].y = in.next_ll(0, m-1);
            blue[i].fuel = in.next_ll(0, 1000); blue[i].missiles = in.next_ll(0, 2000);
            blue[i].defense = in.next_ll(0, 10); blue[i].value = in.next_ll(0, 250);
            if (map[blue[i].x][blue[i].y] != '*') throw GraderError("blue base mismatch");
            long long key = blue[i].x * m + blue[i].y;
            if (!blue_at.emplace(key, i).second) throw GraderError("duplicate blue base");
        }
        long long red_count = in.next_ll(0, n * m);
        vector<Base> red(red_count);
        vector<char> destroyed(red_count, 0);
        unordered_map<long long,long long> red_at;
        double best = 0;
        for (long long i = 0; i < red_count; i++) {
            red[i].x = in.next_ll(0, n-1); red[i].y = in.next_ll(0, m-1);
            red[i].fuel = in.next_ll(0, 1000); red[i].missiles = in.next_ll(0, 2000);
            red[i].defense = in.next_ll(0, 10); red[i].value = in.next_ll(0, 250);
            if (map[red[i].x][red[i].y] != '#') throw GraderError("red base mismatch");
            long long key = red[i].x * m + red[i].y;
            if (!red_at.emplace(key, i).second) throw GraderError("duplicate red base");
            best += red[i].value;
            destroyed[i] = red[i].defense == 0;
        }
        long long k = in.next_ll(1, 10);
        vector<Fighter> fighters(k);
        for (long long i = 0; i < k; i++) {
            fighters[i].x = in.next_ll(0, n-1); fighters[i].y = in.next_ll(0, m-1);
            fighters[i].capacity_fuel = in.next_ll(1, 1000);
            fighters[i].capacity_missiles = in.next_ll(1, 1000);
            if (map[fighters[i].x][fighters[i].y] != '*') throw GraderError("fighter not on blue base");
        }

        const long long frame_limit = 15000;
        const size_t output_limit = 64 << 20;
        long long frames = 0;
        double value = 0;
        string line;
        size_t bytes = 0;
        bool unclosed_frame = false;
        while (true) {
            if (!getline(output, line)) break;
            bytes += line.size() + 1;
            if (bytes > output_limit) throw OutputError("output too large");
            if (!line.empty() && line.back() == '\r') line.pop_back();
            vector<string> parts = split(line);
            if (parts.empty()) continue;
            if (parts.size() == 1 && parts[0] == "OK") {
                for (auto& fighter : fighters) fighter.moved = false;
                frames++;
                unclosed_frame = false;
                if (frames == frame_limit) {
                    while (getline(output, line)) {
                        bytes += line.size() + 1;
                        if (bytes > output_limit) throw OutputError("output too large");
                        if (!line.empty() && line.back() == '\r') line.pop_back();
                        for (unsigned char ch : line) if (!isspace(ch)) throw OutputError("content after final frame");
                    }
                    break;
                }
                continue;
            }
            unclosed_frame = true;
            if (parts.size() < 3 || parts.size() > 4) continue;
            const string& command = parts[0];
            long long id;
            if (!parse_ll(parts[1], id) || id < 0 || id >= k) continue;
            Fighter& fighter = fighters[id];
            if (command == "move" && parts.size() == 3) {
                long long dir;
                if (!parse_ll(parts[2], dir) || dir < 0 || dir > 3 || fighter.moved || fighter.fuel == 0) continue;
                long long nx = fighter.x, ny = fighter.y;
                if (dir == 0) nx--; else if (dir == 1) nx++;
                else if (dir == 2) ny--; else ny++;
                bool blocked = nx < 0 || nx >= n || ny < 0 || ny >= m;
                if (!blocked) {
                    auto it = red_at.find(nx * m + ny);
                    blocked = it != red_at.end() && !destroyed[it->second];
                }
                if (blocked) continue;
                fighter.x = nx; fighter.y = ny; fighter.fuel--; fighter.moved = true;
            } else if (command == "attack" && parts.size() == 4) {
                long long dir, count;
                if (!parse_ll(parts[2], dir) || !parse_ll(parts[3], count)) continue;
                if (dir < 0 || dir > 3 || count <= 0 || count > fighter.missiles) continue;
                long long tx = fighter.x, ty = fighter.y;
                if (dir == 0) tx--; else if (dir == 1) tx++;
                else if (dir == 2) ty--; else ty++;
                auto it = red_at.find(tx * m + ty);
                if (it == red_at.end() || destroyed[it->second]) continue;
                long long base = it->second;
                fighter.missiles -= count;
                red[base].defense -= count;
                if (red[base].defense == 0) {
                    destroyed[base] = 1;
                    value += red[base].value;
                }
            } else if (command == "fuel" && parts.size() == 3) {
                long long count;
                if (!parse_ll(parts[2], count) || count <= 0) continue;
                auto it = blue_at.find(fighter.x * m + fighter.y);
                if (it == blue_at.end()) continue;
                Base& base = blue[it->second];
                if (count > base.fuel || count > fighter.capacity_fuel - fighter.fuel) continue;
                base.fuel -= count; fighter.fuel += count;
            } else if (command == "missile" && parts.size() == 3) {
                long long count;
                if (!parse_ll(parts[2], count) || count <= 0) continue;
                auto it = blue_at.find(fighter.x * m + fighter.y);
                if (it == blue_at.end()) continue;
                Base& base = blue[it->second];
                if (count > base.missiles || count > fighter.capacity_missiles - fighter.missiles) continue;
                base.missiles -= count; fighter.missiles += count;
            }
        }
        (void)unclosed_frame;
        print_points(ratio_score(value, best));
    } catch (const OutputError& e) {
        cerr << "invalid: " << e.what() << '\n';
        print_points(0);
    } catch (const exception& e) {
        cerr << "grader error: " << e.what() << '\n';
        return 2;
    }
}
