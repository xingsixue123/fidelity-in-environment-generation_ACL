#include <bits/stdc++.h>
using namespace std;

static const vector<string> tpl = {
    "?   ?   ??? ",
    "?? ??  ?   ?",
    "? ? ?  ?   ?",
    "? ? ?  ???? ",
    "? ? ?  ?    ",
    "?   ?  ?    ",
    "            ",
    "?  ?   ?????",
    "? ?      ?  ",
    "??   ? ? ?  ",
    "? ?  ? ? ?  ",
    "?  ? ??? ?  "
};

struct State {
    unsigned h, v;
    int cycles;
    array<int,13> match;
    bool operator==(const State &o) const { return h==o.h && v==o.v && cycles==o.cycles && match==o.match; }
};

struct StateHash {
    size_t operator()(const State &s) const {
        size_t x = s.h * 1000003ULL + s.v;
        x ^= x >> 15; x *= 0x9e3779b97f4a7c15ULL;
        x ^= s.cycles * 3141592653589793238ULL;
        for (int i = 0; i < 13; i++) {
            x ^= x >> 11;
            x = x * 1000003ULL + s.match[i] + 7;
        }
        return x;
    }
};

struct DSU {
    vector<int> p, r;
    DSU(int n): p(n), r(n, 0) { iota(p.begin(), p.end(), 0); }
    int find(int x) { return p[x] == x ? x : p[x] = find(p[x]); }
    bool unite(int a, int b) {
        a = find(a); b = find(b);
        if (a == b) return false;
        if (r[a] < r[b]) swap(a, b);
        p[b] = a;
        if (r[a] == r[b]) r[a]++;
        return true;
    }
};

static void print_points(double p) {
    p = max(0.0, min(100.0, p));
    cout << fixed << setprecision(6) << p << std::endl;
    cout.flush();
}

static void genRowTrans(int row, unsigned htop, vector<pair<unsigned,unsigned>> &res) {
    res.clear();
    vector<int> vmask(13, 0), hmask(13, 0);
    function<void(int,int)> rec = [&](int pos, int prevV) {
        if (pos == 12) {
            unsigned vm = 0, hm = 0;
            for (int i = 0; i < 13; i++) { vm |= vmask[i] << i; hm |= hmask[i] << i; }
            res.push_back({vm, hm});
            return;
        }
        int clue = tpl[row][pos] == ' ' ? -1 : tpl[row][pos] - '0';
        for (int nv = 0; nv < 2; nv++) {
            for (int b = 0; b < 2; b++) {
                if (clue != -1 && ((htop >> pos & 1) + b + prevV + nv) != clue) continue;
                vmask[pos + 1] = nv;
                hmask[pos] = b;
                rec(pos + 1, nv);
            }
        }
    };
    vmask[0] = 0;
    rec(0, 0);
}

static void addEdge(DSU &dsu, int a, int b, int &cycles, bool &ok) {
    if (!ok) return;
    if (!dsu.unite(a, b)) {
        cycles++;
        if (cycles > 1) ok = false;
    }
}

