#include <bits/stdc++.h>
using namespace std;

static const string TEMPL[12] = {
    "?   ?   ??? ", "?? ??  ?   ?", "? ? ?  ?   ?", "? ? ?  ???? ",
    "? ? ?  ?    ", "?   ?  ?    ", "            ", "?  ?   ?????",
    "? ?      ?  ", "??   ? ? ?  ", "? ?  ? ? ?  ", "?  ? ??? ?  "
};

struct Key {
    uint64_t a, b;
    bool operator==(Key const& o) const { return a == o.a && b == o.b; }
};
struct Hash {
    size_t operator()(Key const& k) const {
        uint64_t x = k.a + 0x9e3779b97f4a7c15ULL + (k.b << 6) + (k.b >> 2);
        x ^= x >> 30; x *= 0xbf58476d1ce4e5b9ULL;
        x ^= x >> 27; x *= 0x94d049bb133111ebULL;
        x ^= x >> 31;
        return (size_t)x;
    }
};
struct State {
    int top;
    int deg[13];
    int comp[13];
    int closed;
};
static Key packState(const State& s) {
    uint64_t a = s.top;
    for (int c = 0; c < 13; ++c) a |= (uint64_t)(s.deg[c] & 3) << (12 + 2 * c);
    a |= (uint64_t)(s.closed & 1) << 38;
    uint64_t b = 0;
    for (int c = 0; c < 13; ++c) b |= (uint64_t)(s.comp[c] < 0 ? 15 : (s.comp[c] & 15)) << (4 * c);
    return {a, b};
}
static State unpackState(Key k) {
    State s{};
    s.top = (int)(k.a & 4095);
    for (int c = 0; c < 13; ++c) s.deg[c] = (int)((k.a >> (12 + 2 * c)) & 3);
    s.closed = (int)((k.a >> 38) & 1);
    for (int c = 0; c < 13; ++c) {
        int v = (int)((k.b >> (4 * c)) & 15);
        s.comp[c] = (v == 15 ? -1 : v);
    }
    return s;
}
struct DSU {
    int p[26];
    void init() { iota(p, p + 26, 0); }
    int find(int x) { while (p[x] != x) { p[x] = p[p[x]]; x = p[x]; } return x; }
    void uni(int a, int b) { a = find(a); b = find(b); if (a != b) p[b] = a; }
};

static int blankCell[12][12];
static int clueVal[12][12];
static vector<int> freeCols[12];
static unordered_map<Key, int, Hash> memo[13];
static long long nodes = 0;
static const int CAP = 6;
static const long long NODE_LIMIT = 6500000;
static bool node_limit_hit = false;

static int dfs(int row, const State& s) {
    if (row == 12) {
        for (int c = 0; c < 13; ++c) if (s.deg[c] != 0 && s.deg[c] != 2) return 0;
        bool seen[16] = {};
        int comps = 0;
        for (int c = 0; c < 13; ++c) {
            if (s.comp[c] >= 0 && !seen[s.comp[c]]) { seen[s.comp[c]] = true; ++comps; }
        }
        return (s.closed + comps == 1) ? 1 : 0;
    }
    Key key = packState(s);
    auto it = memo[row].find(key);
    if (it != memo[row].end()) return it->second;
    if (++nodes > NODE_LIMIT) {
        node_limit_hit = true;
        return 0;
    }

    int h[12], v[13], fixed[12];
    bool bad = false;
    for (int j = 0; j < 12; ++j) h[j] = (s.top >> j) & 1;
    for (int c = 0; c < 13; ++c) v[c] = (s.deg[c] == 1 ? 1 : 0);
    for (int j = 0; j < 12; ++j) {
        if (!blankCell[row][j]) {
            int x = clueVal[row][j] - h[j] - v[j] - v[j + 1];
            if (x != 0 && x != 1) { bad = true; break; }
            fixed[j] = x;
        } else {
            fixed[j] = -1;
        }
    }
    if (bad) { memo[row][key] = 0; return 0; }

    int fn = (int)freeCols[row].size();
    int total = 0;
    for (int mask = 0; mask < (1 << fn) && !node_limit_hit; ++mask) {
        int b[12];
        for (int j = 0; j < 12; ++j) b[j] = blankCell[row][j] ? -1 : fixed[j];
        for (int t = 0; t < fn; ++t) {
            int j = freeCols[row][t];
            b[j] = (mask >> t) & 1;
        }
        DSU d; d.init();
        int first[13];
        fill(first, first + 13, -1);
        for (int c = 0; c < 13; ++c) {
            int cl = s.comp[c];
            if (cl >= 0) {
                if (first[cl] < 0) first[cl] = c;
                else d.uni(c, first[cl]);
            }
        }
        for (int c = 0; c < 13; ++c) if (v[c]) d.uni(c, 13 + c);
        for (int j = 0; j < 12; ++j) if (b[j]) d.uni(13 + j, 13 + j + 1);
        bool hasNew[26] = {};
        for (int c = 0; c < 13; ++c) hasNew[d.find(13 + c)] = true;
        int closed = s.closed;
        for (int cl = 0; cl < 13; ++cl) {
            if (first[cl] >= 0 && !hasNew[d.find(first[cl])]) ++closed;
        }
        if (closed >= 2) continue;

        State ns{};
        ns.closed = closed;
        bool ok = true;
        for (int c = 0; c < 13; ++c) {
            int dd = v[c] + (c > 0 ? b[c - 1] : 0) + (c < 12 ? b[c] : 0);
            if (dd > 2) { ok = false; break; }
            ns.deg[c] = dd;
        }
        if (!ok) continue;
        int lab = 0, mp[26];
        fill(mp, mp + 26, -1);
        for (int c = 0; c < 13; ++c) {
            if (ns.deg[c] > 0) {
                int rt = d.find(13 + c);
                if (mp[rt] < 0) mp[rt] = lab++;
                ns.comp[c] = mp[rt];
            } else ns.comp[c] = -1;
        }
        int hb = 0;
        for (int j = 0; j < 12; ++j) hb |= b[j] << j;
        ns.top = hb;
        total += dfs(row + 1, ns);
        if (total >= CAP) return memo[row][key] = CAP;
    }
    memo[row][key] = total;
    return total;
}

