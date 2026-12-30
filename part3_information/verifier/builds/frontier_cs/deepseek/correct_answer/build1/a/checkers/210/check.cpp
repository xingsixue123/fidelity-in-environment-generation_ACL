#include <bits/stdc++.h>
using namespace std;

struct Fighter {
    int x, y;
    int G, C;
    int fuel = 0, missiles = 0;
};
struct BlueBase { int x, y, fuel, missiles; };
struct RedBase { int x, y, def, val; int cur; bool destroyed = false; };

static bool parseInt(const string& s, long long& v) {
    if (s.empty()) return false;
    size_t i = 0; bool neg = false;
    if (s[0] == '-') { neg = true; i = 1; if (i == s.size()) return false; }
    else if (s[0] == '+') { i = 1; if (i == s.size()) return false; }
    long long r = 0;
    for (; i < s.size(); i++) {
        if (!isdigit((unsigned char)s[i])) return false;
        if (r > (LLONG_MAX - 9) / 10) return false;
        r = r * 10 + (s[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    int n, m;
    if (!(in >> n >> m)) { cout << "POINTS 0\n"; return 0; }
    vector<string> grid(n);
    for (int i = 0; i < n; i++) if (!(in >> grid[i])) { cout << "POINTS 0\n"; return 0; }

    int nb; if (!(in >> nb)) { cout << "POINTS 0\n"; return 0; }
    vector<BlueBase> blue(nb);
    for (int i = 0; i < nb; i++) {
        int x, y, g, c, d, v;
        if (!(in >> x >> y >> g >> c >> d >> v)) { cout << "POINTS 0\n"; return 0; }
        blue[i] = {x, y, g, c};
    }
    int nr; if (!(in >> nr)) { cout << "POINTS 0\n"; return 0; }
    vector<RedBase> red(nr);
    long long W = 0;
    for (int i = 0; i < nr; i++) {
        int x, y, g, c, d, v;
        if (!(in >> x >> y >> g >> c >> d >> v)) { cout << "POINTS 0\n"; return 0; }
        red[i] = {x, y, d, v, d, false};
        W += max(0, v);
        if (d <= 0) {
            red[i].destroyed = true;
        }
    }
    int k; if (!(in >> k)) { cout << "POINTS 0\n"; return 0; }
    vector<Fighter> fighters(k);
    for (int i = 0; i < k; i++) {
        int x, y, G, C;
        if (!(in >> x >> y >> G >> C)) { cout << "POINTS 0\n"; return 0; }
        fighters[i] = {x, y, G, C, 0, 0};
    }

    long long V = 0;
    int destroyedCount = 0;
    for (int i = 0; i < nr; i++) if (red[i].destroyed) {
        V += max(0, red[i].val);
        destroyedCount++;
    }

    vector<vector<int>> redAt(n, vector<int>(m, -1));
    for (int i = 0; i < nr; i++)
        if (red[i].x >= 0 && red[i].x < n && red[i].y >= 0 && red[i].y < m)
            redAt[red[i].x][red[i].y] = i;

    auto blueAt = [&](int x, int y) -> int {
        for (int i = 0; i < nb; i++) if (blue[i].x == x && blue[i].y == y) return i;
        return -1;
    };

    const int dx[4] = {-1, 1, 0, 0};
    const int dy[4] = {0, 0, -1, 1};

    // Read only a bounded prefix of the (possibly adversarial) output.
    string blob;
    {
        ifstream out(argv[2], ios::binary);
        if (!out) { cout << "POINTS 0\n"; return 0; }
        const size_t LIMIT_BYTES = 64u * 1024u * 1024u;
        char buf[65536];
        while (out) {
            out.read(buf, sizeof(buf));
            streamsize got = out.gcount();
            if (got <= 0) break;
            if (blob.size() + (size_t)got > LIMIT_BYTES) {
                blob.append(buf, (size_t)(LIMIT_BYTES - blob.size()));
                break;
            }
            blob.append(buf, (size_t)got);
        }
        // Keep a final partial line (if any); the line parser handles it.
    }
    size_t blobPos = 0;

    vector<char> movedThisFrame(k, 0);
    auto startFrame = [&]() { fill(movedThisFrame.begin(), movedThisFrame.end(), 0); };
    startFrame();

    string line;
    int frames = 0;
    const int MAX_FRAMES = 15000;
    long long linesRead = 0;
    while (frames < MAX_FRAMES && blobPos < blob.size()) {
        size_t nl = blob.find('\n', blobPos);
        if (nl == string::npos) nl = blob.size();
        line.assign(blob, blobPos, nl - blobPos);
        blobPos = nl + 1;
        if (++linesRead > 3000000LL) break;
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.size() > 1000000u) continue;
        // split
        vector<string> t;
        {
            size_t i = 0;
            while (i < line.size()) {
                while (i < line.size() && isspace((unsigned char)line[i])) i++;
                if (i >= line.size()) break;
                size_t j = i;
                while (j < line.size() && !isspace((unsigned char)line[j])) j++;
                t.push_back(line.substr(i, j - i));
                i = j;
                if (t.size() > 6) break;
            }
        }
        if (t.empty()) continue;
        if (t[0] == "OK") {
            frames++;
            startFrame();
            continue;
        }
        if (destroyedCount == nr) {
            // no further action can change the score; keep consuming OKs only
            continue;
        }
        if (t[0] == "move") {
            if (t.size() != 3) continue;
            long long id, dir;
            if (!parseInt(t[1], id) || !parseInt(t[2], dir)) continue;
            if (id < 0 || id >= k || dir < 0 || dir > 3) continue;
            Fighter& f = fighters[id];
            if (movedThisFrame[id]) continue;
            movedThisFrame[id] = 1;
            if (f.fuel <= 0) continue;
            int nx = f.x + dx[dir], ny = f.y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int ri = redAt[nx][ny];
            if (ri >= 0 && !red[ri].destroyed) continue;
            f.fuel--;
            f.x = nx; f.y = ny;
        } else if (t[0] == "attack") {
            if (t.size() != 4) continue;
            long long id, dir, cnt;
            if (!parseInt(t[1], id) || !parseInt(t[2], dir) || !parseInt(t[3], cnt)) continue;
            if (id < 0 || id >= k || dir < 0 || dir > 3 || cnt < 0) continue;
            Fighter& f = fighters[id];
            if (f.missiles < cnt) continue;
            int nx = f.x + dx[dir], ny = f.y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int ri = redAt[nx][ny];
            if (ri < 0 || red[ri].destroyed) continue;
            f.missiles -= (int)cnt;
            RedBase& rb = red[ri];
            long long nd = (long long)rb.cur - cnt;
            if (nd <= 0) {
                rb.cur = 0;
                if (!rb.destroyed) {
                    rb.destroyed = true;
                    V += max(0, rb.val);
                    destroyedCount++;
                }
            } else {
                rb.cur = (int)nd;
            }
        } else if (t[0] == "fuel") {
            if (t.size() != 3) continue;
            long long id, cnt;
            if (!parseInt(t[1], id) || !parseInt(t[2], cnt)) continue;
            if (id < 0 || id >= k || cnt < 0) continue;
            Fighter& f = fighters[id];
            int bi = blueAt(f.x, f.y);
            if (bi < 0) continue;
            long long capacity = max(0, f.G - f.fuel);
            long long take = min(cnt, (long long)blue[bi].fuel);
            take = min(take, capacity);
            if (take > 0) { f.fuel += (int)take; blue[bi].fuel -= (int)take; }
        } else if (t[0] == "missile") {
            if (t.size() != 3) continue;
            long long id, cnt;
            if (!parseInt(t[1], id) || !parseInt(t[2], cnt)) continue;
            if (id < 0 || id >= k || cnt < 0) continue;
            Fighter& f = fighters[id];
            int bi = blueAt(f.x, f.y);
            if (bi < 0) continue;
            long long capacity = max(0, f.C - f.missiles);
            long long take = min(cnt, (long long)blue[bi].missiles);
            take = min(take, capacity);
            if (take > 0) { f.missiles += (int)take; blue[bi].missiles -= (int)take; }
        }
    }

    double P;
    if (W <= 0) P = 0.0;
    else {
        double Plow = 100.0 * (double)V / (double)W;
        if (Plow <= 60.0) P = max(0.0, Plow);
        else {
            double a = 0.6 * (double)W;
            if (V > 0 && a > 0) {
                double r = (double)V / a;
                P = min(100.0, 60.0 + log(r));
            } else P = 0.0;
        }
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << P << "\n";
    return 0;
}
