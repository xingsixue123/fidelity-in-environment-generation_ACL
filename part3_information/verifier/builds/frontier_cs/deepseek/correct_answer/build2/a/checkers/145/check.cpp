#include <bits/stdc++.h>
using namespace std;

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

struct Key {
    uint64_t lo = 0, hi = 0;
    bool operator==(const Key &o) const { return lo == o.lo && hi == o.hi; }
};

struct KeyHash {
    size_t operator()(const Key &k) const {
        uint64_t x = k.lo ^ (k.hi + 0x9e3779b97f4a7c15ULL + (k.lo << 6) + (k.lo >> 2));
        x ^= x >> 33; x *= 0xff51afd7ed558ccdULL; x ^= x >> 33;
        x *= 0xc4ceb9fe1a85ec53ULL; x ^= x >> 33;
        return (size_t)x;
    }
};

struct Decoded {
    array<int,13> lab;
    int left, prevH, newH, done;
};

static Key encode(const array<int,13> &lab, int left, int prevH, int newH, int done) {
    Key k;
    uint64_t lo = 0;
    for (int i = 0; i < 13; ++i) lo |= (uint64_t)(lab[i] & 15) << (4 * i);
    lo |= (uint64_t)(left & 15) << 52;
    lo |= (uint64_t)(prevH & 0xFF) << 56;
    uint64_t hi = (uint64_t)((prevH >> 8) & 0xF);
    hi |= (uint64_t)(newH & 0xFFF) << 4;
    hi |= (uint64_t)(done & 1) << 16;
    k.lo = lo; k.hi = hi;
    return k;
}

static Decoded decode(const Key &k) {
    Decoded d{};
    for (int i = 0; i < 13; ++i) d.lab[i] = (int)((k.lo >> (4 * i)) & 15);
    d.left = (int)((k.lo >> 52) & 15);
    d.prevH = (int)(((k.lo >> 56) & 0xFF) | ((k.hi & 0xF) << 8));
    d.newH = (int)((k.hi >> 4) & 0xFFF);
    d.done = (int)((k.hi >> 16) & 1);
    return d;
}

static void canonicalize(array<int,13> &lab, int &left) {
    int mp[16]; fill(begin(mp), end(mp), -1);
    int nxt = 0;
    for (int &x : lab) {
        if (x) {
            if (mp[x] == -1) mp[x] = ++nxt;
            x = mp[x];
        }
    }
    if (left) {
        if (mp[left] == -1) mp[left] = ++nxt;
        left = mp[left];
    }
}

