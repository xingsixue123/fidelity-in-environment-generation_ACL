// Checker for problem 210: Military Exercise (blue side).
// usage: check <input> <contestant output> <reference (unused)>
// Simulates the contestant's per-frame commands and scores the destroyed value V
// against W = total value of all red bases.
//   P_low = 100*V/W ; if P_low <= 60 -> P = P_low
//   else r = V/(0.6*W), P = min(100, 60+ln r)
// Semantics (see notes/210.md and DECISIONS.md): commands of a frame are applied in
// order; malformed / infeasible lines are ignored; at most 15000 frames ("OK" ends a frame).
#include <bits/stdc++.h>
using namespace std;

typedef long long ll;

static void emit(double p) {
    if (!(p >= 0)) p = 0;           // also catches NaN
    if (p > 100) p = 100;
    printf("POINTS %.9f\n", p);
}

static const int DX[4] = {-1, 1, 0, 0};
static const int DY[4] = {0, 0, -1, 1};
static const int MAX_FRAMES = 15000;
static const size_t MAX_OUT_BYTES = 96u << 20;  // never look at more than 96 MB of output

static bool readFile(const char* path, string& s, size_t cap) {
    FILE* f = fopen(path, "rb");
    if (!f) return false;
    char buf[1 << 16];
    size_t r;
    while (s.size() < cap && (r = fread(buf, 1, sizeof buf, f)) > 0) {
        size_t take = min(r, cap - s.size());
        s.append(buf, take);
    }
    fclose(f);
    return true;
}

// ---- tokenizer for the input file (whitespace separated) ----
struct Tok {
    const string& s;
    size_t p = 0;
    explicit Tok(const string& str) : s(str) {}
    bool next(string& out) {
        while (p < s.size() && isspace((unsigned char)s[p])) p++;
        if (p >= s.size()) return false;
        size_t q = p;
        while (q < s.size() && !isspace((unsigned char)s[q])) q++;
        out.assign(s, p, q - p);
        p = q;
        return true;
    }
    bool nextInt(ll& v) {
        string t;
        if (!next(t)) return false;
        char* e = nullptr;
        v = strtoll(t.c_str(), &e, 10);
        return e && *e == 0;
    }
};

// parse an integer token (optional sign, digits, at most 18 digits)
static bool parseInt(const char* b, const char* e, ll& v) {
    if (b >= e) return false;
    bool neg = false;
    if (*b == '-' || *b == '+') { neg = (*b == '-'); b++; }
    if (b >= e || e - b > 18) return false;
    ll x = 0;
    for (; b < e; b++) {
        if (*b < '0' || *b > '9') return false;
        x = x * 10 + (*b - '0');
    }
    v = neg ? -x : x;
    return true;
}

struct Blue { ll fuel, miss; };
struct Red { ll d, v, recv; bool destroyed; };