static int countLoops(const vector<string>& lines) {
    for (int r = 0; r < 12; ++r) {
        freeCols[r].clear();
        for (int c = 0; c < 12; ++c) {
            blankCell[r][c] = (TEMPL[r][c] != '?');
            clueVal[r][c] = blankCell[r][c] ? 0 : lines[r][c] - '0';
            if (blankCell[r][c]) freeCols[r].push_back(c);
        }
    }
    for (int i = 0; i < 13; ++i) memo[i].clear();
    nodes = 0;
    node_limit_hit = false;
    int ans = 0;
    for (int top = 0; top < (1 << 12) && !node_limit_hit; ++top) {
        State s{}; s.top = top; s.closed = 0;
        for (int c = 0; c < 13; ++c) {
            int dd = 0;
            if (c > 0 && ((top >> (c - 1)) & 1)) ++dd;
            if (c < 12 && ((top >> c) & 1)) ++dd;
            s.deg[c] = dd; s.comp[c] = -1;
        }
        int lab = 0, c = 0;
        while (c < 13) {
            if (s.deg[c] > 0) {
                int k = c; s.comp[k] = lab;
                while (k < 12 && ((top >> k) & 1)) { ++k; s.comp[k] = lab; }
                c = k + 1; ++lab;
            } else ++c;
        }
        ans += dfs(0, s);
        if (ans >= CAP) return CAP;
    }
    if (node_limit_hit) return -1;
    return ans;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    int allowed;
    ifstream in(argv[1]);
    if (!(in >> allowed)) { cout << "POINTS 0\n"; return 0; }
    ifstream out(argv[2]);
    vector<string> lines;
    string line;
    while (getline(out, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        lines.push_back(line);
    }
    if ((int)lines.size() != 12) { cout << "POINTS 0\n"; return 0; }
    int ones = 0;
    for (int r = 0; r < 12; ++r) {
        if ((int)lines[r].size() != 12) { cout << "POINTS 0\n"; return 0; }
        for (int c = 0; c < 12; ++c) {
            char ch = lines[r][c];
            if (TEMPL[r][c] == ' ') {
                if (ch != ' ') { cout << "POINTS 0\n"; return 0; }
            } else {
                bool ok = (ch >= '0' && ch <= '3');
                if (allowed == 1 && ch == '0') ok = false;
                if (!ok) { cout << "POINTS 0\n"; return 0; }
                if (ch == '1') ++ones;
            }
        }
    }
    int c = countLoops(lines);
    if (c < 0) { cout << "POINTS 0\n"; return 0; }
    double u = ones / 56.0;
    double score = 0.0;
    if (c == 0) score = 0.0;
    else if (c >= 6) score = 1.0 + 9.0 * u;
    else if (c == 5) score = 10.0 + 10.0 * u;
    else if (c == 4) score = 20.0 + 10.0 * u;
    else if (c == 3) score = 30.0 + 10.0 * u;
    else if (c == 2) score = 40.0 + 10.0 * u;
    else {
        score = 50.0 + 50.0 * u;
        double E = 56.0 * (1.0 - u);
        if (E == 0.0) score = 100.0;
        else if (score > 60.0) score = min(100.0, 60.0 + log(44.8 / E));
    }
    cout << fixed << setprecision(10) << "POINTS " << score << "\n";
    return 0;
}