static int search_solutions(const int clue[12][12]) {
    const int W = 13, H = 13;
    auto hid = [](int r, int c) { return r * 12 + c; };
    auto vid = [](int r, int c) { return 156 + r * 13 + c; };
    const int E = 312;
    vector<vector<int>> vEdge(169), cellEdges;
    vector<array<int,2>> eVert(E);
    vector<vector<int>> eCells(E);
    for (int r = 0; r < H; ++r) for (int c = 0; c < W; ++c) {
        int vi = r * 13 + c;
        if (c < 12) vEdge[vi].push_back(hid(r, c));
        if (c > 0) vEdge[vi].push_back(hid(r, c - 1));
        if (r < 12) vEdge[vi].push_back(vid(r, c));
        if (r > 0) vEdge[vi].push_back(vid(r - 1, c));
    }
    for (int r = 0; r < 12; ++r) for (int c = 0; c < 12; ++c) {
        int e0 = hid(r, c), e1 = hid(r + 1, c), e2 = vid(r, c), e3 = vid(r, c + 1);
        eVert[e0] = {r * 13 + c, r * 13 + c + 1};
        eVert[e2] = {r * 13 + c, (r + 1) * 13 + c};
        if (clue[r][c] >= 0) {
            int ci = (int)cellEdges.size();
            cellEdges.push_back({e0, e1, e2, e3});
            eCells[e0].push_back(ci); eCells[e1].push_back(ci);
            eCells[e2].push_back(ci); eCells[e3].push_back(ci);
        }
    }
    // Boundary edges need endpoints too.
    for (int c = 0; c < 12; ++c) {
        eVert[hid(12, c)] = {12 * 13 + c, 12 * 13 + c + 1};
    }
    for (int r = 0; r < 12; ++r) {
        eVert[vid(r, 12)] = {r * 13 + 12, (r + 1) * 13 + 12};
    }
    vector<int8_t> state(E, 0);
    vector<int> trail;
    vector<int> que;
    vector<char> inq(169 + (int)cellEdges.size(), 0);
    auto enqueue = [&](int cid) {
        if (!inq[cid]) { inq[cid] = 1; que.push_back(cid); }
    };
    auto set_edge = [&](int e, int val) -> bool {
        if (state[e] == val) return true;
        if (state[e] == -val) return false;
        state[e] = (int8_t)val;
        trail.push_back(e);
        const auto &vv = eVert[e];
        enqueue(vv[0]); enqueue(vv[1]);
        for (int ci : eCells[e]) enqueue(169 + ci);
        return true;
    };
    vector<int> cellVal;
    for (int r = 0; r < 12; ++r) for (int c = 0; c < 12; ++c)
        if (clue[r][c] >= 0) cellVal.push_back(clue[r][c]);
    auto propagate2 = [&]() -> bool {
        while (!que.empty()) {
            int cid = que.back(); que.pop_back(); inq[cid] = 0;
            if (cid < 169) {
                int s = 0, u = 0, last = -1;
                for (int e : vEdge[cid]) {
                    if (state[e] == 1) ++s;
                    else if (state[e] == 0) { ++u; last = e; }
                }
                if (s > 2) return false;
                if (s == 2) {
                    for (int e : vEdge[cid]) if (state[e] == 0) if (!set_edge(e, -1)) return false;
                } else if (s == 1) {
                    if (u == 0) return false;
                    if (u == 1) if (!set_edge(last, 1)) return false;
                } else if (u < 2) {
                    for (int e : vEdge[cid]) if (state[e] == 0) if (!set_edge(e, -1)) return false;
                }
            } else {
                int ci = cid - 169;
                int d = cellVal[ci];
                int s = 0, u = 0;
                for (int e : cellEdges[ci]) {
                    if (state[e] == 1) ++s;
                    else if (state[e] == 0) ++u;
                }
                if (s > d || s + u < d) return false;
                int rem = d - s;
                if (rem == 0) {
                    for (int e : cellEdges[ci]) if (state[e] == 0) if (!set_edge(e, -1)) return false;
                } else if (rem == u) {
                    for (int e : cellEdges[ci]) if (state[e] == 0) if (!set_edge(e, 1)) return false;
                }
            }
        }
        return true;
    };
    long long nodes = 0;
    int found = 0;
    bool aborted = false;
    const long long NODE_LIMIT = 400000;
    vector<int> par(169), vc(169), ec(169);
    function<void()> dfs = [&]() {
        if (aborted || found >= 6) return;
        ++nodes;
        if (nodes > NODE_LIMIT) { aborted = true; return; }
        if (!propagate2()) return;

        for (int i = 0; i < 169; ++i) { par[i] = i; vc[i] = 1; ec[i] = 0; }
        function<int(int)> findr = [&](int x) { while (par[x] != x) { par[x] = par[par[x]]; x = par[x]; } return x; };
        int totalSelected = 0;
        for (int e = 0; e < E; ++e) if (state[e] == 1) {
            ++totalSelected;
            int a = eVert[e][0], b = eVert[e][1];
            a = findr(a); b = findr(b);
            if (a != b) {
                if (vc[a] < vc[b]) swap(a, b);
                par[b] = a; vc[a] += vc[b];
            }
        }
        for (int e = 0; e < E; ++e) if (state[e] == 1) {
            int a = findr(eVert[e][0]);
            ++ec[a];
        }
        int cyclicRoot = -1, cyclicCount = 0;
        for (int i = 0; i < 169; ++i) if (par[i] == i && ec[i] > 0) {
            if (ec[i] > vc[i] - 1) { ++cyclicCount; cyclicRoot = i; }
        }
        if (cyclicCount > 0) {
            if (cyclicCount > 1) return;
            int outside = totalSelected - ec[cyclicRoot];
            if (outside != 0) return;
            for (int e = 0; e < E; ++e) if (state[e] == 0) if (!set_edge(e, -1)) return;
            if (!propagate2()) return;
            ++found;
            return;
        }
        int chosen = -1;
        // Choose an unknown edge from a tight constraint when possible.
        int bestU = 100;
        for (int v = 0; v < 169 && chosen < 0; ++v) {
            int s = 0, u = 0, last = -1;
            for (int e : vEdge[v]) {
                if (state[e] == 1) ++s;
                else if (state[e] == 0) { ++u; last = e; }
            }
            if (u > 0 && u < bestU && s + u >= 2) { bestU = u; chosen = last; }
        }
        for (int ci = 0; ci < (int)cellEdges.size() && (chosen < 0 || bestU > 1); ++ci) {
            int d = cellVal[ci], s = 0, u = 0, last = -1;
            for (int e : cellEdges[ci]) {
                if (state[e] == 1) ++s;
                else if (state[e] == 0) { ++u; last = e; }
            }
            int rem = d - s;
            if (u > 0 && rem > 0 && rem < u && u < bestU) { bestU = u; chosen = last; }
        }
        if (chosen < 0) {
            for (int e = 0; e < E; ++e) if (state[e] == 0) { chosen = e; break; }
        }
        if (chosen < 0) return;
        for (int val : {1, -1}) {
            size_t mark = trail.size();
            if (set_edge(chosen, val)) dfs();
            que.clear();
            fill(inq.begin(), inq.end(), 0);
            while (trail.size() > mark) { state[trail.back()] = 0; trail.pop_back(); }
            if (aborted || found >= 6) return;
        }
    };
    // q counts constraints; initialize.
    for (int v = 0; v < 169; ++v) enqueue(v);
    for (int ci = 0; ci < (int)cellEdges.size(); ++ci) enqueue(169 + ci);
    dfs();
    if (aborted) return -1;
    return min(6, found);
}

