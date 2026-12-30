#include <bits/stdc++.h>
using namespace std;

struct BlueBase {
    int x = 0, y = 0;
    long long fuel = 0, missiles = 0;
};
struct RedBase {
    int x = 0, y = 0;
    long long defense = 0, value = 0;
    long long remaining = 0;
    bool destroyed = false;
};
struct Fighter {
    int x = 0, y = 0;
    long long G = 0, C = 0;
    long long fuel = 0, missiles = 0;
};

static string trim_copy(const string &s) {
    size_t l = 0, r = s.size();
    while (l < r && isspace((unsigned char)s[l])) ++l;
    while (r > l && isspace((unsigned char)s[r - 1])) --r;
    return s.substr(l, r - l);
}

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 50000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);

    int n, m;
    if (!(fin >> n >> m) || n < 1 || m < 1 || n > 200 || m > 200) { cout << "POINTS 0\n"; return 0; }
    vector<string> grid(n);
    for (int i = 0; i < n; ++i) {
        if (!(fin >> grid[i]) || (int)grid[i].size() != m) { cout << "POINTS 0\n"; return 0; }
    }
    int nb;
    if (!(fin >> nb) || nb < 0) { cout << "POINTS 0\n"; return 0; }
    vector<BlueBase> blues(nb);
    vector<vector<int>> blueIds(n * m);
    for (int i = 0; i < nb; ++i) {
        int x, y;
        long long g, c, d, v;
        if (!(fin >> x >> y >> g >> c >> d >> v)) { cout << "POINTS 0\n"; return 0; }
        if (x < 0 || x >= n || y < 0 || y >= m) { cout << "POINTS 0\n"; return 0; }
        blues[i] = {x, y, g, c};
        blueIds[x * m + y].push_back(i);
    }
    int nr;
    if (!(fin >> nr) || nr < 0) { cout << "POINTS 0\n"; return 0; }
    vector<RedBase> reds(nr);
    vector<vector<int>> redIds(n * m);
    for (int i = 0; i < nr; ++i) {
        int x, y;
        long long g, c, d, v;
        if (!(fin >> x >> y >> g >> c >> d >> v)) { cout << "POINTS 0\n"; return 0; }
        if (x < 0 || x >= n || y < 0 || y >= m) { cout << "POINTS 0\n"; return 0; }
        reds[i] = {x, y, d, v, d, false};
        redIds[x * m + y].push_back(i);
    }
    int k;
    if (!(fin >> k) || k < 1 || k > 10) { cout << "POINTS 0\n"; return 0; }
    vector<Fighter> fs(k);
    for (int i = 0; i < k; ++i) {
        int x, y;
        long long G, C;
        if (!(fin >> x >> y >> G >> C)) { cout << "POINTS 0\n"; return 0; }
        if (x < 0 || x >= n || y < 0 || y >= m) { cout << "POINTS 0\n"; return 0; }
        fs[i] = {x, y, G, C, 0, 0};
    }

    const int dx[4] = {-1, 1, 0, 0};
    const int dy[4] = {0, 0, -1, 1};
    auto redBlocks = [&](int x, int y) -> bool {
        for (int id : redIds[x * m + y]) if (!reds[id].destroyed) return true;
        return false;
    };

    long long total_lines = 0;
    int frames = 0;
    vector<string> pending;
    auto process_frame = [&]() {
        vector<char> attemptedMove(k, 0);
        for (const string &raw : pending) {
            string ln = trim_copy(raw);
            if (ln.empty()) continue;
            istringstream iss(ln);
            string cmd;
            if (!(iss >> cmd)) continue;
            if (cmd == "move") {
                long long id, dir;
                if (!(iss >> id >> dir)) continue;
                if (id < 0 || id >= k || dir < 0 || dir > 3) continue;
                if (attemptedMove[id]) continue;
                attemptedMove[id] = 1;
                Fighter &f = fs[id];
                int nx = f.x + dx[dir], ny = f.y + dy[dir];
                if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
                if (redBlocks(nx, ny)) continue;
                if (f.fuel <= 0) continue;
                f.x = nx; f.y = ny; --f.fuel;
            } else if (cmd == "fuel") {
                long long id, cnt;
                if (!(iss >> id >> cnt)) continue;
                if (id < 0 || id >= k || cnt < 0) continue;
                Fighter &f = fs[id];
                long long cell = f.x * m + f.y;
                for (int bid : blueIds[cell]) {
                    if (cnt == 0) break;
                    long long room = f.G - f.fuel;
                    if (room <= 0) break;
                    long long take = min(cnt, min(blues[bid].fuel, room));
                    if (take <= 0) continue;
                    f.fuel += take; blues[bid].fuel -= take; cnt -= take;
                }
            } else if (cmd == "missile") {
                long long id, cnt;
                if (!(iss >> id >> cnt)) continue;
                if (id < 0 || id >= k || cnt < 0) continue;
                Fighter &f = fs[id];
                long long cell = f.x * m + f.y;
                for (int bid : blueIds[cell]) {
                    if (cnt == 0) break;
                    long long room = f.C - f.missiles;
                    if (room <= 0) break;
                    long long take = min(cnt, min(blues[bid].missiles, room));
                    if (take <= 0) continue;
                    f.missiles += take; blues[bid].missiles -= take; cnt -= take;
                }
            } else if (cmd == "attack") {
                long long id, dir, cnt;
                if (!(iss >> id >> dir >> cnt)) continue;
                if (id < 0 || id >= k || dir < 0 || dir > 3 || cnt < 0) continue;
                Fighter &f = fs[id];
                if (f.missiles < cnt) continue;
                int tx = f.x + dx[dir], ty = f.y + dy[dir];
                if (tx < 0 || tx >= n || ty < 0 || ty >= m) continue;
                int target = -1;
                for (int rid : redIds[tx * m + ty]) {
                    if (!reds[rid].destroyed) { target = rid; break; }
                }
                if (target < 0) continue;
                f.missiles -= cnt;
                RedBase &rb = reds[target];
                rb.remaining -= cnt;
                if (rb.remaining <= 0) { rb.remaining = 0; rb.destroyed = true; }
            }
        }
        pending.clear();
        ++frames;
    };

    auto start = chrono::steady_clock::now();
    string line;
    while (frames < 15000 && getline(fout, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        ++total_lines;
        if (total_lines > 5000000) break;
        if (trim_copy(line) == "OK") process_frame();
        else if (line.size() <= 1000000) pending.push_back(line);
        if (pending.size() > 500000) break;
        if ((total_lines & 65535LL) == 0) {
            double elapsed = chrono::duration<double>(chrono::steady_clock::now() - start).count();
            if (elapsed > 8.0) break;
        }
    }
    if (frames < 15000 && !pending.empty()) process_frame();

    long long W = 0, V = 0;
    for (const RedBase &r : reds) {
        W += r.value;
        if (r.destroyed) V += r.value;
    }
    long double ans;
    if (W <= 0) ans = 0.0L;
    else {
        long double p_low = 100.0L * (long double)V / (long double)W;
        if (p_low <= 60.0L) ans = max(0.0L, p_low);
        else {
            long double a = 0.6L * (long double)W;
            long double r = (long double)V / a;
            ans = min(100.0L, 60.0L + logl(r));
        }
    }
    ans = max(0.0L, min(100.0L, ans));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << (double)ans << "\n";
    return 0;
}
