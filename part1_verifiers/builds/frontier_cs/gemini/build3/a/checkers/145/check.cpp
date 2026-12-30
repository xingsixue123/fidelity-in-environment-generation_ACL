#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace {

void finish(double pts) {
    if (!std::isfinite(pts) || pts <= 0.0) {
        std::printf("POINTS 0\n");
    } else if (pts >= 100.0) {
        std::printf("POINTS 100\n");
    } else {
        std::printf("POINTS %.10f\n", pts);
    }
    std::exit(0);
}

static const char* kTemplate[12] = {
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

// CDCL SAT-Modulo-Planar-Connectivity solver for exact H x W Slitherlink loop counting (capped at limit).
// By the Jordan Curve Theorem on planar grids, a single non-empty simple closed loop on the (H+1)x(W+1) grid
// is in exact bijection with a {0 (OUT), 1 (IN)} coloring of the H x W cells such that:
//   1. At least one cell is 1 (non-empty).
//   2. No 2x2 block of cells is a checkerboard 10/01 or 01/10 (every vertex has degree 0 or 2).
//   3. All 1-cells form a single 4-connected component.
//   4. All 0-cells reach the exterior border via 4-connected 0-cells (no enclosed holes).
//   5. Every clue cell (r, c) with digit d has exactly d 4-neighbors (exterior = 0) of opposite color.
struct SlitherlinkCDCL {
    int H, W, N;
    int num_vars = 0;

    struct Clause {
        std::vector<int> lits;
        bool learnt = false;
    };
    std::vector<Clause> clauses;
    std::vector<std::vector<int>> watches;

    std::vector<int8_t> val;
    std::vector<int> level;
    std::vector<int> reason;
    std::vector<int> trail;
    std::vector<int> trail_lim;
    int qhead = 0;

    std::vector<double> activity;
    double var_inc = 1.0;
    double var_decay = 0.95;
    std::vector<int8_t> saved_phase;

    std::vector<uint8_t> seen;
    std::vector<int> learnt_buf;

    std::vector<std::array<int, 4>> nbr;
    std::vector<uint8_t> is_border;

    bool unsat_init = false;
    int conflicts = 0;

    static inline int mkLit(int v, bool neg = false) { return (v << 1) | (neg ? 1 : 0); }
    static inline int varOf(int l) { return l >> 1; }
    static inline bool signOf(int l) { return (l & 1) != 0; }
    static inline int negLit(int l) { return l ^ 1; }

    inline int8_t litVal(int l) const {
        int8_t v = val[l >> 1];
        if (v == -1) return -1;
        return static_cast<int8_t>(v ^ (l & 1));
    }

    int add_clause_init(std::vector<int> lits) {
        std::sort(lits.begin(), lits.end());
        lits.erase(std::unique(lits.begin(), lits.end()), lits.end());
        for (size_t i = 0; i + 1 < lits.size(); ++i) {
            if ((lits[i] ^ 1) == lits[i + 1]) return -1;
        }
        std::vector<int> clean;
        for (int l : lits) {
            int8_t lv = litVal(l);
            if (lv == 1) return -1;
            if (lv == -1) clean.push_back(l);
        }
        if (clean.empty()) {
            unsat_init = true;
            return -1;
        }
        if (clean.size() == 1) {
            enqueue(clean[0], -1);
            return -1;
        }
        int cid = static_cast<int>(clauses.size());
        clauses.push_back({std::move(clean), false});
        watches[negLit(clauses[cid].lits[0])].push_back(cid);
        watches[negLit(clauses[cid].lits[1])].push_back(cid);
        return cid;
    }

    int add_learnt_clause(std::vector<int> lits, bool permanent = false) {
        if (lits.empty()) {
            unsat_init = true;
            return -1;
        }
        if (lits.size() == 1) {
            backtrack(0);
            if (litVal(lits[0]) == 0) {
                unsat_init = true;
                return -1;
            }
            if (litVal(lits[0]) == -1) enqueue(lits[0], -1);
            return -1;
        }
        int cid = static_cast<int>(clauses.size());
        clauses.push_back({std::move(lits), !permanent});
        watches[negLit(clauses[cid].lits[0])].push_back(cid);
        watches[negLit(clauses[cid].lits[1])].push_back(cid);
        return cid;
    }

    void enqueue(int l, int r_cid) {
        int v = varOf(l);
        val[v] = signOf(l) ? 0 : 1;
        saved_phase[v] = val[v];
        level[v] = static_cast<int>(trail_lim.size());
        reason[v] = r_cid;
        trail.push_back(l);
    }

    void backtrack(int target_lvl) {
        if (static_cast<int>(trail_lim.size()) <= target_lvl) return;
        int stop = trail_lim[target_lvl];
        for (int i = static_cast<int>(trail.size()) - 1; i >= stop; --i) {
            int v = varOf(trail[i]);
            val[v] = -1;
            reason[v] = -1;
        }
        trail.resize(stop);
        trail_lim.resize(target_lvl);
        qhead = stop;
    }

    void bump_var(int v) {
        activity[v] += var_inc;
        if (activity[v] > 1e100) {
            for (double& a : activity) a *= 1e-100;
            var_inc *= 1e-100;
        }
    }

    int bcp() {
        while (qhead < static_cast<int>(trail.size())) {
            int p = trail[qhead++];
            auto& ws = watches[p];
            size_t i = 0, j = 0;
            while (i < ws.size()) {
                int cid = ws[i++];
                auto& lits = clauses[cid].lits;
                int false_lit = negLit(p);
                if (lits[0] == false_lit) std::swap(lits[0], lits[1]);
                if (litVal(lits[0]) == 1) {
                    ws[j++] = cid;
                    continue;
                }
                bool found = false;
                for (size_t k = 2; k < lits.size(); ++k) {
                    if (litVal(lits[k]) != 0) {
                        std::swap(lits[1], lits[k]);
                        watches[negLit(lits[1])].push_back(cid);
                        found = true;
                        break;
                    }
                }
                if (found) continue;
                ws[j++] = cid;
                if (litVal(lits[0]) == 0) {
                    while (i < ws.size()) ws[j++] = ws[i++];
                    ws.resize(j);
                    qhead = static_cast<int>(trail.size());
                    return cid;
                } else {
                    enqueue(lits[0], cid);
                }
            }
            ws.resize(j);
        }
        return -1;
    }

    int check_connectivity_theory() {
        // 1. OUT-connectivity from exterior border through val != 1 cells.
        uint8_t reach0[144];
        std::memset(reach0, 0, static_cast<size_t>(N));
        int q[144];
        int qh = 0, qt = 0;
        for (int c = 0; c < N; ++c) {
            if (is_border[c] && val[c] != 1) {
                reach0[c] = 1;
                q[qt++] = c;
            }
        }
        while (qh < qt) {
            int u = q[qh++];
            for (int d = 0; d < 4; ++d) {
                int w = nbr[u][d];
                if (w >= 0 && !reach0[w] && val[w] != 1) {
                    reach0[w] = 1;
                    q[qt++] = w;
                }
            }
        }

        uint8_t vis_hole[144];
        std::memset(vis_hole, 0, static_cast<size_t>(N));
        for (int c = 0; c < N; ++c) {
            if (reach0[c] || vis_hole[c] || val[c] == 1) continue;
            int sh = 0, st = 0;
            int sq[144];
            vis_hole[c] = 1;
            sq[st++] = c;
            std::vector<int> bnd;
            uint8_t in_bnd[144];
            std::memset(in_bnd, 0, static_cast<size_t>(N));
            int false_cell = (val[c] == 0) ? c : -1;
            while (sh < st) {
                int u = sq[sh++];
                if (val[u] == 0 && false_cell == -1) false_cell = u;
                for (int d = 0; d < 4; ++d) {
                    int w = nbr[u][d];
                    if (w < 0) continue;
                    if (val[w] == 1) {
                        if (!in_bnd[w]) {
                            in_bnd[w] = 1;
                            bnd.push_back(w);
                        }
                    } else if (!vis_hole[w]) {
                        vis_hole[w] = 1;
                        sq[st++] = w;
                    }
                }
            }
            if (false_cell != -1) {
                std::vector<int> cl;
                cl.reserve(1 + bnd.size());
                cl.push_back(mkLit(false_cell, false));
                for (int b : bnd) cl.push_back(mkLit(b, true));
                std::sort(cl.begin(), cl.end(), [&](int a, int b) {
                    return level[varOf(a)] > level[varOf(b)];
                });
                return add_learnt_clause(std::move(cl), false);
            } else {
                for (int idx = 0; idx < st; ++idx) {
                    int u = sq[idx];
                    if (val[u] == -1) {
                        std::vector<int> cl;
                        cl.reserve(1 + bnd.size());
                        cl.push_back(mkLit(u, false));
                        for (int b : bnd) cl.push_back(mkLit(b, true));
                        if (cl.size() == 1) {
                            enqueue(cl[0], -1);
                        } else {
                            int best_i = 1;
                            for (size_t k = 2; k < cl.size(); ++k) {
                                if (level[varOf(cl[k])] > level[varOf(cl[best_i])]) best_i = static_cast<int>(k);
                            }
                            std::swap(cl[1], cl[best_i]);
                            int cid = add_learnt_clause(std::move(cl), false);
                            enqueue(clauses[cid].lits[0], cid);
                        }
                    }
                }
                return -1;
            }
        }

        // 2. IN-connectivity through val != 0 cells.
        int first1 = -1;
        for (int c = 0; c < N; ++c) {
            if (val[c] == 1) {
                first1 = c;
                break;
            }
        }
        if (first1 != -1) {
            uint8_t reach1[144];
            std::memset(reach1, 0, static_cast<size_t>(N));
            qh = 0;
            qt = 0;
            reach1[first1] = 1;
            q[qt++] = first1;
            std::vector<int> bnd1;
            uint8_t in_bnd1[144];
            std::memset(in_bnd1, 0, static_cast<size_t>(N));
            while (qh < qt) {
                int u = q[qh++];
                for (int d = 0; d < 4; ++d) {
                    int w = nbr[u][d];
                    if (w < 0) continue;
                    if (val[w] == 0) {
                        if (!in_bnd1[w]) {
                            in_bnd1[w] = 1;
                            bnd1.push_back(w);
                        }
                    } else if (!reach1[w]) {
                        reach1[w] = 1;
                        q[qt++] = w;
                    }
                }
            }
            int other1 = -1;
            for (int c = 0; c < N; ++c) {
                if (val[c] == 1 && !reach1[c]) {
                    other1 = c;
                    break;
                }
            }
            if (other1 != -1) {
                uint8_t reach2[144];
                std::memset(reach2, 0, static_cast<size_t>(N));
                int qh2 = 0, qt2 = 0;
                reach2[other1] = 1;
                q[qt2++] = other1;
                std::vector<int> bnd2;
                uint8_t in_bnd2[144];
                std::memset(in_bnd2, 0, static_cast<size_t>(N));
                while (qh2 < qt2) {
                    int u = q[qh2++];
                    for (int d = 0; d < 4; ++d) {
                        int w = nbr[u][d];
                        if (w < 0) continue;
                        if (val[w] == 0) {
                            if (!in_bnd2[w]) {
                                in_bnd2[w] = 1;
                                bnd2.push_back(w);
                            }
                        } else if (!reach2[w]) {
                            reach2[w] = 1;
                            q[qt2++] = w;
                        }
                    }
                }
                const std::vector<int>& bnd = (bnd1.size() <= bnd2.size()) ? bnd1 : bnd2;
                std::vector<int> cl;
                cl.reserve(2 + bnd.size());
                cl.push_back(mkLit(first1, true));
                cl.push_back(mkLit(other1, true));
                for (int b : bnd) cl.push_back(mkLit(b, false));
                std::sort(cl.begin(), cl.end(), [&](int a, int b) {
                    return level[varOf(a)] > level[varOf(b)];
                });
                return add_learnt_clause(std::move(cl), false);
            } else {
                for (int c = 0; c < N; ++c) {
                    if (val[c] == -1 && !reach1[c]) {
                        std::vector<int> cl;
                        cl.reserve(2 + bnd1.size());
                        cl.push_back(mkLit(c, true));
                        cl.push_back(mkLit(first1, true));
                        for (int b : bnd1) cl.push_back(mkLit(b, false));
                        int best_i = 1;
                        for (size_t k = 2; k < cl.size(); ++k) {
                            if (level[varOf(cl[k])] > level[varOf(cl[best_i])]) best_i = static_cast<int>(k);
                        }
                        std::swap(cl[1], cl[best_i]);
                        int cid = add_learnt_clause(std::move(cl), false);
                        enqueue(clauses[cid].lits[0], cid);
                    }
                }
            }
        }
        return -1;
    }

    int propagate_all() {
        while (true) {
            int conf = bcp();
            if (conf >= 0) return conf;
            int prev_trail = static_cast<int>(trail.size());
            conf = check_connectivity_theory();
            if (conf >= 0) return conf;
            if (static_cast<int>(trail.size()) == prev_trail) return -1;
        }
    }

    bool analyze(int conf_cid, std::vector<int>& out_learnt, int& out_btlevel) {
        out_learnt.clear();
        out_learnt.push_back(-1);
        int cur_lvl = static_cast<int>(trail_lim.size());
        int pathC = 0;
        int p = -1;
        int idx = static_cast<int>(trail.size()) - 1;
        int cid = conf_cid;

        do {
            const auto& cl = clauses[cid].lits;
            size_t start = (p == -1) ? 0 : 1;
            for (size_t i = start; i < cl.size(); ++i) {
                int l = cl[i];
                int v = varOf(l);
                if (!seen[v] && level[v] > 0) {
                    seen[v] = 1;
                    bump_var(v);
                    if (level[v] >= cur_lvl) {
                        pathC++;
                    } else {
                        out_learnt.push_back(l);
                    }
                }
            }
            if (pathC == 0) {
                for (size_t i = 1; i < out_learnt.size(); ++i) seen[varOf(out_learnt[i])] = 0;
                return false;  // Conflict entirely below current level -> UNSAT
            }
            while (idx >= 0 && !seen[varOf(trail[idx])]) idx--;
            if (idx < 0) {
                for (size_t i = 1; i < out_learnt.size(); ++i) seen[varOf(out_learnt[i])] = 0;
                return false;
            }
            p = trail[idx--];
            cid = reason[varOf(p)];
            seen[varOf(p)] = 0;
            pathC--;
        } while (pathC > 0);

        out_learnt[0] = negLit(p);
        for (size_t i = 1; i < out_learnt.size(); ++i) seen[varOf(out_learnt[i])] = 0;

        if (out_learnt.size() == 1) {
            out_btlevel = 0;
        } else {
            int max_i = 1;
            for (size_t i = 2; i < out_learnt.size(); ++i) {
                if (level[varOf(out_learnt[i])] > level[varOf(out_learnt[max_i])]) max_i = static_cast<int>(i);
            }
            std::swap(out_learnt[1], out_learnt[max_i]);
            out_btlevel = level[varOf(out_learnt[1])];
        }
        return true;
    }

    SlitherlinkCDCL(int h, int w, const std::vector<int>& clues) : H(h), W(w), N(h * w) {
        nbr.resize(N);
        is_border.assign(N, 0);
        for (int r = 0; r < H; ++r) {
            for (int c = 0; c < W; ++c) {
                int id = r * W + c;
                nbr[id] = {
                    (r > 0) ? (r - 1) * W + c : -1,
                    (r + 1 < H) ? (r + 1) * W + c : -1,
                    (c > 0) ? r * W + (c - 1) : -1,
                    (c + 1 < W) ? r * W + (c + 1) : -1
                };
                if (r == 0 || r == H - 1 || c == 0 || c == W - 1) is_border[id] = 1;
            }
        }

        std::map<std::pair<int, int>, int> edge_var;
        num_vars = N;
        auto get_edge_lit = [&](int c, int nb) -> int {
            if (nb < 0) return mkLit(c, false);
            int a = std::min(c, nb), b = std::max(c, nb);
            auto it = edge_var.find({a, b});
            if (it == edge_var.end()) {
                int ev = num_vars++;
                edge_var[{a, b}] = ev;
                return mkLit(ev, false);
            }
            return mkLit(it->second, false);
        };

        std::vector<std::array<int, 4>> clue_elits;
        std::vector<int> clue_ds;
        for (int c = 0; c < N; ++c) {
            if (clues[c] >= 0) {
                std::array<int, 4> el;
                for (int d = 0; d < 4; ++d) el[d] = get_edge_lit(c, nbr[c][d]);
                clue_elits.push_back(el);
                clue_ds.push_back(clues[c]);
            }
        }

        watches.resize(2 * num_vars);
        val.assign(num_vars, -1);
        level.assign(num_vars, 0);
        reason.assign(num_vars, -1);
        activity.assign(num_vars, 0.0);
        saved_phase.assign(num_vars, 0);
        seen.assign(num_vars, 0);

        for (int c = 0; c < N; ++c) {
            if (clues[c] >= 0) activity[c] = 1.0 + 0.2 * clues[c];
        }

        // 1. Non-empty loop: at least one cell is IN (1).
        {
            std::vector<int> all_in;
            all_in.reserve(N);
            for (int c = 0; c < N; ++c) all_in.push_back(mkLit(c, false));
            add_clause_init(std::move(all_in));
        }

        // 2. No 2x2 checkerboard (10/01 or 01/10).
        for (int r = 0; r < H - 1; ++r) {
            for (int c = 0; c < W - 1; ++c) {
                int a = r * W + c, b = r * W + (c + 1);
                int cc = (r + 1) * W + c, d = (r + 1) * W + (c + 1);
                add_clause_init({mkLit(a, true), mkLit(b, false), mkLit(cc, false), mkLit(d, true)});
                add_clause_init({mkLit(a, false), mkLit(b, true), mkLit(cc, true), mkLit(d, false)});
            }
        }

        // 3. Edge-cell XOR definitions: ev <-> (a XOR b).
        for (const auto& kv : edge_var) {
            int a = kv.first.first, b = kv.first.second, ev = kv.second;
            add_clause_init({mkLit(a, false), mkLit(b, false), mkLit(ev, true)});
            add_clause_init({mkLit(a, true), mkLit(b, true), mkLit(ev, true)});
            add_clause_init({mkLit(a, false), mkLit(b, true), mkLit(ev, false)});
            add_clause_init({mkLit(a, true), mkLit(b, false), mkLit(ev, false)});
        }

        // 4. Clue cardinality constraints: sum(el[0..3]) == d.
        for (size_t idx = 0; idx < clue_ds.size(); ++idx) {
            auto el = clue_elits[idx];
            int d = clue_ds[idx];
            for (int mask = 0; mask < 16; ++mask) {
                int pop = __builtin_popcount(mask);
                if (pop == d + 1) {
                    std::vector<int> cl;
                    for (int i = 0; i < 4; ++i) {
                        if ((mask >> i) & 1) cl.push_back(negLit(el[i]));
                    }
                    add_clause_init(std::move(cl));
                }
                if (pop == 5 - d) {
                    std::vector<int> cl;
                    for (int i = 0; i < 4; ++i) {
                        if ((mask >> i) & 1) cl.push_back(el[i]);
                    }
                    add_clause_init(std::move(cl));
                }
            }
        }
    }

    int count_solutions(int limit) {
        if (unsat_init) return 0;
        int sols = 0;
        int next_restart = 100;
        int luby_idx = 1;
        auto luby = [](int i) {
            int k = 1;
            while ((1 << k) - 1 < i) k++;
            while (i != (1 << k) - 1) {
                i -= (1 << (k - 1)) - 1;
                k = 1;
                while ((1 << k) - 1 < i) k++;
            }
            return 1 << (k - 1);
        };

        while (sols < limit) {
            int conf = propagate_all();
            if (conf >= 0) {
                conflicts++;
                if (trail_lim.empty()) break;
                int bt = 0;
                if (!analyze(conf, learnt_buf, bt)) break;
                backtrack(bt);
                if (learnt_buf.size() == 1) {
                    enqueue(learnt_buf[0], -1);
                } else {
                    int cid = add_learnt_clause(learnt_buf, false);
                    enqueue(clauses[cid].lits[0], cid);
                }
                var_inc /= var_decay;
                if (conflicts >= next_restart) {
                    backtrack(0);
                    luby_idx++;
                    next_restart = conflicts + 64 * luby(luby_idx);
                }
            } else {
                int best_v = -1;
                double best_act = -1.0;
                for (int v = 0; v < N; ++v) {
                    if (val[v] == -1 && activity[v] > best_act) {
                        best_act = activity[v];
                        best_v = v;
                    }
                }
                if (best_v == -1) {
                    for (int v = N; v < num_vars; ++v) {
                        if (val[v] == -1 && activity[v] > best_act) {
                            best_act = activity[v];
                            best_v = v;
                        }
                    }
                }
                if (best_v == -1) {
                    sols++;
                    if (sols >= limit) break;
                    std::vector<int> blk;
                    blk.reserve(N);
                    for (int v = 0; v < N; ++v) {
                        blk.push_back(mkLit(v, val[v] == 1));
                    }
                    std::sort(blk.begin(), blk.end(), [&](int a, int b) {
                        return level[varOf(a)] > level[varOf(b)];
                    });
                    int max_l = level[varOf(blk[0])];
                    if (max_l == 0) break;  // All cell vars forced at level 0 -> unique!
                    if (blk.size() >= 2 && level[varOf(blk[1])] == max_l) {
                        backtrack(max_l - 1);
                        add_learnt_clause(std::move(blk), true);
                    } else {
                        int bt = (blk.size() >= 2) ? level[varOf(blk[1])] : 0;
                        backtrack(bt);
                        int cid = add_learnt_clause(std::move(blk), true);
                        if (unsat_init) break;
                        if (cid >= 0) enqueue(clauses[cid].lits[0], cid);
                    }
                } else {
                    trail_lim.push_back(static_cast<int>(trail.size()));
                    enqueue(mkLit(best_v, saved_phase[best_v] == 0), -1);
                }
            }
        }
        return sols;
    }
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    std::ifstream fin(argv[1]);
    if (!fin) finish(0.0);
    int mode = -1;
    if (!(fin >> mode) || (mode != 0 && mode != 1)) finish(0.0);

    FILE* fout = std::fopen(argv[2], "rb");
    if (!fout) finish(0.0);

    std::string raw;
    char buf[4096];
    while (true) {
        size_t got = std::fread(buf, 1, sizeof(buf), fout);
        if (got == 0) break;
        if (raw.size() + got > 4096) {
            std::fclose(fout);
            finish(0.0);
        }
        raw.append(buf, got);
    }
    std::fclose(fout);

    std::vector<std::string> lines;
    size_t pos = 0;
    while (pos < raw.size()) {
        size_t nl = raw.find('\n', pos);
        if (nl == std::string::npos) {
            std::string s = raw.substr(pos);
            if (!s.empty() && s.back() == '\r') s.pop_back();
            lines.push_back(s);
            break;
        }
        std::string s = raw.substr(pos, nl - pos);
        if (!s.empty() && s.back() == '\r') s.pop_back();
        lines.push_back(s);
        pos = nl + 1;
    }

    if (lines.size() != 12) finish(0.0);

    std::vector<int> clues(144, -1);
    int ones_cnt = 0;
    for (int r = 0; r < 12; ++r) {
        if (lines[r].size() != 12) finish(0.0);
        for (int c = 0; c < 12; ++c) {
            char tmpl = kTemplate[r][c];
            char ch = lines[r][c];
            if (tmpl == ' ') {
                if (ch != ' ') finish(0.0);
            } else {
                char min_d = (mode == 0) ? '0' : '1';
                if (ch < min_d || ch > '3') finish(0.0);
                int d = ch - '0';
                clues[r * 12 + c] = d;
                if (d == 1) ones_cnt++;
            }
        }
    }

    SlitherlinkCDCL solver(12, 12, clues);
    int c = solver.count_solutions(6);

    const double u = static_cast<double>(ones_cnt) / 56.0;
    double pts = 0.0;
    if (c == 0) {
        pts = 0.0;
    } else if (c >= 6) {
        pts = 1.0 + 9.0 * u;
    } else if (c == 5) {
        pts = 10.0 + 10.0 * u;
    } else if (c == 4) {
        pts = 20.0 + 10.0 * u;
    } else if (c == 3) {
        pts = 30.0 + 10.0 * u;
    } else if (c == 2) {
        pts = 40.0 + 10.0 * u;
    } else {
        // c == 1 (unique solution)
        const int E_int = 56 - ones_cnt;
        if (E_int == 0) {
            pts = 100.0;
        } else {
            double L = 50.0 + 50.0 * u;
            // L <= 60 <=> 50*u <= 10 <=> u <= 0.2 <=> 5 * ones_cnt <= 56 <=> ones_cnt <= 11
            if (5 * ones_cnt <= 56) {
                pts = L;
            } else {
                double E = static_cast<double>(E_int);
                double r = 44.8 / E;
                pts = std::min(100.0, 60.0 + std::log(r));
            }
        }
    }

    finish(pts);
}