static int count_solutions(const int clue[12][12]) {
    unordered_map<Key, unsigned char, KeyHash> cur, nxt;
    cur.max_load_factor(0.7f);
    nxt.max_load_factor(0.7f);
    cur.reserve(4096);
    array<int,13> zero{}; zero.fill(0);
    int zleft = 0, zprev = 0, znew = 0, zdone = 0;
    cur[encode(zero, zleft, zprev, znew, zdone)] = 1;
    int closed_count = 0;
    int lastPositive = -1;
    for (int rr = 0; rr < 12; ++rr) for (int cc = 0; cc < 12; ++cc)
        if (clue[rr][cc] > 0) lastPositive = max(lastPositive, (rr + 1) * 13 + cc);

    for (int r = 0; r < 13; ++r) {
        for (int c = 0; c < 13; ++c) {
            nxt.clear();
            nxt.reserve(cur.size() * 5 + 16);
            for (const auto &it : cur) {
                Decoded d = decode(it.first);
                unsigned char ways = it.second;
                int U = d.lab[c];
                int L = d.left;
                int maxR = (c == 12 ? 0 : 1);
                int maxD = (r == 12 ? 0 : 1);
                for (int R = 0; R <= maxR; ++R) {
                    for (int D = 0; D <= maxD; ++D) {
                        int deg = (U != 0) + (L != 0) + R + D;
                        if (deg != 0 && deg != 2) continue;
                        array<int,13> lab = d.lab;
                        int left = d.left;
                        int done = 0;
                        int oldRight = (c + 1 < 13 ? d.lab[c + 1] : 0);
                        bool ok = true;
                        if (deg == 0) {
                            lab[c] = 0;
                            left = 0;
                        } else {
                            if (U && L) {
                                if (R || D) { ok = false; }
                                else if (U == L) {
                                    lab[c] = 0; left = 0;
                                    for (int i = 0; i < 13; ++i) if (i != c && lab[i]) ok = false;
                                    if (ok) {
                                        int idx = r * 13 + c;
                                        if (idx >= lastPositive) {
                                            bool curOk = true;
                                            if (r >= 1 && c < 12 && clue[r - 1][c] >= 0) {
                                                int top = (d.prevH >> c) & 1;
                                                int val = top + 0 + (U != 0) + (oldRight != 0);
                                                if (val != clue[r - 1][c]) curOk = false;
                                            }
                                            if (curOk) {
                                                closed_count += ways;
                                                if (closed_count >= 6) return 6;
                                            }
                                        }
                                    }
                                    continue;
                                } else {
                                    lab[c] = 0; left = 0;
                                    for (int &x : lab) if (x == L) x = U;
                                }
                            } else if (U && R) {
                                if (L || D) ok = false;
                                else { lab[c] = 0; left = U; }
                            } else if (U && D) {
                                if (L || R) ok = false;
                                else { lab[c] = U; left = 0; }
                            } else if (L && R) {
                                if (U || D) ok = false;
                                else { lab[c] = 0; left = L; }
                            } else if (L && D) {
                                if (U || R) ok = false;
                                else { lab[c] = L; left = 0; }
                            } else if (R && D) {
                                if (U || L) ok = false;
                                else { lab[c] = 15; left = 15; }
                            } else {
                                ok = false;
                            }
                        }
                        if (!ok) continue;

                        if (r >= 1 && c < 12 && clue[r - 1][c] >= 0) {
                            int top = (d.prevH >> c) & 1;
                            int lv = (U != 0);
                            int rv = (oldRight != 0);
                            if (top + R + lv + rv != clue[r - 1][c]) continue;
                        }

                        canonicalize(lab, left);
                        int newH = d.newH;
                        if (c < 12 && R) newH |= (1 << c);
                        Key nk = encode(lab, left, d.prevH, newH, done);
                        unsigned char old = nxt[nk];
                        int sum = (int)old + (int)ways;
                        if (sum > 6) sum = 6;
                        nxt[nk] = (unsigned char)sum;
                    }
                }
            }
            cur.swap(nxt);
            if (cur.empty()) return min(6, closed_count);
        }

        if (r == 12) break;

        unordered_map<Key, unsigned char, KeyHash> nextRow;
        nextRow.max_load_factor(0.7f);
        nextRow.reserve(cur.size() + 16);
        for (const auto &it : cur) {
            Decoded d = decode(it.first);
            bool labelsZero = (d.left == 0);
            for (int i = 0; i < 13; ++i) if (d.lab[i]) labelsZero = false;
            (void)labelsZero;
            Key nk = encode(d.lab, 0, d.newH, 0, 0);
            unsigned char old = nextRow[nk];
            int sum = (int)old + (int)it.second;
            if (sum > 6) sum = 6;
            nextRow[nk] = (unsigned char)sum;
        }
        cur.swap(nextRow);
        if (cur.empty()) return min(6, closed_count);
    }

    return min(6, closed_count);
}

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 1000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);
    int task;
    if (!(fin >> task) || (task != 0 && task != 1)) { cout << "POINTS 0\n"; return 0; }

    vector<string> out;
    string line;
    while (getline(fout, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        out.push_back(line);
    }
    if ((int)out.size() != 12) { cout << "POINTS 0\n"; return 0; }
    int clue[12][12];
    for (int i = 0; i < 12; ++i) for (int j = 0; j < 12; ++j) clue[i][j] = -1;
    int ones = 0, clueCells = 0;
    for (int r = 0; r < 12; ++r) {
        if ((int)out[r].size() != 12) { cout << "POINTS 0\n"; return 0; }
        for (int c = 0; c < 12; ++c) {
            char ch = out[r][c];
            if (TEMPLATE[r][c] == ' ') {
                if (ch != ' ') { cout << "POINTS 0\n"; return 0; }
            } else {
                if (ch < '0' || ch > '3') { cout << "POINTS 0\n"; return 0; }
                if (task == 1 && ch == '0') { cout << "POINTS 0\n"; return 0; }
                clue[r][c] = ch - '0';
                ++clueCells;
                if (ch == '1') ++ones;
            }
        }
    }
    if (clueCells != 56) { cout << "POINTS 0\n"; return 0; }

    int c = search_solutions(clue);
    if (c < 0) c = count_solutions(clue);
    if (c > 6) c = 6;
    if (c == 0) { cout << "POINTS 0\n"; return 0; }
    double u = (double)ones / 56.0;
    double ans;
    if (c >= 6) ans = 1.0 + 9.0 * u;
    else if (c == 5) ans = 10.0 + 10.0 * u;
    else if (c == 4) ans = 20.0 + 10.0 * u;
    else if (c == 3) ans = 30.0 + 10.0 * u;
    else if (c == 2) ans = 40.0 + 10.0 * u;
    else {
        double L = 50.0 + 50.0 * u;
        double E = 56.0 * (1.0 - u);
        if (E == 0.0) ans = 100.0;
        else if (L <= 60.0) ans = L;
        else {
            double r = 44.8 / E;
            ans = min(100.0, 60.0 + log(r));
        }
    }
    ans = max(0.0, min(100.0, ans));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << ans << "\n";
    return 0;
}
