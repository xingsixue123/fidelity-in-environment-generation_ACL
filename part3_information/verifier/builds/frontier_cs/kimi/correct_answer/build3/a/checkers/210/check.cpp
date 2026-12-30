#include "../common.hpp"
using namespace std;
using checker::Reader;

struct BlueBase { int x, y, fuel, missiles; };
struct RedBase { int x, y, defense, value, damage = 0; bool destroyed = false; };
struct Fighter { int x, y, fuelCapacity, missileCapacity, fuel = 0, missiles = 0; };

static bool number(const string &text, int &value) {
    if (text.empty() || text.size() > 100) return false;
    auto result = from_chars(text.data(), text.data()+text.size(), value);
    return result.ec == errc() && result.ptr == text.data()+text.size();
}

int main(int argc, char **argv) {
    try {
        if (argc < 3) return checker::finish(0);
        Reader input(argv[1]);
        int n, m;
        if (!input.integer(n) || !input.integer(m)) return checker::finish(0);
        vector<string> grid(n);
        for (string &row : grid) if (!input.token(row)) return checker::finish(0);
        int blueCount;
        if (!input.integer(blueCount) || blueCount < 0) return checker::finish(0);
        vector<BlueBase> blue(blueCount);
        vector<int> blueAt(n*m, -1);
        for (int i = 0; i < blueCount; ++i) {
            int unusedD, unusedV;
            BlueBase &base = blue[i];
            if (!input.integer(base.x) || !input.integer(base.y) || !input.integer(base.fuel) ||
                !input.integer(base.missiles) || !input.integer(unusedD) || !input.integer(unusedV))
                return checker::finish(0);
            if (base.x < 0 || base.x >= n || base.y < 0 || base.y >= m) return checker::finish(0);
            if (blueAt[base.x*m+base.y] == -1) blueAt[base.x*m+base.y] = i;
        }
        int redCount;
        if (!input.integer(redCount) || redCount < 0) return checker::finish(0);
        vector<RedBase> red(redCount);
        vector<int> redAt(n*m, -1);
        long long bestPossible = 0, reward = 0;
        for (int i = 0; i < redCount; ++i) {
            int unusedG, unusedC;
            RedBase &base = red[i];
            if (!input.integer(base.x) || !input.integer(base.y) || !input.integer(unusedG) ||
                !input.integer(unusedC) || !input.integer(base.defense) || !input.integer(base.value))
                return checker::finish(0);
            if (base.x < 0 || base.x >= n || base.y < 0 || base.y >= m) return checker::finish(0);
            if (redAt[base.x*m+base.y] == -1) redAt[base.x*m+base.y] = i;
            bestPossible += base.value;
            if (base.defense <= 0) {
                base.destroyed = true;
                reward += base.value;
            }
        }
        int fighterCount;
        if (!input.integer(fighterCount) || fighterCount < 1 || fighterCount > 10)
            return checker::finish(0);
        vector<Fighter> fighters(fighterCount);
        for (Fighter &fighter : fighters)
            if (!input.integer(fighter.x) || !input.integer(fighter.y) ||
                !input.integer(fighter.fuelCapacity) || !input.integer(fighter.missileCapacity))
                return checker::finish(0);

        FILE *file = fopen(argv[2], "rb");
        if (!file) return checker::finish(0);
        const int dx[4] = {-1,1,0,0}, dy[4] = {0,0,-1,1};
        vector<unsigned char> moved(fighterCount);
        long long bytesLeft = 64LL*1024*1024;
        int frames = 0;
        bool stopped = false;
        while (frames < 15000 && !stopped) {
            char buffer[4096];
            if (!fgets(buffer, sizeof(buffer), file)) break;
            string line(buffer);
            bytesLeft -= line.size();
            bool complete = !line.empty() && line.back() == '\n';
            bool oversized = false;
            while (!complete) {
                if (!fgets(buffer, sizeof(buffer), file)) { complete = true; break; }
                size_t length = strlen(buffer);
                bytesLeft -= length;
                oversized = true;
                if (bytesLeft <= 0) { stopped = true; break; }
                if (buffer[length-1] == '\n') complete = true;
            }
            if (bytesLeft <= 0) break;
            if (oversized) continue;
            while (!line.empty() && (line.back() == '\n' || line.back() == '\r')) line.pop_back();
            istringstream stream(line);
            vector<string> tokens;
            string token;
            while (stream >> token) tokens.push_back(token);
            if (tokens.size() == 1 && tokens[0] == "OK") {
                ++frames;
                fill(moved.begin(), moved.end(), 0);
                continue;
            }
            if (tokens.empty()) continue;
            vector<int> arguments(tokens.size()-1);
            bool numeric = true;
            for (size_t i = 1; i < tokens.size(); ++i) if (!number(tokens[i], arguments[i-1])) numeric = false;
            if (!numeric) continue;
            if (tokens[0] == "move" && arguments.size() == 2) {
                int id = arguments[0], direction = arguments[1];
                if (id < 0 || id >= fighterCount || direction < 0 || direction > 3 || moved[id]) continue;
                Fighter &fighter = fighters[id];
                int xx = fighter.x + dx[direction], yy = fighter.y + dy[direction];
                if (fighter.fuel <= 0 || xx < 0 || xx >= n || yy < 0 || yy >= m) continue;
                int target = redAt[xx*m+yy];
                if (target >= 0 && !red[target].destroyed) continue;
                fighter.x = xx; fighter.y = yy; --fighter.fuel; moved[id] = 1;
            } else if (tokens[0] == "attack" && arguments.size() == 3) {
                int id = arguments[0], direction = arguments[1], count = arguments[2];
                if (id < 0 || id >= fighterCount || direction < 0 || direction > 3 || count <= 0) continue;
                Fighter &fighter = fighters[id];
                int xx = fighter.x + dx[direction], yy = fighter.y + dy[direction];
                if (xx < 0 || xx >= n || yy < 0 || yy >= m || count > fighter.missiles) continue;
                int target = redAt[xx*m+yy];
                if (target < 0 || red[target].destroyed) continue;
                fighter.missiles -= count;
                RedBase &base = red[target];
                base.damage += count;
                if (base.damage >= base.defense) {
                    base.destroyed = true;
                    reward += base.value;
                }
            } else if ((tokens[0] == "fuel" || tokens[0] == "missile") && arguments.size() == 2) {
                int id = arguments[0], count = arguments[1];
                if (id < 0 || id >= fighterCount || count <= 0) continue;
                Fighter &fighter = fighters[id];
                int baseId = blueAt[fighter.x*m+fighter.y];
                if (baseId < 0) continue;
                BlueBase &base = blue[baseId];
                if (tokens[0] == "fuel") {
                    if (count > base.fuel || count > fighter.fuelCapacity-fighter.fuel) continue;
                    base.fuel -= count; fighter.fuel += count;
                } else {
                    if (count > base.missiles || count > fighter.missileCapacity-fighter.missiles) continue;
                    base.missiles -= count; fighter.missiles += count;
                }
            }
        }
        fclose(file);
        if (bestPossible <= 0) return checker::finish(0);
        long double low = 100.0L * reward / bestPossible;
        double points = low <= 60 ? max(0.0L, low)
                                  : min(100.0L, 60.0L + log((long double)reward/(0.6L*bestPossible)));
        return checker::finish(points);
    } catch (const exception &error) { return checker::finish(0, error.what()); }
      catch (...) { return checker::finish(0); }
}
