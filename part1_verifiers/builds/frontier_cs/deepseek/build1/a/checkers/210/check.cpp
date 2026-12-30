#include <bits/stdc++.h>
using namespace std;

static void pts(long double p) {
    if (!isfinite((double)p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    cout.setf(ios::fixed);
    cout << setprecision(10) << "POINTS " << (double)p << "\n";
}

static long long fileSize(const char* path) {
    ifstream f(path, ios::binary | ios::ate);
    if (!f) return -1;
    return (long long)f.tellg();
}

static string trim(const string &s) {
    size_t l = 0, r = s.size();
    while (l < r && isspace((unsigned char)s[l])) ++l;
    while (r > l && isspace((unsigned char)s[r - 1])) --r;
    return s.substr(l, r - l);
}

struct FastInput {
    static constexpr int BUF = 1 << 20;
    FILE* f = nullptr;
    char buf[BUF];
    int pos = 0, len = 0;
    explicit FastInput(const char* name) { f = fopen(name, "rb"); }
    ~FastInput() { if (f) fclose(f); }
    bool ok() const { return f != nullptr; }
    int get() {
        if (pos >= len) {
            len = (int)fread(buf, 1, BUF, f);
            pos = 0;
            if (len <= 0) return EOF;
        }
        return (unsigned char)buf[pos++];
    }
    bool readInt(long long &x) {
        int c = get();
        while (c != EOF && c <= ' ') c = get();
        if (c == EOF) return false;
        int sg = 1;
        if (c == '-') { sg = -1; c = get(); }
        if (c < '0' || c > '9') return false;
        long long v = 0;
        while (c >= '0' && c <= '9') {
            if (v < (1LL << 58)) v = v * 10 + (c - '0');
            c = get();
        }
        x = sg * v;
        return true;
    }
    bool readWord(string &s) {
        int c = get();
        while (c != EOF && c <= ' ') c = get();
        if (c == EOF) return false;
        s.clear();
        while (c != EOF && c > ' ') { s.push_back((char)c); c = get(); }
        return true;
    }
};

struct BlueBase { int x, y; long long fuel, missile; };
struct RedBase {
    int x, y;
    long long g, c;
    int def;
    long long val;
    int damage = 0;
    bool destroyed = false;
};
struct Fighter {
    int x, y, capFuel, capMissile;
    long long fuel = 0, missile = 0;
};

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { pts(0); return 0; }
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 64'000'000) { pts(0); return 0; }
    FastInput in(argv[1]);
    ifstream out(argv[2]);
    if (!in.ok() || !out) { pts(0); return 0; }

    long long nll, mll;
    if (!in.readInt(nll) || !in.readInt(mll) || nll < 1 || mll < 1 || nll > 200 || mll > 200) {
        pts(0); return 0;
    }
    int n = (int)nll, m = (int)mll;
    vector<string> g(n);
    for (int i = 0; i < n; ++i) if (!in.readWord(g[i]) || (int)g[i].size() != m) { pts(0); return 0; }

    unordered_map<long long, int> blueAt, redAt;
    auto key = [](int x, int y) -> long long { return (long long)x * 1000 + y; };

    long long bn;
    if (!in.readInt(bn) || bn < 0 || bn > 10000) { pts(0); return 0; }
    vector<BlueBase> blues((size_t)bn);
    for (int i = 0; i < (int)bn; ++i) {
        long long x, y, fu, mi, d, v;
        if (!in.readInt(x) || !in.readInt(y) || !in.readInt(fu) || !in.readInt(mi) ||
            !in.readInt(d) || !in.readInt(v)) { pts(0); return 0; }
        blues[i] = {(int)x, (int)y, fu, mi};
        blueAt[key((int)x, (int)y)] = i;
    }

    long long rn;
    if (!in.readInt(rn) || rn < 0 || rn > 10000) { pts(0); return 0; }
    vector<RedBase> reds((size_t)rn);
    long long W = 0;
    for (int i = 0; i < (int)rn; ++i) {
        long long x, y, fu, mi, d, v;
        if (!in.readInt(x) || !in.readInt(y) || !in.readInt(fu) || !in.readInt(mi) ||
            !in.readInt(d) || !in.readInt(v)) { pts(0); return 0; }
        reds[i] = {(int)x, (int)y, fu, mi, (int)d, v};
        if (reds[i].def <= 0) reds[i].destroyed = true;
        W += v;
        redAt[key((int)x, (int)y)] = i;
    }

    long long kll;
    if (!in.readInt(kll) || kll < 1 || kll > 10) { pts(0); return 0; }
    int k = (int)kll;
    vector<Fighter> fighters(k);
    for (int i = 0; i < k; ++i) {
        long long x, y, G, C;
        if (!in.readInt(x) || !in.readInt(y) || !in.readInt(G) || !in.readInt(C)) {
            pts(0); return 0;
        }
        fighters[i] = {(int)x, (int)y, (int)G, (int)C};
    }

    const int dx[4] = {-1, 1, 0, 0};
    const int dy[4] = {0, 0, -1, 1};
    auto canEnter = [&](int x, int y) -> bool {
        if (x < 0 || x >= n || y < 0 || y >= m) return false;
        if (g[x][y] == '#') {
            auto it = redAt.find(key(x, y));
            if (it == redAt.end()) return false;
            return reds[it->second].destroyed;
        }
        return true;
    };

    long long V = 0;
    for (auto &b : reds) if (b.destroyed) V += b.val;

    vector<string> frameCmds;
    frameCmds.reserve(256);
    long long frames = 0, linesRead = 0, cmdsSinceOk = 0;
    string line;
    auto executeFrame = [&]() {
        vector<char> moved(k, 0);
        for (const string &raw : frameCmds) {
            istringstream ss(raw);
            string cmd;
            if (!(ss >> cmd)) continue;
            if (cmd == "move") {
                long long id, dir;
                string extra;
                if (!(ss >> id >> dir) || (ss >> extra)) continue;
                if (id < 0 || id >= k || dir < 0 || dir > 3) continue;
                if (moved[id]) continue;
                moved[id] = 1;
                Fighter &f = fighters[id];
                if (f.fuel <= 0) continue;
                int nx = f.x + dx[dir], ny = f.y + dy[dir];
                if (!canEnter(nx, ny)) continue;
                f.x = nx; f.y = ny; --f.fuel;
            } else if (cmd == "fuel") {
                long long id, cnt;
                string extra;
                if (!(ss >> id >> cnt) || (ss >> extra)) continue;
                if (id < 0 || id >= k || cnt < 0) continue;
                Fighter &f = fighters[id];
                auto it = blueAt.find(key(f.x, f.y));
                if (it == blueAt.end()) continue;
                long long room = max(0LL, (long long)f.capFuel - f.fuel);
                long long take = min(cnt, min(room, blues[it->second].fuel));
                f.fuel += take;
                blues[it->second].fuel -= take;
            } else if (cmd == "missile") {
                long long id, cnt;
                string extra;
                if (!(ss >> id >> cnt) || (ss >> extra)) continue;
                if (id < 0 || id >= k || cnt < 0) continue;
                Fighter &f = fighters[id];
                auto it = blueAt.find(key(f.x, f.y));
                if (it == blueAt.end()) continue;
                long long room = max(0LL, (long long)f.capMissile - f.missile);
                long long take = min(cnt, min(room, blues[it->second].missile));
                f.missile += take;
                blues[it->second].missile -= take;
            } else if (cmd == "attack") {
                long long id, dir, cnt;
                string extra;
                if (!(ss >> id >> dir >> cnt) || (ss >> extra)) continue;
                if (id < 0 || id >= k || dir < 0 || dir > 3 || cnt < 0) continue;
                Fighter &f = fighters[id];
                if (f.missile < cnt) continue;
                int tx = f.x + dx[dir], ty = f.y + dy[dir];
                if (tx < 0 || tx >= n || ty < 0 || ty >= m) continue;
                auto it = redAt.find(key(tx, ty));
                if (it == redAt.end()) continue;
                RedBase &b = reds[it->second];
                if (b.destroyed) continue;
                f.missile -= cnt;
                b.damage += (int)min<long long>(cnt, 1000000000LL);
                if (b.damage >= b.def) {
                    b.destroyed = true;
                    V += b.val;
                }
            }
        }
    };

    while (frames < 15000 && getline(out, line)) {
        ++linesRead;
        if (!line.empty() && line.back() == '\r') line.pop_back();
        string t = trim(line);
        if (t == "OK") {
            executeFrame();
            frameCmds.clear();
            cmdsSinceOk = 0;
            ++frames;
        } else {
            if (frames >= 15000) break;
            ++cmdsSinceOk;
            if (line.size() <= 1000 && cmdsSinceOk <= 100000 && frameCmds.size() < 100000) {
                frameCmds.push_back(line);
            }
            if (linesRead > 2000000) break;
            // An incomplete trailing frame is ignored if EOF arrives before OK.
        }
    }

    long double P;
    if (W <= 0) {
        P = 0;
    } else {
        long double low = 100.0L * (long double)V / (long double)W;
        if (low <= 60.0L) {
            P = max((long double)0, low);
        } else {
            long double a = 0.6L * (long double)W;
            long double r = (long double)V / a;
            P = min((long double)100, 60.0L + logl(r));
        }
    }
    pts(P);
    return 0;
}
