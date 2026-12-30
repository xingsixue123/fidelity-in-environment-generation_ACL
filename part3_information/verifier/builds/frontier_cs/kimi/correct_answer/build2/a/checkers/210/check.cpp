#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;

struct Base {
    int x,y;
    long long fuel,missiles,defense,value,received = 0;
    bool destroyed = false;
};
struct Fighter {
    int x,y;
    long long fuel_cap,missile_cap,fuel = 0,missiles = 0;
};

static bool parse_int(const string &s, long long &value) {
    if (s.empty() || s.size() > 100) return false;
    char *end = nullptr;
    errno = 0;
    value = strtoll(s.c_str(),&end,10);
    return errno == 0 && end && *end == 0;
}

int main(int argc, char **argv) {
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    struct stat st;
    if (stat(argv[2],&st) != 0 || st.st_size > 134217728) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    int n,m;
    if (!(in >> n >> m)) { cout << "POINTS 0\n"; return 0; }
    vector<string> grid(n);
    for (auto &row : grid) in >> row;
    int blue_count;
    in >> blue_count;
    vector<Base> blue(blue_count), red;
    map<pair<int,int>,int> blue_at, red_at;
    for (int i = 0; i < blue_count; ++i) {
        in >> blue[i].x >> blue[i].y >> blue[i].fuel >> blue[i].missiles >> blue[i].defense >> blue[i].value;
        blue_at[{blue[i].x,blue[i].y}] = i;
    }
    int red_count;
    in >> red_count;
    red.resize(red_count);
    long long total_value = 0, reward = 0;
    for (int i = 0; i < red_count; ++i) {
        auto &b = red[i];
        in >> b.x >> b.y >> b.fuel >> b.missiles >> b.defense >> b.value;
        red_at[{b.x,b.y}] = i;
        total_value += b.value;
        if (b.defense == 0) { b.destroyed = true; reward += b.value; grid[b.x][b.y] = '.'; }
    }
    int k;
    in >> k;
    vector<Fighter> fighters(k);
    for (auto &f : fighters) in >> f.x >> f.y >> f.fuel_cap >> f.missile_cap;

    ifstream out(argv[2]);
    string line;
    int frame = 0;
    vector<char> moved(k,0);
    const int dx[4] = {-1,1,0,0}, dy[4] = {0,0,-1,1};
    while (frame < 15000 && getline(out,line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line == "OK") { ++frame; fill(moved.begin(),moved.end(),0); continue; }
        istringstream ss(line);
        string command, extra;
        vector<long long> arg(3,0);
        if (!(ss >> command)) continue;
        int expected = command == "move" || command == "fuel" || command == "missile" ? 2 : command == "attack" ? 3 : -1;
        bool valid = expected >= 0;
        for (int i = 0; valid && i < expected; ++i) {
            string token;
            valid = bool(ss >> token) && parse_int(token,arg[i]);
        }
        valid = valid && !(ss >> extra);
        if (!valid || arg[0] < 0 || arg[0] >= k) continue;
        Fighter &f = fighters[arg[0]];
        if (command == "move") {
            long long d = arg[1];
            if (moved[arg[0]] || d < 0 || d >= 4 || f.fuel <= 0) continue;
            int nx = f.x + dx[d], ny = f.y + dy[d];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            auto ri = red_at.find({nx,ny});
            if (ri != red_at.end() && !red[ri->second].destroyed) continue;
            f.x = nx; f.y = ny; --f.fuel; moved[arg[0]] = 1;
        } else if (command == "fuel" || command == "missile") {
            auto bi = blue_at.find({f.x,f.y});
            long long count = arg[1];
            if (bi == blue_at.end() || count <= 0) continue;
            Base &b = blue[bi->second];
            if (command == "fuel") {
                if (count > b.fuel || count > f.fuel_cap-f.fuel) continue;
                b.fuel -= count; f.fuel += count;
            } else {
                if (count > b.missiles || count > f.missile_cap-f.missiles) continue;
                b.missiles -= count; f.missiles += count;
            }
        } else {
            long long d = arg[1], count = arg[2];
            if (d < 0 || d >= 4 || count <= 0 || count > f.missiles) continue;
            int nx = f.x + dx[d], ny = f.y + dy[d];
            auto ri = red_at.find({nx,ny});
            if (ri == red_at.end()) continue;
            Base &b = red[ri->second];
            if (b.destroyed) continue;
            f.missiles -= count;
            b.received += count;
            if (b.received >= b.defense) {
                b.destroyed = true;
                reward += b.value;
                grid[b.x][b.y] = '.';
            }
        }
    }
    double points = 0;
    if (total_value > 0) {
        double low = 100.0 * reward / total_value;
        points = low <= 60 ? max(0.0,low) : min(100.0,60.0+log(double(reward)/(0.6*total_value)));
    }
    cout << setprecision(12) << "POINTS " << points << '\n';
}
