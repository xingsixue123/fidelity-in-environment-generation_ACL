#include <bits/stdc++.h>
using namespace std;

static void print_points(double p) {
    p = max(0.0, min(100.0, p));
    cout << fixed << setprecision(6) << p << std::endl;
    cout.flush();
}

static bool readNonnegative(const string &s, long long &value) {
    if (s.empty() || s.size() > 18) return false;
    for (unsigned char c : s) if (c < '0' || c > '9') return false;
    value = stoll(s);
    return true;
}

struct Fighter {
    int x, y;
    long long fuel, missiles, fuelCap, missileCap;
};

struct Base {
    int x, y, defense;
    long long value, fuelSupply, missileSupply;
    bool red, destroyed = false;
};

int main(int argc, char **argv) {
    if (argc != 4) { print_points(0); return 0; }
    ifstream in(argv[1]);
    if (!in) { print_points(0); return 0; }

    int n, m;
    if (!(in >> n >> m) || n < 1 || n > 200 || m < 1 || m > 200) { print_points(0); return 0; }
    vector<string> grid(n);
    for (int i = 0; i < n; i++) {
        if (!(in >> grid[i]) || (int)grid[i].size() != m) { print_points(0); return 0; }
        for (char c : grid[i]) if (c != '.' && c != '*' && c != '#') { print_points(0); return 0; }
    }

    vector<Base> bases;
    auto readBases = [&](bool red) {
        int count;
        if (!(in >> count) || count < 0 || count > n * m) { print_points(0); return false; }
        for (int i = 0; i < count; i++) {
            int x, y;
            long long g, c, d, v;
            if (!(in >> x >> y >> g >> c >> d >> v)) { print_points(0); return false; }
            if (x < 0 || x >= n || y < 0 || y >= m || g < 0 || g > 1000 ||
                c < 0 || c > 2000 || d < 0 || d > 10 || v < 0 || v > 250) { print_points(0); return false; }
            char expected = red ? '#' : '*';
            if (grid[x][y] != expected) { print_points(0); return false; }
            bases.push_back({x, y, (int)d, v, g, c, red, false});
        }
        return true;
    };

    if (!readBases(false)) return 0;
    if (!readBases(true)) return 0;

    int k;
    if (!(in >> k) || k < 1 || k > 10) { print_points(0); return 0; }
    vector<Fighter> fighters;
    for (int i = 0; i < k; i++) {
        int x, y;
        long long G, C;
        if (!(in >> x >> y >> G >> C) || x < 0 || x >= n || y < 0 || y >= m ||
            G < 1 || G > 1000 || C < 1 || C > 1000 || grid[x][y] != '*') { print_points(0); return 0; }
        fighters.push_back({x, y, 0, 0, G, C});
    }

    long long width = 0, destroyedValue = 0;
    for (Base &base : bases) {
        if (!base.red) continue;
        width += base.value;
        if (base.defense <= 0) {
            base.destroyed = true;
            destroyedValue += base.value;
        }
    }

    ifstream out(argv[2]);
    if (!out) { print_points(0); return 0; }
    string line;
    long long linesRead = 0;
    const long long maxLines = 2000000;
    vector<char> usedAction(k, 0);
    while (getline(out, line)) {
        if (++linesRead > maxLines) break;
        istringstream is(line);
        string command;
        if (!(is >> command)) continue;
        if (command == "OK") {
            fill(usedAction.begin(), usedAction.end(), 0);
            continue;
        }

        string idToken;
        long long id, dir, count;
        if (!(is >> idToken)) continue;
        if (!readNonnegative(idToken, id) || id >= k) continue;

        if (command == "move") {
            if (!(is >> dir) || dir < 0 || dir > 3 || (is >> ws, is.peek() != EOF)) continue;
            static const int dx[] = {-1, 1, 0, 0};
            static const int dy[] = {0, 0, -1, 1};
            int nx = fighters[id].x + dx[dir], ny = fighters[id].y + dy[dir];
            if (fighters[id].fuel <= 0 || nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            if (grid[nx][ny] == '#') {
                bool freeCell = true;
                for (const Base &base : bases) if (base.red && base.x == nx && base.y == ny && !base.destroyed) freeCell = false;
                if (!freeCell) continue;
            }
            if (usedAction[id]) continue;
            fighters[id].x = nx; fighters[id].y = ny; fighters[id].fuel--;
            usedAction[id] = 1;
        } else if (command == "fuel" || command == "missile") {
            if (!(is >> count) || count < 0 || (is >> ws, is.peek() != EOF)) continue;
            Fighter &fighter = fighters[id];
            if (grid[fighter.x][fighter.y] != '*') continue;
            Base *base = nullptr;
            for (Base &b : bases) if (!b.red && b.x == fighter.x && b.y == fighter.y) base = &b;
            if (!base) continue;
            if (command == "fuel") {
                long long amount = min({count, base->fuelSupply, fighter.fuelCap - fighter.fuel});
                base->fuelSupply -= amount; fighter.fuel += amount;
            } else {
                long long amount = min({count, base->missileSupply, fighter.missileCap - fighter.missiles});
                base->missileSupply -= amount; fighter.missiles += amount;
            }
        } else if (command == "attack") {
            if (!(is >> dir >> count) || dir < 0 || dir > 3 || count < 0 || (is >> ws, is.peek() != EOF)) continue;
            static const int dx[] = {-1, 1, 0, 0};
            static const int dy[] = {0, 0, -1, 1};
            int tx = fighters[id].x + dx[dir], ty = fighters[id].y + dy[dir];
            if (fighters[id].missiles < count || tx < 0 || tx >= n || ty < 0 || ty >= m || usedAction[id]) continue;
            Base *base = nullptr;
            for (Base &b : bases) if (b.red && b.x == tx && b.y == ty && !b.destroyed) base = &b;
            if (!base) continue;
            usedAction[id] = 1;
            fighters[id].missiles -= count;
            base->defense -= count;
            if (base->defense <= 0 && !base->destroyed) {
                base->destroyed = true;
                destroyedValue += base->value;
            }
        }
    }

    double low = width > 0 ? 100.0 * destroyedValue / width : 0.0;
    double points;
    if (low <= 60.0) points = max(0.0, low);
    else points = min(100.0, 60.0 + log(destroyedValue / (0.6 * width)));
    print_points(points);
    return 0;
}
