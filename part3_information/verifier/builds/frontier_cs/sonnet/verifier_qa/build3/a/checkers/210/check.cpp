// Checker for problem 210 (Military exercise: fighter scheduling and base strikes, blue side).
// usage: check <input> <contestant output> <reference (unused)>
#include <bits/stdc++.h>
using namespace std;
// ---------- streaming token reader (whitespace separated, bounded) ----------
struct Reader {
    FILE* f;
    unsigned char buf[1 << 16];
    size_t pos = 0, len = 0;
    unsigned long long total = 0;
    bool over = false;  // exceeded byte cap
    unsigned long long cap = 400ull << 20;  // max bytes consumed
    explicit Reader(FILE* ff) : f(ff) {}
    int get() {
        if (pos == len) {
            if (!f) return -1;
            len = fread(buf, 1, sizeof buf, f);
            pos = 0;
            if (len == 0) return -1;
            total += len;
            if (total > cap) { over = true; len = 0; return -1; }
        }
        return buf[pos++];
    }
    int peek() {
        int c = get();
        if (c >= 0) --pos;
        return c;
    }
    static bool isws(int c) { return c == ' ' || c == '\n' || c == '\t' || c == '\r' || c == '\v' || c == '\f'; }
    // reads next token (<= maxlen chars). returns false at EOF / too long / over
    bool token(string& t, size_t maxlen = 64) {
        t.clear();
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        if (c < 0) return false;
        while (c >= 0 && !isws(c)) {
            if (t.size() >= maxlen) return false;
            t.push_back((char)c);
            c = get();
        }
        return true;
    }
    bool integer(long long& v) {
        string t;
        if (!token(t, 24)) return false;
        size_t i = 0;
        bool neg = false;
        if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
        if (i >= t.size() || t.size() - i > 18) return false;
        long long r = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            r = r * 10 + (t[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    }
    // true iff only whitespace remains (and the cap was not hit)
    bool cleanEnd() {
        int c;
        while ((c = get()) >= 0 && isws(c)) {}
        return c < 0 && !over;
    }
};

static void finish(double pts, const char* why) {
    if (why && *why) printf("%s\n", why);
    if (pts < 0) pts = 0;
    if (pts > 100) pts = 100;
    printf("POINTS %.6f\n", pts);
    exit(0);
}
static void gradererr(const char* msg) {
    fprintf(stderr, "GRADER ERROR: %s\n", msg);
    printf("GRADER ERROR: %s\n", msg);
    exit(3);
}


struct Blue { long long g, c; };
struct Red { long long d, v, recv; bool destroyed; };
struct Fighter { int x, y; long long G, C, fuel, miss; bool moved; };

int main(int argc, char** argv) {
    if (argc < 3) gradererr("usage");
    FILE* fi = fopen(argv[1], "rb");
    if (!fi) gradererr("cannot open input");
    Reader in(fi);
    long long n, m;
    if (!in.integer(n) || !in.integer(m) || n < 1 || m < 1 || n > 5000 || m > 5000) gradererr("bad input n,m");
    vector<string> grid(n);
    for (auto& r : grid) if (!in.token(r, 10000) || (long long)r.size() != m) gradererr("bad input grid");
    // cell kinds: 0 neutral, 1 blue base, 2 red base; idx into the base arrays
    vector<int> kind(n * m, 0), idx(n * m, -1);
    long long nb;
    if (!in.integer(nb) || nb < 0) gradererr("bad input blue count");
    vector<Blue> blue(nb);
    for (long long i = 0; i < nb; i++) {
        long long x, y, g, c, d, v;
        if (!in.integer(x) || !in.integer(y) || !in.integer(g) || !in.integer(c) || !in.integer(d) || !in.integer(v)) gradererr("bad input blue base");
        if (x < 0 || x >= n || y < 0 || y >= m) gradererr("blue base out of grid");
        blue[i] = {g, c};
        kind[x * m + y] = 1; idx[x * m + y] = (int)i;
    }
    long long nr;
    if (!in.integer(nr) || nr < 0) gradererr("bad input red count");
    vector<Red> red(nr);
    long long W = 0;
    for (long long i = 0; i < nr; i++) {
        long long x, y, g, c, d, v;
        if (!in.integer(x) || !in.integer(y) || !in.integer(g) || !in.integer(c) || !in.integer(d) || !in.integer(v)) gradererr("bad input red base");
        if (x < 0 || x >= n || y < 0 || y >= m) gradererr("red base out of grid");
        // defense 0: counts as destroyed from the start (never adds to V, but its value is part of W)
        red[i] = {d, v, 0, d <= 0};
        W += v;
        kind[x * m + y] = 2; idx[x * m + y] = (int)i;
    }
    long long k;
    if (!in.integer(k) || k < 0 || k > 1000) gradererr("bad input fighter count");
    vector<Fighter> fs(k);
    for (long long i = 0; i < k; i++) {
        long long x, y, G, C;
        if (!in.integer(x) || !in.integer(y) || !in.integer(G) || !in.integer(C)) gradererr("bad input fighter");
        fs[i] = {(int)x, (int)y, G, C, 0, 0, false};
    }

    FILE* fo = fopen(argv[2], "rb");
    if (!fo) finish(0, "cannot open output");
    Reader out(fo);
    out.cap = 256ull << 20;  // outputs larger than this cannot be a legitimate answer

    const int FRAME_LIMIT = 15000;
    long long frames = 0;
    bool afterLimit = false;
    long long V = 0;
    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};

    auto parseInt = [](const string& t, long long& v) {
        size_t i = 0;
        bool neg = false;
        if (t.empty()) return false;
        if (t[0] == '+' || t[0] == '-') { neg = t[0] == '-'; i = 1; }
        if (i >= t.size() || t.size() - i > 18) return false;
        long long r = 0;
        for (; i < t.size(); i++) {
            if (t[i] < '0' || t[i] > '9') return false;
            r = r * 10 + (t[i] - '0');
        }
        v = neg ? -r : r;
        return true;
    };

    auto processLine = [&](const string& line) {
        // split into tokens
        string tok[5];
        int nt = 0;
        size_t i = 0;
        while (i < line.size()) {
            while (i < line.size() && Reader::isws((unsigned char)line[i])) i++;
            if (i >= line.size()) break;
            size_t j = i;
            while (j < line.size() && !Reader::isws((unsigned char)line[j])) j++;
            if (nt >= 5) { nt = 6; break; }
            tok[nt++] = line.substr(i, j - i);
            i = j;
        }
        if (nt == 0 || nt > 4) return;
        const string& c = tok[0];
        if (c == "OK") {
            if (nt != 1) return;
            frames++;
            for (auto& f : fs) f.moved = false;
            if (frames >= FRAME_LIMIT) afterLimit = true;
            return;
        }
        long long a[3];
        int need;
        if (c == "move" || c == "fuel" || c == "missile") need = 2;
        else if (c == "attack") need = 3;
        else return;
        if (nt != need + 1) return;
        for (int t = 0; t < need; t++) if (!parseInt(tok[t + 1], a[t])) return;
        long long id = a[0];
        if (id < 0 || id >= k) return;
        Fighter& f = fs[id];
        if (c == "move") {
            long long dir = a[1];
            if (dir < 0 || dir > 3) return;
            if (f.moved) return;
            int nx = f.x + dx[dir], ny = f.y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) return;
            int cell = nx * (int)m + ny;
            if (kind[cell] == 2 && !red[idx[cell]].destroyed) return;
            if (f.fuel < 1) return;
            f.fuel--;
            f.x = nx; f.y = ny; f.moved = true;
        } else if (c == "fuel" || c == "missile") {
            long long cnt = a[1];
            if (cnt <= 0) return;
            int cell = f.x * (int)m + f.y;
            if (kind[cell] != 1) return;
            Blue& b = blue[idx[cell]];
            if (c == "fuel") {
                if (cnt > b.g || cnt > f.G - f.fuel) return;
                b.g -= cnt; f.fuel += cnt;
            } else {
                if (cnt > b.c || cnt > f.C - f.miss) return;
                b.c -= cnt; f.miss += cnt;
            }
        } else {  // attack
            long long dir = a[1], cnt = a[2];
            if (dir < 0 || dir > 3) return;
            if (cnt <= 0 || cnt > f.miss) return;
            int nx = f.x + dx[dir], ny = f.y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) return;
            int cell = nx * (int)m + ny;
            if (kind[cell] != 2) return;
            Red& r = red[idx[cell]];
            if (r.destroyed) return;
            f.miss -= cnt;
            r.recv += cnt;
            if (r.recv >= r.d) { r.destroyed = true; V += r.v; }
        }
    };

    string line;
    bool tooLong = false;
    int ch;
    while ((ch = out.get()) >= 0) {
        if (afterLimit && !Reader::isws(ch)) finish(0, "invalid: non-whitespace output after the 15000th OK");
        if (ch == '\n') {
            if (!tooLong) processLine(line);
            line.clear();
            tooLong = false;
        } else if (!tooLong) {
            if (line.size() >= 4096) { tooLong = true; line.clear(); }
            else line.push_back((char)ch);
        }
    }
    if (out.over) finish(0, "invalid: output too large to verify");
    if (!tooLong && !line.empty()) processLine(line);
    if (afterLimit) {
        // the last line may have completed the 15000th OK without a newline: nothing more to check
    }
    double P;
    if (W <= 0) P = 0;
    else {
        double Plow = 100.0 * (double)V / (double)W;
        if (Plow <= 60.0) P = max(0.0, Plow);
        else {
            double a = 0.6 * (double)W;
            P = min(100.0, 60.0 + log((double)V / a));
        }
    }
    printf("frames=%lld V=%lld W=%lld\n", frames, V, W);
    finish(P, "");
}
