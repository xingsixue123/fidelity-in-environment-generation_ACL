#include <bits/stdc++.h>
using namespace std;

static const int W = 12, H = 12;
static const char* TPL[12] = {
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

struct LoopCounter {
    int hid[13][12], vid[12][13];
    int E = 0;
    int clueId[12][12], clueTarget[56], NCLUE = 0;
    vector<array<int,4>> clEdges;
    vector<vector<int>> vtEdges;
    vector<int> e2clue[312], e2vert[312];
    static const int NVERT = 169;
    int8_t e[312];
    int c1[56], cu[56];
    int v1[169], vu[169];
    deque<int> qc, qv;
    long long solutions = 0, nodes = 0;
    long long LIMIT = 6;
    int ER[312], EC[312];
    int par[169];

    int findp(int x) { while (par[x] != x) { par[x] = par[par[x]]; x = par[x]; } return x; }

    void setEdge(int id, int val) {
        if (e[id] != -1) return;
        e[id] = (int8_t)val;
        for (int ci : e2clue[id]) { c1[ci] += val; cu[ci] -= 1; qc.push_back(ci); }
        for (int vi : e2vert[id]) { v1[vi] += val; vu[vi] -= 1; qv.push_back(vi); }
    }

    bool checkClosedCycles() {
        bool any = false;
        for (int i = 0; i < NVERT; i++) par[i] = i;
        for (int i = 0; i < E; i++) if (e[i] == 1) {
            any = true;
            int a = ER[i], b = EC[i];
            int ra = findp(a), rb = findp(b);
            if (ra != rb) par[ra] = rb;
        }
        if (!any) return true;
        static char compRoot[169], complete[169], has[169];
        for (int i = 0; i < NVERT; i++) { compRoot[i] = 0; complete[i] = 0; has[i] = 0; }
        for (int i = 0; i < E; i++) if (e[i] == 1) has[findp(ER[i])] = 1;
        for (int vi = 0; vi < NVERT; vi++) {
            if (v1[vi] == 0 && vu[vi] == 0) continue;
            int r = findp(vi);
            if (!compRoot[r]) { compRoot[r] = 1; complete[r] = 1; }
            if (!(v1[vi] == 2 && vu[vi] == 0)) complete[r] = 0;
        }
        int cnt = 0;
        for (int r = 0; r < NVERT; r++) if (has[r] && compRoot[r] && complete[r]) cnt++;
        if (cnt >= 2) return false;
        if (cnt == 1) {
            for (int i = 0; i < E; i++) if (e[i] == -1) setEdge(i, 0);
        }
        return true;
    }

    bool propagate() {
        do {
            while (!qc.empty() || !qv.empty()) {
                while (!qc.empty()) {
                    int ci = qc.front(); qc.pop_front();
                    int d = clueTarget[ci];
                    if (c1[ci] > d || c1[ci] + cu[ci] < d) return false;
                    if (c1[ci] == d) {
                        for (int id : clEdges[ci]) if (e[id] == -1) setEdge(id, 0);
                    } else if (c1[ci] + cu[ci] == d) {
                        for (int id : clEdges[ci]) if (e[id] == -1) setEdge(id, 1);
                    } else if (cu[ci] == 1) {
                        int need = d - c1[ci];
                        for (int id : clEdges[ci]) if (e[id] == -1) setEdge(id, need);
                    }
                }
                while (!qv.empty()) {
                    int vi = qv.front(); qv.pop_front();
                    auto& ed = vtEdges[vi];
                    if (v1[vi] > 2) return false;
                    if (v1[vi] == 2) {
                        for (int id : ed) if (e[id] == -1) setEdge(id, 0);
                    } else if (v1[vi] == 1) {
                        if (vu[vi] == 0) return false;
                        if (vu[vi] == 1) {
                            for (int id : ed) if (e[id] == -1) setEdge(id, 1);
                        }
                    } else if (v1[vi] == 0) {
                        if (vu[vi] == 1) {
                            for (int id : ed) if (e[id] == -1) setEdge(id, 0);
                        }
                    }
                }
            }
            if (!checkClosedCycles()) return false;
        } while (!qc.empty() || !qv.empty());
        return true;
    }

    void countSolution() {
        int cntEdges = 0;
        for (int i = 0; i < NVERT; i++) par[i] = i;
        for (int i = 0; i < E; i++) if (e[i] == 1) {
            cntEdges++;
            int ra = findp(ER[i]), rb = findp(EC[i]);
            if (ra != rb) par[ra] = rb;
        }
        if (cntEdges == 0) return;
        set<int> roots;
        for (int i = 0; i < E; i++) if (e[i] == 1) roots.insert(findp(ER[i]));
        if (roots.size() == 1) solutions++;
    }

    struct Branch { vector<pair<int,int>> assigns; };

    bool makeBranch(vector<Branch>& alts) {
        for (int vi = 0; vi < NVERT; vi++) {
            if (v1[vi] == 0 && vu[vi] == 2) {
                vector<int> ids;
                for (int id : vtEdges[vi]) if (e[id] == -1) ids.push_back(id);
                if (ids.size() == 2) {
                    alts.push_back({{{ids[0],1},{ids[1],1}}});
                    alts.push_back({{{ids[0],0},{ids[1],0}}});
                    return true;
                }
            }
            if (v1[vi] == 1 && vu[vi] == 2) {
                vector<int> ids;
                for (int id : vtEdges[vi]) if (e[id] == -1) ids.push_back(id);
                if (ids.size() == 2) {
                    alts.push_back({{{ids[0],1},{ids[1],0}}});
                    alts.push_back({{{ids[0],0},{ids[1],1}}});
                    return true;
                }
            }
        }
        for (int ci = 0; ci < NCLUE; ci++) {
            int d = clueTarget[ci];
            if (cu[ci] == 2 && d - c1[ci] == 1) {
                vector<int> ids;
                for (int id : clEdges[ci]) if (e[id] == -1) ids.push_back(id);
                if (ids.size() == 2) {
                    alts.push_back({{{ids[0],1},{ids[1],0}}});
                    alts.push_back({{{ids[0],0},{ids[1],1}}});
                    return true;
                }
            }
            if (cu[ci] == 2 && d - c1[ci] == 0) {
                vector<int> ids;
                for (int id : clEdges[ci]) if (e[id] == -1) ids.push_back(id);
                if (ids.size() == 2) {
                    alts.push_back({{{ids[0],0},{ids[1],0}}});
                    return true;
                }
            }
            if (cu[ci] == 2 && d - c1[ci] == 2) {
                vector<int> ids;
                for (int id : clEdges[ci]) if (e[id] == -1) ids.push_back(id);
                if (ids.size() == 2) {
                    alts.push_back({{{ids[0],1},{ids[1],1}}});
                    return true;
                }
            }
        }
        double bestScore = -1; int best = -1;
        for (int id = 0; id < E; id++) if (e[id] == -1) {
            double sc = 0;
            for (int ci : e2clue[id]) { int u = cu[ci]; if (u > 0) sc += 1.0 / u; }
            for (int vi : e2vert[id]) { int u = vu[vi]; if (u > 0) sc += 1.0 / u; }
            if (sc > bestScore) { bestScore = sc; best = id; }
        }
        if (best == -1) return false;
        alts.push_back({{{best,1}}});
        alts.push_back({{{best,0}}});
        return true;
    }

    void dfs() {
        nodes++;
        if (solutions >= LIMIT) return;
        bool full = true;
        for (int i = 0; i < E; i++) if (e[i] == -1) { full = false; break; }
        if (full) { countSolution(); return; }
        vector<Branch> alts;
        if (!makeBranch(alts)) { countSolution(); return; }
        int8_t se[312]; int sc1[56], scu[56], sv1[169], svu[169];
        memcpy(se, e, E);
        memcpy(sc1, c1, sizeof(c1));
        memcpy(scu, cu, sizeof(cu));
        memcpy(sv1, v1, sizeof(v1));
        memcpy(svu, vu, sizeof(vu));
        for (auto& br : alts) {
            if (solutions >= LIMIT) break;
            for (auto& pr : br.assigns) setEdge(pr.first, pr.second);
            if (propagate()) dfs();
            memcpy(e, se, E);
            memcpy(c1, sc1, sizeof(c1));
            memcpy(cu, scu, sizeof(cu));
            memcpy(v1, sv1, sizeof(v1));
            memcpy(vu, svu, sizeof(vu));
            qc.clear(); qv.clear();
        }
    }

    long long run(const vector<string>& puzzle) {
        E = 0;
        for (int r = 0; r <= H; r++) for (int c = 0; c < W; c++) hid[r][c] = E++;
        for (int r = 0; r < H; r++) for (int c = 0; c <= W; c++) vid[r][c] = E++;
        for (int r = 0; r <= H; r++) for (int c = 0; c < W; c++) {
            int id = hid[r][c]; ER[id] = r * 13 + c; EC[id] = r * 13 + c + 1;
        }
        for (int r = 0; r < H; r++) for (int c = 0; c <= W; c++) {
            int id = vid[r][c]; ER[id] = r * 13 + c; EC[id] = (r + 1) * 13 + c;
        }
        for (int i = 0; i < H; i++) for (int j = 0; j < W; j++) clueId[i][j] = -1;
        NCLUE = 0;
        for (int i = 0; i < H; i++) for (int j = 0; j < W; j++)
            if (TPL[i][j] == '?') {
                clueId[i][j] = NCLUE++;
                clueTarget[NCLUE - 1] = 0;
            }
        clEdges.assign(NCLUE, {});
        for (int i = 0; i < H; i++) for (int j = 0; j < W; j++) if (clueId[i][j] >= 0) {
            int ci = clueId[i][j];
            clEdges[ci] = {hid[i][j], hid[i+1][j], vid[i][j], vid[i][j+1]};
        }
        vtEdges.assign(NVERT, {});
        for (int r = 0; r <= H; r++) for (int c = 0; c <= W; c++) {
            int vi = r * 13 + c;
            if (c > 0) vtEdges[vi].push_back(hid[r][c-1]);
            if (c < W) vtEdges[vi].push_back(hid[r][c]);
            if (r > 0) vtEdges[vi].push_back(vid[r-1][c]);
            if (r < H) vtEdges[vi].push_back(vid[r][c]);
        }
        for (int i = 0; i < E; i++) { e2clue[i].clear(); e2vert[i].clear(); }
        for (int ci = 0; ci < NCLUE; ci++) for (int id : clEdges[ci]) e2clue[id].push_back(ci);
        for (int vi = 0; vi < NVERT; vi++) for (int id : vtEdges[vi]) e2vert[id].push_back(vi);
        for (int i = 0; i < H; i++) for (int j = 0; j < W; j++)
            if (clueId[i][j] >= 0) clueTarget[clueId[i][j]] = puzzle[i][j] - '0';
        for (int i = 0; i < E; i++) e[i] = -1;
        for (int ci = 0; ci < NCLUE; ci++) { c1[ci] = 0; cu[ci] = 4; qc.push_back(ci); }
        for (int vi = 0; vi < NVERT; vi++) { v1[vi] = 0; vu[vi] = (int)vtEdges[vi].size(); }
        solutions = 0; nodes = 0;
        if (propagate()) dfs();
        return solutions;
    }
};

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    int task;
    if (!(in >> task)) { cout << "POINTS 0\n"; return 0; }
    if (task != 0 && task != 1) { cout << "POINTS 0\n"; return 0; }

    ifstream out(argv[2]);
    if (!out) { cout << "POINTS 0\n"; return 0; }
    {
        out.seekg(0, ios::end);
        streamoff sz = out.tellg();
        out.seekg(0, ios::beg);
        if (sz < 0 || sz > 1000000LL) { cout << "POINTS 0\n"; return 0; }
    }
    vector<string> lines;
    string line;
    while ((int)lines.size() < 12 && getline(out, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        lines.push_back(line);
    }
    if ((int)lines.size() < 12) { cout << "POINTS 0\n"; return 0; }
    while (getline(out, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        bool blank = true;
        for (char ch : line) if (!isspace((unsigned char)ch)) { blank = false; break; }
        if (!blank) { cout << "POINTS 0\n"; return 0; }
    }
    for (int i = 0; i < 12; i++) if ((int)lines[i].size() != 12) { cout << "POINTS 0\n"; return 0; }

    int ones = 0;
    for (int i = 0; i < 12; i++) for (int j = 0; j < 12; j++) {
        char ch = lines[i][j];
        if (TPL[i][j] == ' ') {
            if (ch != ' ') { cout << "POINTS 0\n"; return 0; }
        } else {
            if (ch < '0' || ch > '3') { cout << "POINTS 0\n"; return 0; }
            if (task == 1 && ch == '0') { cout << "POINTS 0\n"; return 0; }
            if (ch == '1') ones++;
        }
    }

    LoopCounter lc;
    long long c = lc.run(lines);
    double u = (double)ones / 56.0;
    double P;
    if (c <= 0) P = 0.0;
    else if (c >= 6) P = 1.0 + 9.0 * u;
    else {
        if (c == 5) P = 10.0 + 10.0 * u;
        else if (c == 4) P = 20.0 + 10.0 * u;
        else if (c == 3) P = 30.0 + 10.0 * u;
        else if (c == 2) P = 40.0 + 10.0 * u;
        else { // c == 1
            double L = 50.0 + 50.0 * u;
            double E = 56.0 * (1.0 - u);
            if (E == 0.0) P = 100.0;
            else if (L <= 60.0) P = L;
            else {
                double a = 44.8;
                double r = a / E;
                P = min(100.0, 60.0 + log(r));
            }
        }
    }
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << P << "\n";
    return 0;
}