int main(int argc, char **argv) {
    if (argc != 4) { print_points(0); return 0; }
    ifstream in(argv[1]);
    if (!in) { print_points(0); return 0; }
    int mode;
    if (!(in >> mode) || (mode != 0 && mode != 1)) { print_points(0); return 0; }

    ifstream out(argv[2]);
    if (!out) { print_points(0); return 0; }
    vector<string> lines(12);
    for (int i = 0; i < 12; i++) {
        if (!getline(out, lines[i])) { print_points(0); return 0; }
        while (!lines[i].empty() && (lines[i].back() == '\r' || lines[i].back() == '\n')) lines[i].pop_back();
        if ((int)lines[i].size() != 12) { print_points(0); return 0; }
    }
    string extra;
    if (getline(out, extra)) {
        while (!extra.empty() && isspace((unsigned char)extra.back())) extra.pop_back();
        if (!extra.empty()) { print_points(0); return 0; }
    }
    vector<vector<int>> clue(12, vector<int>(12, -1));
    for (int r = 0; r < 12; r++) {
        for (int c = 0; c < 12; c++) {
            if (tpl[r][c] == '?') {
                int d = lines[r][c] - '0';
                if (lines[r][c] < '0' || lines[r][c] > '9') { print_points(0); return 0; }
                if (mode == 0) { if (d < 0 || d > 3) { print_points(0); return 0; } }
                else { if (d < 1 || d > 3) { print_points(0); return 0; } }
                clue[r][c] = d;
            } else {
                if (lines[r][c] != ' ') { print_points(0); return 0; }
            }
        }
    }

    // row transition cache: (row, htop) -> list of (vmask,hmask)
    unordered_map<unsigned long long, vector<pair<unsigned,unsigned>>> transCache;
    auto getTrans = [&](int row, unsigned htop) -> const vector<pair<unsigned,unsigned>>& {
        unsigned long long key = (unsigned long long)row * 1000000ULL + htop;
        auto it = transCache.find(key);
        if (it != transCache.end()) return it->second;
        vector<pair<unsigned,unsigned>> v;
        genRowTrans(row, htop, v);
        return transCache.emplace(key, move(v)).first->second;
    };

    unordered_map<State,long long,StateHash> dp;
    for (unsigned htop = 0; htop < (1U << 13); htop++) {
        State s;
        s.h = htop; s.v = 0; s.cycles = 0;
        s.match.fill(-1);
        dp[s] = 1;
    }

    for (int row = 0; row < 12; row++) {
        unordered_map<State,long long,StateHash> ndp;
        for (auto &pr : dp) {
            const State st = pr.first;
            long long cnt = pr.second;
            for (auto &tr : getTrans(row, st.h)) {
                unsigned nv = tr.first, nh = tr.second;
                // degree check for vertices on current row boundary
                bool ok = true;
                for (int c = 0; c < 13; c++) {
                    int deg = (c > 0 ? (st.h >> (c - 1) & 1) : 0) +
                              (c < 12 ? (st.h >> c & 1) : 0) +
                              (st.v >> c & 1) + (nv >> c & 1);
                    if (deg != 0 && deg != 2) { ok = false; break; }
                }
                if (!ok) continue;
                DSU dsu(26);
                int cycles = st.cycles;
                ok = true;
                // add previous matching among row+1 open endpoints
                for (int c = 0; c < 13; c++) {
                    int d = st.match[c];
                    if (d > c) addEdge(dsu, c, d, cycles, ok);
                }
                // add vertical edges from row+1 to row+2
                for (int c = 0; c < 13; c++) if (nv >> c & 1) addEdge(dsu, c, 13 + c, cycles, ok);
                // add horizontal edges along row+2
                for (int c = 0; c < 12; c++) if (nh >> c & 1) addEdge(dsu, 13 + c, 14 + c, cycles, ok);
                if (!ok) continue;

                State ns;
                ns.h = nh; ns.v = nv; ns.cycles = cycles;
                ns.match.fill(-1);
                // open endpoints on row+2 are vertices with degree 1 from above
                vector<int> open;
                for (int c = 0; c < 13; c++) {
                    int deg = (c > 0 ? (nh >> (c - 1) & 1) : 0) +
                              (c < 12 ? (nh >> c & 1) : 0) +
                              (nv >> c & 1);
                    if (deg == 1) open.push_back(c);
                }
                // group open endpoints by DSU root
                unordered_map<int, vector<int>> groups;
                for (int c : open) groups[dsu.find(13 + c)].push_back(c);
                bool bad = false;
                for (auto &g : groups) {
                    if (g.second.size() > 2) { bad = true; break; }
                    if (g.second.size() == 2) {
                        ns.match[g.second[0]] = g.second[1];
                        ns.match[g.second[1]] = g.second[0];
                    }
                }
                if (bad || open.size() % 2) continue;
                auto it = ndp.find(ns);
                if (it == ndp.end()) ndp[ns] = cnt;
                else it->second = min(100LL, it->second + cnt);
            }
        }
        dp.swap(ndp);
        if (dp.empty()) break;
    }

    long long sols = 0;
    for (auto &pr : dp) {
        const State &st = pr.first;
        bool good = (st.cycles == 1);
        for (int c = 0; c < 13 && good; c++) {
            int deg = (c > 0 ? (st.h >> (c - 1) & 1) : 0) +
                      (c < 12 ? (st.h >> c & 1) : 0) +
                      (st.v >> c & 1);
            if (deg != 0 && deg != 2) good = false;
            if (st.match[c] != -1) good = false;
        }
        if (good) sols = min(100LL, sols + pr.second);
    }

    int c = (int)min<long long>(sols, 6);
    int ones = 0;
    for (int r = 0; r < 12; r++) for (int col = 0; col < 12; col++) if (clue[r][col] == 1) ones++;
    double u = (double)ones / 56.0;
    double points;
    if (c == 0) points = 0.0;
    else if (c >= 6) points = 1.0 + 9.0 * u;
    else if (c == 5) points = 10.0 + 10.0 * u;
    else if (c == 4) points = 20.0 + 10.0 * u;
    else if (c == 3) points = 30.0 + 10.0 * u;
    else if (c == 2) points = 40.0 + 10.0 * u;
    else { // c == 1
        double E = 56.0 * (1.0 - u);
        if (E <= 1e-12) points = 100.0;
        else {
            double L = 50.0 + 50.0 * u;
            if (L <= 60.0) points = L;
            else points = min(100.0, 60.0 + log(44.8 / E));
        }
    }
    print_points(points);
    return 0;
}
