#include <bits/stdc++.h>
using namespace std;

struct Fighter { int x, y, capacityFuel, capacityMissiles, fuel = 0, missiles = 0; bool moved = false; };
struct Base { int x, y, fuel, missiles, defense, value, received = 0; bool destroyed = false; };

int main(int argc, char **argv) {
    auto fail = [] { puts("POINTS 0"); return 0; };
    if (argc < 3) return fail();
    ifstream in(argv[1]);
    int n,m;
    if (!(in >> n >> m)) return fail();
    vector<string> grid(n);
    for (string &s : grid) in >> s;
    vector<Base> blue, red;
    int nb;
    in >> nb;
    auto readBases = [&](int count, vector<Base> &bases) {
        for (int i = 0; i < count; ++i) {
            Base b;
            in >> b.x >> b.y >> b.fuel >> b.missiles >> b.defense >> b.value;
            bases.push_back(b);
        }
    };
    readBases(nb,blue);
    int nr; in >> nr;
    readBases(nr,red);
    int k; in >> k;
    vector<Fighter> fighters(k);
    for (auto &f : fighters) in >> f.x >> f.y >> f.capacityFuel >> f.capacityMissiles;
    vector<vector<int>> redAt(n, vector<int>(m,-1));
    vector<vector<bool>> blueAt(n, vector<bool>(m));
    vector<vector<int>> blueBaseAt(n, vector<int>(m,-1));
    for (int i = 0; i < nb; ++i) {
        blueAt[blue[i].x][blue[i].y] = true;
        blueBaseAt[blue[i].x][blue[i].y] = i;
    }
    long long totalValue = 0;
    for (int i = 0; i < nr; ++i) {
        redAt[red[i].x][red[i].y] = i;
        totalValue += red[i].value;
        red[i].destroyed = red[i].defense == 0;
    }
    FILE *f = fopen(argv[2], "rb");
    if (!f) return fail();
    error_code fileError;
    if (filesystem::file_size(argv[2], fileError) > (128u << 20) && !fileError) {
        fclose(f); return fail();
    }
    const size_t maxBytes = 128u << 20;
    size_t bytes = 0;
    int frames = 0;
    const int dx[4] = {-1,1,0,0}, dy[4] = {0,0,-1,1};
    bool finishedLimit = false;
    auto invalidId = [&](long long id) { return id < 0 || id >= k; };
    while (frames < 15000) {
        for (auto &fighter : fighters) fighter.moved = false;
        bool closed = false;
        while (true) {
            string line;
            bool oversized = false;
            int c;
            while ((c = fgetc(f)) != EOF) {
                ++bytes;
                if (bytes > maxBytes) { fclose(f); return fail(); }
                if (c == '\n') break;
                if (!oversized && line.size() < 4096) line += char(c);
                else { oversized = true; line.clear(); }
            }
            if (c == EOF && line.empty()) break;
            if (oversized) {
                if (c == EOF) break;
                continue;
            }
            if (!line.empty() && line.back() == '\r') line.pop_back();
            istringstream ss(line);
            vector<string> tokens;
            string command;
            while (ss >> command) tokens.push_back(command);
            if (tokens.empty()) {
                if (c == EOF) break;
                continue;
            }
            command = tokens[0];
            if (command == "OK") {
                if (tokens.size() == 1) { closed = true; break; }
                continue;
            }
            long long id = -1, dir = -1, count = -1;
            auto number = [&](size_t at, long long &v) {
                if (at >= tokens.size()) return false;
                const string &s = tokens[at];
                auto result = from_chars(s.data(), s.data()+s.size(), v);
                return result.ec == errc() && result.ptr == s.data()+s.size();
            };
            if (!number(1,id)) continue;
            if (command == "move") {
                if (tokens.size() != 3 || !number(2,dir)) continue;
                if (invalidId(id) || dir < 0 || dir > 3) continue;
                Fighter &fighter = fighters[id];
                if (fighter.moved || fighter.fuel <= 0) continue;
                int nx = fighter.x + dx[dir], ny = fighter.y + dy[dir];
                if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
                int ri = redAt[nx][ny];
                if (ri >= 0 && !red[ri].destroyed) continue;
                fighter.x = nx; fighter.y = ny;
                --fighter.fuel; fighter.moved = true;
            } else if (command == "fuel" || command == "missile") {
                if (tokens.size() != 3 || !number(2,count)) continue;
                if (invalidId(id) || count <= 0) continue;
                Fighter &fighter = fighters[id];
                if (!blueAt[fighter.x][fighter.y]) continue;
                // Locate the base at this cell; maps contain no overlapping blue bases.
                int bi = blueBaseAt[fighter.x][fighter.y];
                if (bi < 0) continue;
                Base &base = blue[bi];
                if (command == "fuel") {
                    if (count > base.fuel || count > fighter.capacityFuel - fighter.fuel) continue;
                    base.fuel -= count; fighter.fuel += count;
                } else {
                    if (count > base.missiles || count > fighter.capacityMissiles - fighter.missiles) continue;
                    base.missiles -= count; fighter.missiles += count;
                }
            } else if (command == "attack") {
                if (tokens.size() != 4 || !number(2,dir) || !number(3,count)) continue;
                if (invalidId(id) || dir < 0 || dir > 3 || count <= 0) continue;
                Fighter &fighter = fighters[id];
                if (count > fighter.missiles) continue;
                int nx = fighter.x + dx[dir], ny = fighter.y + dy[dir];
                if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
                int ri = redAt[nx][ny];
                if (ri < 0) continue;
                if (red[ri].destroyed) continue;
                fighter.missiles -= count;
                red[ri].received += min<long long>(count, red[ri].defense - red[ri].received);
                if (red[ri].received >= red[ri].defense) red[ri].destroyed = true;
            }
            if (c == EOF) break;
        }
        ++frames;
        if (closed) {
            if (frames == 15000) {
                int extra;
                do extra = fgetc(f); while (extra != EOF && isspace(extra));
                if (extra != EOF) { fclose(f); return fail(); }
                finishedLimit = true;
                break;
            }
            // Peek at the first character after this OK. If it is EOF, finish;
            // otherwise it starts the next frame (or forbidden extra content).
            int c = fgetc(f);
            if (c == EOF) break;
            ungetc(c,f);
        } else break;
    }
    if (!finishedLimit) fclose(f);
    long long value = 0;
    for (auto &b : red) if (b.destroyed && b.defense > 0) value += b.value;
    double low = totalValue ? 100.0 * value / totalValue : 0;
    double points = low <= 60 ? max(0.0,low) : min(100.0,60 + log(double(value)/(0.6*totalValue)));
    printf("POINTS %.10f\n", points);
}
