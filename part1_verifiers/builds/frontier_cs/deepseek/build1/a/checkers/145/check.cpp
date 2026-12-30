#include <bits/stdc++.h>
using namespace std;
using Clock = chrono::steady_clock;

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

static const string TEMPLATE[12] = {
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

struct Change {
    int type; // 0: clue, 1: DSU union
    int a, b, c, d;
};

static bool H[13][12], V[12][13];
static vector<int> hc[13][12], vc[12][13];
static int clueId[12][12];
static int needCnt[64], curCnt[64];
static int clueN = 0, unsat = 0;
static int par[169], sz[169], compEdges[169];
static long long selectedEdges = 0;
static vector<Change> hist;
static int solutions = 0;
static bool stopDFS = false;
static long long nodes = 0;
static Clock::time_point startTime;

static int findRoot(int x) {
    while (par[x] != x) x = par[x];
    return x;
}

static void addClueChange(int id) {
    hist.push_back({0, id, curCnt[id], 0, 0});
    ++curCnt[id];
    if (curCnt[id] == needCnt[id]) --unsat;
}

// Returns 0 for a normal edge, 1 if it closes a cycle, 2 if a clue overflows.
static int addEdge(int a, int b, const vector<int> &clues) {
    long long before = selectedEdges;
    ++selectedEdges;
    for (int id : clues) addClueChange(id);
    for (int id : clues) if (curCnt[id] > needCnt[id]) return 2;
    int ra = findRoot(a), rb = findRoot(b);
    if (ra == rb) {
        // The complete graph is one cycle iff every selected edge is in this component.
        bool sole = (before == compEdges[ra]);
        if (sole && unsat == 0) ++solutions;
        return 1;
    }
    int newEdges = compEdges[ra] + compEdges[rb] + 1;
    if (sz[ra] < sz[rb]) swap(ra, rb);
    hist.push_back({1, ra, rb, compEdges[ra], sz[ra]});
    par[rb] = ra;
    sz[ra] += sz[rb];
    compEdges[ra] = newEdges;
    return 0;
}

static void rollback(size_t mark, long long selMark) {
    while (hist.size() > mark) {
        Change ch = hist.back();
        hist.pop_back();
        if (ch.type == 0) {
            int id = ch.a;
            if (curCnt[id] == needCnt[id]) ++unsat;
            curCnt[id] = ch.b;
        } else {
            int ra = ch.a, rb = ch.b;
            par[rb] = rb;
            compEdges[ra] = ch.c;
            sz[ra] = ch.d;
        }
    }
    selectedEdges = selMark;
}

static void dfs(int idx) {
    if (stopDFS || solutions >= 6) return;
    if (idx == 169) return;
    if ((++nodes & ((1LL << 20) - 1)) == 0) {
        if (chrono::duration<double>(Clock::now() - startTime).count() > 8.5) {
            stopDFS = true;
            return;
        }
    }

    int r = idx / 13, c = idx % 13;
    int in = 0;
    if (r > 0 && V[r - 1][c]) ++in;
    if (c > 0 && H[r][c - 1]) ++in;
    if (in > 2) return;
    int needOut = 2 - in;

    int rts[2] = {0, 0}, dns[2] = {0, 0};
    int ways = 0;
    if (in == 0) {
        rts[ways] = 0; dns[ways++] = 0;
        if (c < 12 && r < 12) { rts[ways] = 1; dns[ways++] = 1; }
    } else if (in == 1) {
        if (c < 12) { rts[ways] = 1; dns[ways++] = 0; }
        if (r < 12) { rts[ways] = 0; dns[ways++] = 1; }
    } else {
        rts[ways] = 0; dns[ways++] = 0;
    }
    (void)needOut;

    int vid = r * 13 + c;
    for (int w = 0; w < ways && !stopDFS && solutions < 6; ++w) {
        int rt = rts[w], dn = dns[w];
        if (in + rt + dn != 0 && in + rt + dn != 2) continue;
        size_t mark = hist.size();
        long long selMark = selectedEdges;
        bool closed = false;
        bool bad = false;
        if (rt) {
            H[r][c] = true;
            int nv = vid + 1;
            // hc is indexed by [r][c]
            int st = addEdge(vid, nv, hc[r][c]);
            closed = (st == 1); bad = (st == 2);
        }
        if (!closed && !bad && dn) {
            V[r][c] = true;
            int nv = vid + 13;
            int st = addEdge(vid, nv, vc[r][c]);
            closed = (st == 1); bad = (st == 2);
        }
        if (closed || bad) {
            if (rt) H[r][c] = false;
            if (dn) V[r][c] = false;
            rollback(mark, selMark);
            continue;
        }

        bool ok = true;
        if (r >= 1 && c <= 11) {
            int id = clueId[r - 1][c];
            if (id >= 0 && curCnt[id] != needCnt[id]) ok = false;
        }
        if (ok) dfs(idx + 1);

        if (rt) H[r][c] = false;
        if (dn) V[r][c] = false;
        rollback(mark, selMark);
    }
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { pts(0); return 0; }
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 10'000'000) { pts(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) { pts(0); return 0; }
    int mode;
    if (!(in >> mode) || (mode != 0 && mode != 1)) { pts(0); return 0; }

    vector<string> lines;
    string s;
    while ((int)lines.size() < 12 && getline(out, s)) {
        if (!s.empty() && s.back() == '\r') s.pop_back();
        lines.push_back(s);
    }
    if ((int)lines.size() != 12) { pts(0); return 0; }
    while (getline(out, s)) {
        if (!s.empty() && s.back() == '\r') s.pop_back();
        for (char ch : s) if (!isspace((unsigned char)ch)) { pts(0); return 0; }
    }

    for (int i = 0; i < 12; ++i) for (int j = 0; j < 12; ++j) clueId[i][j] = -1;
    int ones = 0;
    for (int i = 0; i < 12; ++i) {
        if ((int)lines[i].size() != 12) { pts(0); return 0; }
        for (int j = 0; j < 12; ++j) {
            char t = TEMPLATE[i][j];
            char ch = lines[i][j];
            if (t == ' ') {
                if (ch != ' ') { pts(0); return 0; }
            } else {
                if (ch < '0' || ch > '3') { pts(0); return 0; }
                if (mode == 1 && ch == '0') { pts(0); return 0; }
                int id = clueN++;
                clueId[i][j] = id;
                needCnt[id] = ch - '0';
                if (ch == '1') ++ones;
                if (needCnt[id] == 0) {
                    // already satisfied
                } else {
                    ++unsat;
                }
            }
        }
    }
    if (clueN != 56) { pts(0); return 0; }

    for (int i = 0; i < 12; ++i) for (int j = 0; j < 12; ++j) {
        int id = clueId[i][j];
        if (id < 0) continue;
        hc[i][j].push_back(id);
        hc[i + 1][j].push_back(id);
        vc[i][j].push_back(id);
        vc[i][j + 1].push_back(id);
    }

    for (int i = 0; i < 169; ++i) { par[i] = i; sz[i] = 1; compEdges[i] = 0; }
    startTime = Clock::now();
    dfs(0);
    if (stopDFS && solutions < 6) {
        // The instance is pathological for this exact enumerator.  Treat it as a
        // many-solution construction rather than hanging the checker.
        solutions = 6;
    }

    int c = min(solutions, 6);
    long double u = (long double)ones / 56.0L;
    long double P;
    if (c == 0) {
        P = 0;
    } else if (c >= 6) {
        P = 1.0L + 9.0L * u;
    } else if (c == 5) {
        P = 10.0L + 10.0L * u;
    } else if (c == 4) {
        P = 20.0L + 10.0L * u;
    } else if (c == 3) {
        P = 30.0L + 10.0L * u;
    } else if (c == 2) {
        P = 40.0L + 10.0L * u;
    } else {
        long double L = 50.0L + 50.0L * u;
        long double Edef = 56.0L * (1.0L - u);
        if (Edef == 0.0L) {
            P = 100.0L;
        } else if (L <= 60.0L) {
            P = L;
        } else {
            const long double A = 44.8L;
            P = min((long double)100, 60.0L + logl(A / Edef));
        }
    }
    pts(P);
    return 0;
}
