#include <bits/stdc++.h>
using namespace std;

static const char* TEMPLATE_[12] = {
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
"?  ? ??? ?  ",
};

static bool CLUE[12][12];
static int GRID[12][12];
static int Hprev[12], Hcur[12], Vprev[13], Vcur[13];
static int parent_[169], rnk[169], deg_[169];
static int histA[400], histB[400], histR[400];
static int histSz;
static int sel[12][12], tot[12][12];
static int COUNT;
static int CLOSED;
static long long NODES;
static long long NODE_LIMIT = 400000000LL;
static chrono::steady_clock::time_point DEADLINE;
static bool TIMED_OUT;

static int find_(int x) {
    while (parent_[x] != x) x = parent_[x];
    return x;
}

static bool unite(int u, int v) {
    int ru = find_(u), rv = find_(v);
    if (ru == rv) return false;
    if (rnk[ru] < rnk[rv]) swap(ru, rv);
    histA[histSz] = rv; histB[histSz] = ru; histR[histSz] = rnk[ru]; histSz++;
    parent_[rv] = ru;
    if (rnk[ru] == rnk[rv]) rnk[ru]++;
    return true;
}

static void rollback(int mark) {
    while (histSz > mark) {
        --histSz;
        int rv = histA[histSz], ru = histB[histSz], rr = histR[histSz];
        parent_[rv] = rv; rnk[ru] = rr;
    }
}

static int edgeCells(int typ, int r, int c, int out[2][2]) {
    int n = 0;
    if (typ == 0) {
        if (r >= 1) { out[n][0] = r-1; out[n][1] = c; n++; }
        if (r <= 11) { out[n][0] = r; out[n][1] = c; n++; }
    } else {
        if (c >= 1) { out[n][0] = r; out[n][1] = c-1; n++; }
        if (c <= 11) { out[n][0] = r; out[n][1] = c; n++; }
    }
    return n;
}

static bool setEdge(int typ, int r, int c, int val, int changed[2][2], int &nch) {
    int cells[2][2];
    int n = edgeCells(typ, r, c, cells);
    nch = 0;
    for (int i = 0; i < n; i++) {
        int cr = cells[i][0], cc = cells[i][1];
        tot[cr][cc]++; sel[cr][cc] += val;
        changed[nch][0] = cr; changed[nch][1] = cc; nch++;
        bool bad = false;
        if (tot[cr][cc] > 4) bad = true;
        else if (CLUE[cr][cc]) {
            int d = GRID[cr][cc];
            if (sel[cr][cc] > d || sel[cr][cc] + (4 - tot[cr][cc]) < d) bad = true;
        }
        if (bad) {
            for (int j = 0; j < nch; j++) {
                int ar = changed[j][0], ac = changed[j][1];
                tot[ar][ac]--; sel[ar][ac] -= val;
            }
            nch = 0;
            return false;
        }
    }
    return true;
}

static void unsetEdge(int val, int changed[2][2], int nch) {
    for (int i = 0; i < nch; i++) {
        int cr = changed[i][0], cc = changed[i][1];
        tot[cr][cc]--; sel[cr][cc] -= val;
    }
}

static bool onlyComponent(int u) {
    int ru = find_(u);
    for (int w = 0; w < 169; w++)
        if (deg_[w] > 0 && find_(w) != ru) return false;
    return true;
}

static void rec(int r, int c) {
    if (COUNT >= 6 || TIMED_OUT) return;
    NODES++;
    if (NODES > NODE_LIMIT) { TIMED_OUT = true; return; }
    if ((NODES & 0xFFFFF) == 0 && chrono::steady_clock::now() > DEADLINE) {
        TIMED_OUT = true; return;
    }
    if (r == 13) {
        if (CLOSED == 1) COUNT++;
        return;
    }
    int left = (c > 0) ? Hcur[c-1] : 0;
    int up = (r > 0) ? Vprev[c] : 0;
    int base = left + up;
    int opts[4][2]; int no = 0;
    int rtmax = (c < 12) ? 1 : 0;
    int dnmax = (r < 12) ? 1 : 0;
    for (int rt = 0; rt <= rtmax; rt++)
        for (int dn = 0; dn <= dnmax; dn++)
            if (base + rt + dn == 0 || base + rt + dn == 2) {
                opts[no][0] = rt; opts[no][1] = dn; no++;
            }
    for (int i = 0; i < no; i++)
        for (int j = i+1; j < no; j++)
            if (opts[j][0]+opts[j][1] > opts[i][0]+opts[i][1]) {
                swap(opts[i][0], opts[j][0]); swap(opts[i][1], opts[j][1]);
            }
    for (int oi = 0; oi < no; oi++) {
        int rt = opts[oi][0], dn = opts[oi][1];
        int mark = histSz;
        int oldclosed = CLOSED;
        bool ok = true;
        int chH[2][2], chV[2][2]; int nchH = 0, nchV = 0;
        bool incH = false, incV = false;
        if (c < 12) {
            if (!setEdge(0, r, c, rt, chH, nchH)) ok = false;
        }
        if (ok && r < 12) {
            if (!setEdge(1, r, c, dn, chV, nchV)) ok = false;
        }
        if (ok) {
            if (rt) {
                int u = r*13 + c, v = u + 1;
                deg_[u]++; deg_[v]++; incH = true;
                if (!unite(u, v)) {
                    if (CLOSED || !onlyComponent(u)) ok = false;
                    else CLOSED = 1;
                }
            }
            if (ok && dn) {
                int u = r*13 + c, v = (r+1)*13 + c;
                deg_[u]++; deg_[v]++; incV = true;
                if (!unite(u, v)) {
                    if (CLOSED || !onlyComponent(u)) ok = false;
                    else CLOSED = 1;
                }
            }
        }
        if (ok) {
            if (c < 12) Hcur[c] = rt;
            Vcur[c] = (r < 12) ? dn : 0;
            if (c == 12) {
                int saveHcur[12], saveVcur[13];
                int saveHprev[12], saveVprev[13];
                memcpy(saveHcur, Hcur, sizeof(Hcur));
                memcpy(saveVcur, Vcur, sizeof(Vcur));
                memcpy(saveHprev, Hprev, sizeof(Hprev));
                memcpy(saveVprev, Vprev, sizeof(Vprev));
                memcpy(Hprev, Hcur, sizeof(Hcur));
                memcpy(Vprev, Vcur, sizeof(Vcur));
                memset(Hcur, 0, sizeof(Hcur));
                memset(Vcur, 0, sizeof(Vcur));
                rec(r+1, 0);
                memcpy(Hprev, saveHprev, sizeof(Hprev));
                memcpy(Vprev, saveVprev, sizeof(Vprev));
                memcpy(Hcur, saveHcur, sizeof(Hcur));
                memcpy(Vcur, saveVcur, sizeof(Vcur));
            } else {
                rec(r, c+1);
            }
        }
        if (nchV) unsetEdge(dn, chV, nchV);
        if (nchH) unsetEdge(rt, chH, nchH);
        if (incH) { int u = r*13+c, v=u+1; deg_[u]--; deg_[v]--; }
        if (incV) { int u = r*13+c, v=(r+1)*13+c; deg_[u]--; deg_[v]--; }
        CLOSED = oldclosed;
        rollback(mark);
        if (COUNT >= 6 || TIMED_OUT) return;
    }
}