int main(int argc, char** argv) {
    if (argc < 3) { emit(0); return 0; }
    string in;
    if (!readFile(argv[1], in, (size_t)1 << 30)) { emit(0); return 0; }
    Tok tk(in);
    ll n, m;
    if (!tk.nextInt(n) || !tk.nextInt(m) || n < 1 || m < 1 || n > 100000 || m > 100000) { emit(0); return 0; }
    vector<string> grid(n);
    for (ll i = 0; i < n; i++) {
        if (!tk.next(grid[i]) || (ll)grid[i].size() != m) { emit(0); return 0; }
    }
    auto inb = [&](ll x, ll y) { return x >= 0 && x < n && y >= 0 && y < m; };
    // base attribute tables: cell -> index, -1 if none
    vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    vector<Blue> blues;
    vector<Red> reds;
    ll nb;
    if (!tk.nextInt(nb) || nb < 0) { emit(0); return 0; }
    for (ll i = 0; i < nb; i++) {
        ll x, y, g, c, d, v;
        if (!tk.nextInt(x) || !tk.nextInt(y) || !tk.nextInt(g) || !tk.nextInt(c) || !tk.nextInt(d) || !tk.nextInt(v)) { emit(0); return 0; }
        if (!inb(x, y)) continue;
        if (blueAt[x * m + y] >= 0) { // duplicate entries on one cell: pool the supplies
            blues[blueAt[x * m + y]].fuel += g;
            blues[blueAt[x * m + y]].miss += c;
            continue;
        }
        blueAt[x * m + y] = (int)blues.size();
        blues.push_back({g, c});
    }
    ll nr;
    if (!tk.nextInt(nr) || nr < 0) { emit(0); return 0; }
    ll W = 0;
    for (ll i = 0; i < nr; i++) {
        ll x, y, g, c, d, v;
        if (!tk.nextInt(x) || !tk.nextInt(y) || !tk.nextInt(g) || !tk.nextInt(c) || !tk.nextInt(d) || !tk.nextInt(v)) { emit(0); return 0; }
        W += v;
        if (!inb(x, y)) continue;
        if (redAt[x * m + y] >= 0) { // duplicate: keep the first for attack purposes (never happens in the data)
            continue;
        }
        redAt[x * m + y] = (int)reds.size();
        reds.push_back({d, v, 0, false});
    }
    ll k;
    if (!tk.nextInt(k) || k < 0) { emit(0); return 0; }
    vector<ll> px(k), py(k), fuel(k, 0), miss(k, 0), G(k), C(k);
    for (ll i = 0; i < k; i++) {
        if (!tk.nextInt(px[i]) || !tk.nextInt(py[i]) || !tk.nextInt(G[i]) || !tk.nextInt(C[i])) { emit(0); return 0; }
        if (!inb(px[i], py[i])) { emit(0); return 0; }
    }
    if (W <= 0) { emit(0); return 0; }

    string out;
    if (!readFile(argv[2], out, MAX_OUT_BYTES)) { emit(0); return 0; }

    ll V = 0;
    int frames = 0;
    vector<char> moved(k, 0);
    auto blocked = [&](ll x, ll y) -> bool {  // not enterable?
        if (!inb(x, y)) return true;
        if (grid[x][y] == '#') {
            int r = redAt[x * m + y];
            return !(r >= 0 && reds[r].destroyed);
        }
        return false;
    };

    size_t pos = 0;
    const size_t L = out.size();
    bool pendingCmds = false;
    while (pos < L && frames < MAX_FRAMES) {
        // extract line
        size_t e = pos;
        while (e < L && out[e] != '\n') e++;
        const char* lb = out.data() + pos;
        const char* le = out.data() + e;
        pos = e + 1;
        // tokenize
        const char* tokB[6];
        const char* tokE[6];
        int nt = 0;
        const char* q = lb;
        bool toomany = false;
        while (q < le) {
            while (q < le && (*q == ' ' || *q == '\t' || *q == '\r' || *q == '\v' || *q == '\f')) q++;
            if (q >= le) break;
            const char* s0 = q;
            while (q < le && !(*q == ' ' || *q == '\t' || *q == '\r' || *q == '\v' || *q == '\f')) q++;
            if (nt < 6) { tokB[nt] = s0; tokE[nt] = q; nt++; }
            else toomany = true;
        }
        if (nt == 0) continue;
        if (toomany) continue;
        auto is = [&](int i, const char* w) {
            size_t len = strlen(w);
            return (size_t)(tokE[i] - tokB[i]) == len && memcmp(tokB[i], w, len) == 0;
        };
        if (is(0, "OK")) {
            if (nt == 1) {
                frames++;
                fill(moved.begin(), moved.end(), 0);
                pendingCmds = false;
            }
            continue;
        }
        pendingCmds = true;
        ll a[3];
        auto ints = [&](int cnt) -> bool {
            if (nt != cnt + 1) return false;
            for (int i = 0; i < cnt; i++)
                if (!parseInt(tokB[i + 1], tokE[i + 1], a[i])) return false;
            return true;
        };
        if (is(0, "move")) {
            if (!ints(2)) continue;
            ll id = a[0], d = a[1];
            if (id < 0 || id >= k || d < 0 || d > 3) continue;
            if (moved[id] || fuel[id] <= 0) continue;
            ll x = px[id] + DX[d], y = py[id] + DY[d];
            if (blocked(x, y)) continue;
            px[id] = x; py[id] = y; fuel[id]--; moved[id] = 1;
        } else if (is(0, "attack")) {
            if (!ints(3)) continue;
            ll id = a[0], d = a[1], cnt = a[2];
            if (id < 0 || id >= k || d < 0 || d > 3) continue;
            if (cnt < 0 || cnt > miss[id]) continue;
            ll x = px[id] + DX[d], y = py[id] + DY[d];
            if (!inb(x, y)) continue;
            int r = redAt[x * m + y];
            if (r < 0 || reds[r].destroyed) continue;
            miss[id] -= cnt;
            reds[r].recv += cnt;
            if (reds[r].recv >= reds[r].d) { reds[r].destroyed = true; V += reds[r].v; }
        } else if (is(0, "fuel")) {
            if (!ints(2)) continue;
            ll id = a[0], cnt = a[1];
            if (id < 0 || id >= k || cnt <= 0) continue;
            int b = blueAt[px[id] * m + py[id]];
            if (b < 0) continue;
            ll t = min(cnt, min(blues[b].fuel, G[id] - fuel[id]));
            if (t <= 0) continue;
            blues[b].fuel -= t; fuel[id] += t;
        } else if (is(0, "missile")) {
            if (!ints(2)) continue;
            ll id = a[0], cnt = a[1];
            if (id < 0 || id >= k || cnt <= 0) continue;
            int b = blueAt[px[id] * m + py[id]];
            if (b < 0) continue;
            ll t = min(cnt, min(blues[b].miss, C[id] - miss[id]));
            if (t <= 0) continue;
            blues[b].miss -= t; miss[id] += t;
        }
        // unknown commands: ignored
    }
    (void)pendingCmds;

    double Plow = 100.0 * (double)V / (double)W;
    double P;
    if (Plow <= 60.0) {
        P = max(0.0, Plow);
    } else {
        double a = 0.6 * (double)W;
        double r = (double)V / a;
        P = min(100.0, 60.0 + log(r));
    }
    emit(P);
    return 0;
}
