// Problem 210: Military Exercise (blue side).  Simulates the per-frame commands and scores the destroyed red value.
#include "common.h"
using namespace std;

struct Base {
    int x, y;
    long long fuel, missiles;  // supplies (blue) -- remaining
    long long d, v;            // defense / value (red)
    long long received = 0;
    bool destroyed = false;
};
struct Fighter {
    int x, y;
    long long G, C;
    long long fuel = 0, missiles = 0;
    bool movedThisFrame = false;
};

static const int DX[4] = {-1, 1, 0, 0};  // 0 up, 1 down, 2 left, 3 right  (x = row, y = column)
static const int DY[4] = {0, 0, -1, 1};

// strict integer parse of a token: optional '-', 1..12 digits
static bool parseInt(const string& t, long long& v) {
    size_t i = 0;
    bool neg = false;
    if (i < t.size() && t[i] == '-') {
        neg = true;
        i++;
    }
    if (i >= t.size() || t.size() - i > 12) return false;
    long long r = 0;
    for (; i < t.size(); i++) {
        if (t[i] < '0' || t[i] > '9') return false;
        r = r * 10 + (t[i] - '0');
    }
    v = neg ? -r : r;
    return true;
}

static double run(int argc, char** argv) {
    if (argc < 3) fail("usage");
    Reader in(argv[1]);
    if (!in.ok()) fail("cannot open input");
    int n = (int)in.needLL("n"), m = (int)in.needLL("m");
    vector<string> grid(n);
    for (auto& r : grid)
        if (!in.token(r, 1000)) fail("bad input map");
    int nb = (int)in.needLL("blue count");
    vector<Base> blue(nb);
    for (auto& b : blue) {
        b.x = (int)in.needLL("x");
        b.y = (int)in.needLL("y");
        b.fuel = in.needLL("g");
        b.missiles = in.needLL("c");
        b.d = in.needLL("d");
        b.v = in.needLL("v");
    }
    int nr = (int)in.needLL("red count");
    vector<Base> red(nr);
    long long W = 0;
    for (auto& b : red) {
        b.x = (int)in.needLL("x");
        b.y = (int)in.needLL("y");
        b.fuel = in.needLL("g");
        b.missiles = in.needLL("c");
        b.d = in.needLL("d");
        b.v = in.needLL("v");
        W += b.v;
    }
    int k = (int)in.needLL("k");
    vector<Fighter> fs(k);
    for (auto& f : fs) {
        f.x = (int)in.needLL("x");
        f.y = (int)in.needLL("y");
        f.G = in.needLL("G");
        f.C = in.needLL("C");
    }
    // sanity of the (trusted) input
    for (auto& b : blue) if (b.x < 0 || b.y < 0 || b.x >= n || b.y >= m) fail("bad blue base in input");
    for (auto& b : red) if (b.x < 0 || b.y < 0 || b.x >= n || b.y >= m) fail("bad red base in input");
    for (auto& F : fs) if (F.x < 0 || F.y < 0 || F.x >= n || F.y >= m) fail("bad fighter in input");
    // cell -> base index maps
    vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    for (int i = 0; i < nb; i++) blueAt[blue[i].x * m + blue[i].y] = i;
    for (int i = 0; i < nr; i++) redAt[red[i].x * m + red[i].y] = i;

    FILE* f = fopen(argv[2], "rb");
    if (!f) fail("cannot open output");
    const int MAXFRAMES = 15000;
    int frame = 0;
    long long bytes = 0;
    bool eof = false;
    string line;
    auto execute = [&](const string& ln) {
        // tokenise
        vector<string> tk;
        {
            size_t i = 0;
            while (i < ln.size()) {
                while (i < ln.size() && (ln[i] == ' ' || ln[i] == '\t')) i++;
                size_t j = i;
                while (j < ln.size() && ln[j] != ' ' && ln[j] != '\t') j++;
                if (j > i) tk.push_back(ln.substr(i, j - i));
                i = j;
                if (tk.size() > 6) return;
            }
        }
        if (tk.empty()) return;
        vector<long long> a;
        auto ints = [&](size_t cnt) {
            if (tk.size() != cnt + 1) return false;
            a.assign(cnt, 0);
            for (size_t i = 0; i < cnt; i++)
                if (!parseInt(tk[i + 1], a[i])) return false;
            return true;
        };
        const string& cmd = tk[0];
        if (cmd == "move") {
            if (!ints(2)) return;
            if (a[0] < 0 || a[0] >= k || a[1] < 0 || a[1] > 3) return;
            Fighter& F = fs[a[0]];
            if (F.movedThisFrame || F.fuel < 1) return;
            int nx = F.x + DX[a[1]], ny = F.y + DY[a[1]];
            if (nx < 0 || ny < 0 || nx >= n || ny >= m) return;
            int ri = redAt[nx * m + ny];
            if (ri >= 0 && !red[ri].destroyed) return;
            F.x = nx;
            F.y = ny;
            F.fuel--;
            F.movedThisFrame = true;
        } else if (cmd == "attack") {
            if (!ints(3)) return;
            if (a[0] < 0 || a[0] >= k || a[1] < 0 || a[1] > 3) return;
            Fighter& F = fs[a[0]];
            long long cnt = a[2];
            if (cnt < 0 || cnt > F.missiles) return;
            int nx = F.x + DX[a[1]], ny = F.y + DY[a[1]];
            if (nx < 0 || ny < 0 || nx >= n || ny >= m) return;
            int ri = redAt[nx * m + ny];
            if (ri < 0 || red[ri].destroyed) return;
            F.missiles -= cnt;
            red[ri].received += cnt;
            if (red[ri].received >= red[ri].d) red[ri].destroyed = true;
        } else if (cmd == "fuel" || cmd == "missile") {
            if (!ints(2)) return;
            if (a[0] < 0 || a[0] >= k || a[1] < 0) return;
            Fighter& F = fs[a[0]];
            int bi = blueAt[F.x * m + F.y];
            if (bi < 0) return;
            Base& B = blue[bi];
            if (cmd == "fuel") {
                long long t = min({a[1], B.fuel, F.G - F.fuel});
                if (t > 0) {
                    F.fuel += t;
                    B.fuel -= t;
                }
            } else {
                long long t = min({a[1], B.missiles, F.C - F.missiles});
                if (t > 0) {
                    F.missiles += t;
                    B.missiles -= t;
                }
            }
        }
        // anything else (including malformed lines) is ignored
    };
    while (!eof && frame < MAXFRAMES) {
        // read one line (bounded length)
        line.clear();
        int c;
        bool gotAny = false;
        bool overflow = false;
        while (true) {
            c = fgetc(f);
            if (c == EOF) {
                eof = true;
                break;
            }
            bytes++;
            gotAny = true;
            if (c == '\n') break;
            if (c == '\r') continue;
            if (line.size() < 200) line.push_back((char)c);
            else overflow = true;
        }
        if (bytes > 200000000LL) break;  // absurdly long output: stop reading
        if (!gotAny) break;
        if (overflow) continue;  // over-long line: malformed, ignored
        // trim
        size_t b = 0, e = line.size();
        while (b < e && (line[b] == ' ' || line[b] == '\t')) b++;
        while (e > b && (line[e - 1] == ' ' || line[e - 1] == '\t')) e--;
        string t = line.substr(b, e - b);
        if (t == "OK") {
            frame++;
            for (auto& F : fs) F.movedThisFrame = false;
        } else {
            execute(t);
        }
    }
    fclose(f);
    long long V = 0;
    for (auto& r : red)
        if (r.destroyed) V += r.v;
    printf("destroyed value %lld of %lld, frames %d\n", V, W, frame);
    if (W <= 0) return 0;
    double plow = 100.0 * (double)V / (double)W;
    if (plow <= 60.0) return max(0.0, plow);
    double a = 0.6 * (double)W;
    return min(100.0, 60.0 + log((double)V / a));
}
int main(int argc, char** argv) { return guardedMain([&] { return run(argc, argv); }); }
