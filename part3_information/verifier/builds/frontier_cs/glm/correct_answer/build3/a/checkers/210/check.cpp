#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

using namespace std;

struct BlueBase { int x, y, fuel, missiles; };
struct RedBase { int x, y, defense, value, damage; bool destroyed; };
struct Fighter { int x, y, fuelCap, missileCap, fuel, missiles; };

static bool isBlueCell(const vector<string> &grid, int x, int y) {
    return grid[x][y] == '*';
}

static bool redDestroyedAt(int x, int y);

static void tryMove(const vector<string> &grid, Fighter &fighter, int direction) {
    static const int dx[] = {-1, 1, 0, 0};
    static const int dy[] = {0, 0, -1, 1};
    if (direction < 0 || direction > 3 || fighter.fuel <= 0) return;
    int nx = fighter.x + dx[direction], ny = fighter.y + dy[direction];
    if (nx < 0 || nx >= (int)grid.size() || ny < 0 || ny >= (int)grid[0].size()) return;
    if (grid[nx][ny] == '#' && !redDestroyedAt(nx, ny)) return;
    fighter.x = nx; fighter.y = ny; --fighter.fuel;
}

vector<RedBase> redBases;
static bool redDestroyedAt(int x, int y) {
    for (const auto &base : redBases) if (base.x == x && base.y == y) return base.destroyed;
    return false;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0\n";
        return 0;
    }
    ifstream in(argv[1]), output(argv[2]);
    if (!in || !output) {
        cout << "POINTS 0\n";
        return 0;
    }
    int n, m;
    if (!(in >> n >> m) || n < 1 || n > 200 || m < 1 || m > 200) {
        cout << "POINTS 0\n";
        return 0;
    }
    vector<string> grid(n);
    for (auto &row : grid) {
        if (!(in >> row) || (int)row.size() != m) {
            cout << "POINTS 0\n";
            return 0;
        }
        for (char cell : row) if (cell != '.' && cell != '*' && cell != '#') {
            cout << "POINTS 0\n";
            return 0;
        }
    }
    int blueCount;
    if (!(in >> blueCount) || blueCount < 0) {
        cout << "POINTS 0\n";
        return 0;
    }
    vector<BlueBase> blueBases(blueCount);
    for (auto &base : blueBases) {
        int ignoredDefense, ignoredValue;
        if (!(in >> base.x >> base.y >> base.fuel >> base.missiles >> ignoredDefense >> ignoredValue) ||
            base.x < 0 || base.x >= n || base.y < 0 || base.y >= m ||
            base.fuel < 0 || base.fuel > 1000 || base.missiles < 0 || base.missiles > 2000 ||
            ignoredDefense < 0 || ignoredDefense > 10 || ignoredValue < 0 || ignoredValue > 250 ||
            !isBlueCell(grid, base.x, base.y)) {
            cout << "POINTS 0\n";
            return 0;
        }
    }
    int redCount;
    if (!(in >> redCount) || redCount < 0) {
        cout << "POINTS 0\n";
        return 0;
    }
    redBases.resize(redCount);
    long long totalValue = 0;
    for (auto &base : redBases) {
        int fuelSupply, missileSupply;
        if (!(in >> base.x >> base.y >> fuelSupply >> missileSupply >> base.defense >> base.value) ||
            base.x < 0 || base.x >= n || base.y < 0 || base.y >= m ||
            fuelSupply < 0 || fuelSupply > 1000 || missileSupply < 0 || missileSupply > 2000 ||
            base.defense < 0 || base.defense > 10 || base.value < 0 || base.value > 250 ||
            grid[base.x][base.y] != '#') {
            cout << "POINTS 0\n";
            return 0;
        }
        base.damage = 0;
        base.destroyed = base.defense == 0;
        totalValue += base.value;
    }
    int fighterCount;
    if (!(in >> fighterCount) || fighterCount < 1 || fighterCount > 10) {
        cout << "POINTS 0\n";
        return 0;
    }
    vector<Fighter> fighters(fighterCount);
    for (auto &fighter : fighters) {
        if (!(in >> fighter.x >> fighter.y >> fighter.fuelCap >> fighter.missileCap) ||
            fighter.x < 0 || fighter.x >= n || fighter.y < 0 || fighter.y >= m ||
            fighter.fuelCap < 1 || fighter.fuelCap > 1000 ||
            fighter.missileCap < 1 || fighter.missileCap > 1000 ||
            grid[fighter.x][fighter.y] != '*') {
            cout << "POINTS 0\n";
            return 0;
        }
        fighter.fuel = fighter.missiles = 0;
    }
    string extra;
    if (in >> extra) {
        cout << "POINTS 0\n";
        return 0;
    }

    string line;
    int frame = 0;
    while (getline(output, line) && frame <= 15000) {
        line.erase(remove(line.begin(), line.end(), '\r'), line.end());
        if (line.empty()) continue;
        if (line == "OK") {
            ++frame;
            if (frame > 15000) {
                cout << "POINTS 0\n";
                return 0;
            }
            continue;
        }
        if (frame >= 15000) break;
        istringstream parse(line);
        string command;
        if (!(parse >> command)) continue;
        if (command == "move") {
            int id, direction;
            if (parse >> id >> direction && id >= 0 && id < fighterCount) tryMove(grid, fighters[id], direction);
        } else if (command == "attack") {
            int id, direction, count;
            static const int dx[] = {-1, 1, 0, 0};
            static const int dy[] = {0, 0, -1, 1};
            if (parse >> id >> direction >> count && id >= 0 && id < fighterCount &&
                direction >= 0 && direction <= 3 && count > 0 && count <= fighters[id].missiles) {
                int tx = fighters[id].x + dx[direction], ty = fighters[id].y + dy[direction];
                for (auto &base : redBases) {
                    if (base.x == tx && base.y == ty && !base.destroyed) {
                        fighters[id].missiles -= count;
                        base.damage += count;
                        if (base.damage >= base.defense) base.destroyed = true;
                        break;
                    }
                }
            }
        } else if (command == "fuel") {
            int id, count;
            if (parse >> id >> count && id >= 0 && id < fighterCount && count >= 0 &&
                isBlueCell(grid, fighters[id].x, fighters[id].y)) {
                for (auto &base : blueBases) if (base.x == fighters[id].x && base.y == fighters[id].y) {
                    int amount = min({count, base.fuel, fighters[id].fuelCap - fighters[id].fuel});
                    if (amount == count) {
                        base.fuel -= amount;
                        fighters[id].fuel += amount;
                    }
                    break;
                }
            }
        } else if (command == "missile") {
            int id, count;
            if (parse >> id >> count && id >= 0 && id < fighterCount && count >= 0 &&
                isBlueCell(grid, fighters[id].x, fighters[id].y)) {
                for (auto &base : blueBases) if (base.x == fighters[id].x && base.y == fighters[id].y) {
                    int amount = min({count, base.missiles, fighters[id].missileCap - fighters[id].missiles});
                    if (amount == count) {
                        base.missiles -= amount;
                        fighters[id].missiles += amount;
                    }
                    break;
                }
            }
        }
    }

    long long destroyedValue = 0;
    for (const auto &base : redBases) if (base.destroyed) destroyedValue += base.value;
    double points;
    if (totalValue == 0) points = 0.0;
    else {
        double ratio = (double)destroyedValue / totalValue;
        double low = 100.0 * ratio;
        points = (low <= 60.0) ? max(0.0, low) : min(100.0, 60.0 + log(ratio / 0.6));
    }
    cout << "POINTS " << fixed << setprecision(10) << max(0.0, min(100.0, points)) << '\n';
}