static void fail() { printf("POINTS 0\n"); exit(0); }

int main(int argc, char** argv) {
    if (argc < 3) fail();
    ifstream in(argv[1], ios::binary);
    if (!in) fail();
    int mode;
    if (!(in >> mode)) fail();
    bool allowed[256] = {false};
    if (mode == 0) { allowed['0']=allowed['1']=allowed['2']=allowed['3']=true; }
    else { allowed['1']=allowed['2']=allowed['3']=true; }
    for (int r = 0; r < 12; r++)
        for (int c = 0; c < 12; c++)
            CLUE[r][c] = (TEMPLATE_[r][c] == '?');
    ifstream out(argv[2], ios::binary);
    if (!out) fail();
    string data;
    data.resize(2000001);
    out.read(&data[0], 2000001);
    streamsize got = out.gcount();
    if (got > 2000000) fail();
    data.resize((size_t)got);
    vector<string> lines;
    {
        string cur;
        for (char ch : data) {
            if (ch == '\n') {
                if (!cur.empty() && cur.back() == '\r') cur.pop_back();
                lines.push_back(cur); cur.clear();
            } else {
                cur.push_back(ch);
            }
        }
        if (!cur.empty()) {
            if (cur.back() == '\r') cur.pop_back();
            lines.push_back(cur);
        }
    }
    if ((int)lines.size() < 12) fail();
    for (size_t i = 12; i < lines.size(); i++) {
        bool nonempty = false;
        for (char ch : lines[i]) if (ch != ' ' && ch != '\t') nonempty = true;
        if (nonempty) fail();
    }
    int ones = 0;
    for (int r = 0; r < 12; r++) {
        if ((int)lines[r].size() != 12) fail();
        for (int c = 0; c < 12; c++) {
            char ch = lines[r][c];
            if (CLUE[r][c]) {
                if (!allowed[(unsigned char)ch]) fail();
                GRID[r][c] = ch - '0';
                if (ch == '1') ones++;
            } else {
                if (ch != ' ') fail();
            }
        }
    }
    for (int i = 0; i < 169; i++) { parent_[i] = i; rnk[i] = 0; deg_[i] = 0; }
    histSz = 0; COUNT = 0; CLOSED = 0; NODES = 0; TIMED_OUT = false;
    memset(Hprev,0,sizeof(Hprev)); memset(Hcur,0,sizeof(Hcur));
    memset(Vprev,0,sizeof(Vprev)); memset(Vcur,0,sizeof(Vcur));
    memset(sel,0,sizeof(sel)); memset(tot,0,sizeof(tot));
    DEADLINE = chrono::steady_clock::now() + chrono::milliseconds(8500);
    rec(0, 0);
    if (TIMED_OUT) fail();
    int c = COUNT;
    double u = ones / 56.0;
    double P = 0.0;
    if (c <= 0) P = 0.0;
    else if (c >= 6) P = 1.0 + 9.0*u;
    else if (c == 5) P = 10.0 + 10.0*u;
    else if (c == 4) P = 20.0 + 10.0*u;
    else if (c == 3) P = 30.0 + 10.0*u;
    else if (c == 2) P = 40.0 + 10.0*u;
    else {
        double E = 56.0 * (1.0 - u);
        double a = 44.8;
        double L = 50.0 + 50.0*u;
        if (E == 0.0) P = 100.0;
        else if (L <= 60.0) P = L;
        else P = min(100.0, 60.0 + log(a / E));
    }
    if (P < 0) P = 0; if (P > 100) P = 100;
    printf("POINTS %.10f\n", P);
    return 0;
}
