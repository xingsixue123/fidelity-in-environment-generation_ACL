#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>

namespace {

void fail() {
    std::printf("POINTS 0\n");
    std::exit(0);
}

void finish(double pts) {
    if (!std::isfinite(pts)) pts = 0.0;
    if (pts < 0.0) pts = 0.0;
    if (pts > 100.0) pts = 100.0;
    std::printf("POINTS %.10f\n", pts);
    std::exit(0);
}

static constexpr char TEMPLATE[12][13] = {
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

// Exact H x W Slitherlink solution counter (capped at max_sols) using
// CDCL + eager closed-loop theory + disconnected-ON-component cut learning.
class SlitherCDCL {
    int H_, W_;
    int nH_, nV_, nE_, nCells_, nVars_, nVerts_;
    std::vector<int> clue_;

    std::vector<std::array<int, 4>> v_edges_;
    std::vector<std::array<int, 4>> v_nbrs_;
    std::vector<int> v_deg_;
    std::vector<std::pair<int, int>> e_ends_;
    std::vector<std::array<int, 4>> c_edges_;
    std::vector<int> clue_cells_;

    struct Clause {
        std::vector<int> lits;
        bool learnt = false;
        bool locked = false; // never delete base clauses or solution-blocking clauses
    };
    std::vector<Clause> clauses_;
    std::vector<std::vector<int>> watches_;
    std::vector<int8_t> val_;
    std::vector<int> level_;
    std::vector<int> reason_;
    std::vector<int> trail_;
    std::vector<int> trail_lim_;
    int qhead_ = 0;

    std::vector<double> activity_;
    double var_inc_ = 1.0;
    std::vector<int8_t> saved_phase_;

    std::vector<uint8_t> seen_;
    std::vector<int> learnt_lits_;

    // Deduplicated valid solutions found (stored as bitmasks of ON edges, up to 320 edges).
    std::vector<std::array<uint64_t, 5>> found_sols_;
    int max_sols_ = 6;

    // Reusable scratch for theory checks
    std::vector<uint8_t> vis_e_;
    std::vector<uint8_t> in_loop_;
    std::vector<int> loop_edges_;
    std::vector<uint8_t> vis_v_;
    std::vector<int> bfs_q_;

    inline int h_edge(int r, int c) const { return r * W_ + c; }
    inline int v_edge(int r, int c) const { return nH_ + r * (W_ + 1) + c; }
    inline int cell_var(int r, int c) const { return nE_ + r * W_ + c; }

    inline int lit_val(int lit) const {
        int8_t v = val_[lit >> 1];
        if (v == -1) return -1;
        return v ^ (lit & 1);
    }

    inline void bump_var(int v) {
        activity_[v] += var_inc_;
        if (activity_[v] > 1e100) {
            for (double& a : activity_) a *= 1e-100;
            var_inc_ *= 1e-100;
        }
    }

    inline int cur_level() const { return static_cast<int>(trail_lim_.size()); }

    bool enqueue(int lit, int rsn) {
        int v = lit >> 1;
        int8_t want = static_cast<int8_t>(1 - (lit & 1));
        if (val_[v] != -1) return val_[v] == want;
        val_[v] = want;
        saved_phase_[v] = want;
        level_[v] = cur_level();
        reason_[v] = rsn;
        trail_.push_back(lit);
        return true;
    }

    bool add_base_clause(std::vector<int> lits) {
        std::sort(lits.begin(), lits.end());
        lits.erase(std::unique(lits.begin(), lits.end()), lits.end());
        for (size_t i = 0; i + 1 < lits.size(); ++i) {
            if ((lits[i] ^ 1) == lits[i + 1]) return true;
        }
        if (lits.empty()) return false;
        if (lits.size() == 1) return enqueue(lits[0], -1);
        int cid = static_cast<int>(clauses_.size());
        clauses_.push_back({std::move(lits), false, true});
        watches_[clauses_[cid].lits[0] ^ 1].push_back(cid);
        watches_[clauses_[cid].lits[1] ^ 1].push_back(cid);
        return true;
    }

    int add_learnt_clause(std::vector<int> lits, bool locked = false) {
        int cid = static_cast<int>(clauses_.size());
        clauses_.push_back({std::move(lits), true, locked});
        if (clauses_[cid].lits.size() >= 2) {
            watches_[clauses_[cid].lits[0] ^ 1].push_back(cid);
            watches_[clauses_[cid].lits[1] ^ 1].push_back(cid);
        }
        return cid;
    }

    void cancel_until(int lvl) {
        if (cur_level() <= lvl) return;
        int stop = trail_lim_[lvl];
        while (static_cast<int>(trail_.size()) > stop) {
            int lit = trail_.back();
            trail_.pop_back();
            int v = lit >> 1;
            val_[v] = -1;
            reason_[v] = -1;
        }
        trail_lim_.resize(lvl);
        qhead_ = static_cast<int>(trail_.size());
    }

    // Rebuild clause database periodically at level 0 if too many learnt clauses accumulate.
    void gc_learnts() {
        // Must be called at level 0!
        std::vector<Clause> kept;
        kept.reserve(clauses_.size() / 2 + 1024);
        for (auto& c : clauses_) {
            if (!c.learnt || c.locked || c.lits.size() <= 8) {
                kept.push_back(std::move(c));
            }
        }
        clauses_.swap(kept);
        for (auto& w : watches_) w.clear();
        for (int lit : trail_) reason_[lit >> 1] = -1;
        for (int cid = 0; cid < static_cast<int>(clauses_.size()); ++cid) {
            if (clauses_[cid].lits.size() >= 2) {
                watches_[clauses_[cid].lits[0] ^ 1].push_back(cid);
                watches_[clauses_[cid].lits[1] ^ 1].push_back(cid);
            }
        }
    }

    int bcp() {
        while (qhead_ < static_cast<int>(trail_.size())) {
            int p = trail_[qhead_++];
            auto& ws = watches_[p];
            size_t j = 0;
            for (size_t i = 0; i < ws.size(); ++i) {
                int cid = ws[i];
                auto& lits = clauses_[cid].lits;
                int false_lit = p ^ 1;
                if (lits[0] == false_lit) std::swap(lits[0], lits[1]);
                if (lit_val(lits[0]) == 1) {
                    ws[j++] = cid;
                    continue;
                }
                bool found = false;
                for (size_t k = 2; k < lits.size(); ++k) {
                    if (lit_val(lits[k]) != 0) {
                        std::swap(lits[1], lits[k]);
                        watches_[lits[1] ^ 1].push_back(cid);
                        found = true;
                        break;
                    }
                }
                if (!found) {
                    ws[j++] = cid;
                    if (lit_val(lits[0]) == 0) {
                        while (++i < ws.size()) ws[j++] = ws[i];
                        ws.resize(j);
                        qhead_ = static_cast<int>(trail_.size());
                        return cid;
                    } else {
                        enqueue(lits[0], cid);
                    }
                }
            }
            ws.resize(j);
        }
        return -1;
    }

    int make_conflict_clause_from_false_lits(std::vector<int> cl, bool locked) {
        if (cl.size() >= 2) {
            int b0 = 0;
            for (size_t i = 1; i < cl.size(); ++i)
                if (level_[cl[i] >> 1] > level_[cl[b0] >> 1]) b0 = static_cast<int>(i);
            std::swap(cl[0], cl[b0]);
            int b1 = 1;
            for (size_t i = 2; i < cl.size(); ++i)
                if (level_[cl[i] >> 1] > level_[cl[b1] >> 1]) b1 = static_cast<int>(i);
            std::swap(cl[1], cl[b1]);
        }
        return add_learnt_clause(std::move(cl), locked);
    }

    // Theory propagator:
    // 1. Detect any closed loop L of ON edges.
    // 2. Detect if two ON edges are separated by a cut of OFF edges.
    int theory_check() {
        std::fill(vis_e_.begin(), vis_e_.end(), 0);
        int first_on_e = -1;

        for (int e0 = 0; e0 < nE_; ++e0) {
            if (val_[e0] != 1) continue;
            if (first_on_e == -1) first_on_e = e0;
            if (vis_e_[e0]) continue;

            int u0 = e_ends_[e0].first;
            int v0 = e_ends_[e0].second;
            loop_edges_.clear();
            loop_edges_.push_back(e0);
            vis_e_[e0] = 1;

            int cur_v = v0, prev_e = e0;
            bool closed = false;
            while (true) {
                if (cur_v == u0) {
                    closed = true;
                    break;
                }
                int next_e = -1, next_v = -1;
                for (int k = 0; k < v_deg_[cur_v]; ++k) {
                    int ei = v_edges_[cur_v][k];
                    if (ei != prev_e && val_[ei] == 1) {
                        next_e = ei;
                        next_v = v_nbrs_[cur_v][k];
                        break;
                    }
                }
                if (next_e == -1 || vis_e_[next_e]) break;
                vis_e_[next_e] = 1;
                loop_edges_.push_back(next_e);
                prev_e = next_e;
                cur_v = next_v;
            }

            if (!closed) {
                cur_v = u0;
                prev_e = e0;
                while (true) {
                    int next_e = -1, next_v = -1;
                    for (int k = 0; k < v_deg_[cur_v]; ++k) {
                        int ei = v_edges_[cur_v][k];
                        if (ei != prev_e && val_[ei] == 1) {
                            next_e = ei;
                            next_v = v_nbrs_[cur_v][k];
                            break;
                        }
                    }
                    if (next_e == -1 || vis_e_[next_e]) break;
                    vis_e_[next_e] = 1;
                    prev_e = next_e;
                    cur_v = next_v;
                }
                continue;
            }

            // Closed loop L found! Check if L alone satisfies all clues.
            std::fill(in_loop_.begin(), in_loop_.end(), 0);
            std::array<uint64_t, 5> sig = {0, 0, 0, 0, 0};
            for (int e : loop_edges_) {
                in_loop_[e] = 1;
                sig[e >> 6] |= (1ULL << (e & 63));
            }
            bool valid_alone = true;
            for (int ci : clue_cells_) {
                int cnt = 0;
                for (int k = 0; k < 4; ++k) cnt += in_loop_[c_edges_[ci][k]];
                if (cnt != clue_[ci]) {
                    valid_alone = false;
                    break;
                }
            }

            bool is_sol_block = false;
            if (valid_alone) {
                is_sol_block = true;
                bool dup = false;
                for (const auto& s : found_sols_) {
                    if (s == sig) {
                        dup = true;
                        break;
                    }
                }
                if (!dup) {
                    found_sols_.push_back(sig);
                    if (static_cast<int>(found_sols_.size()) >= max_sols_) return -2;
                }
            }

            std::vector<int> cl;
            cl.reserve(loop_edges_.size());
            for (int e : loop_edges_) cl.push_back(2 * e + 1); // ~e
            return make_conflict_clause_from_false_lits(std::move(cl), is_sol_block);
        }

        // Check if all ON edges lie in a single connected component via non-OFF edges.
        if (first_on_e != -1) {
            std::fill(vis_v_.begin(), vis_v_.end(), 0);
            bfs_q_.clear();
            int start_v = e_ends_[first_on_e].first;
            vis_v_[start_v] = 1;
            bfs_q_.push_back(start_v);
            for (size_t qi = 0; qi < bfs_q_.size(); ++qi) {
                int u = bfs_q_[qi];
                for (int k = 0; k < v_deg_[u]; ++k) {
                    int ei = v_edges_[u][k];
                    if (val_[ei] == 0) continue; // OFF edge blocks connectivity
                    int v = v_nbrs_[u][k];
                    if (!vis_v_[v]) {
                        vis_v_[v] = 1;
                        bfs_q_.push_back(v);
                    }
                }
            }

            int other_on_e = -1;
            for (int e = first_on_e + 1; e < nE_; ++e) {
                if (val_[e] == 1 && !vis_v_[e_ends_[e].first]) {
                    other_on_e = e;
                    break;
                }
            }
            if (other_on_e != -1) {
                // Cut clause: (~first_on_e) | (~other_on_e) | OR_{e in cut} (e)
                // Every edge crossing from vis_v_==1 to vis_v_==0 is currently OFF (val_[e] == 0)!
                std::vector<int> cl;
                cl.push_back(2 * first_on_e + 1);
                cl.push_back(2 * other_on_e + 1);
                for (int e = 0; e < nE_; ++e) {
                    int u = e_ends_[e].first, v = e_ends_[e].second;
                    if (vis_v_[u] != vis_v_[v]) {
                        cl.push_back(2 * e); // must turn on at least one cut edge!
                    }
                }
                return make_conflict_clause_from_false_lits(std::move(cl), false);
            }
        }

        return -1;
    }

    int analyze(int confl_cid, std::vector<int>& out_learnt) {
        out_learnt.clear();
        int max_lvl = 0;
        for (int lit : clauses_[confl_cid].lits) {
            max_lvl = std::max(max_lvl, level_[lit >> 1]);
        }
        if (max_lvl == 0) return -1;
        if (max_lvl < cur_level()) cancel_until(max_lvl);

        out_learnt.push_back(-1);
        int pathC = 0;
        int p = -1;
        int idx = static_cast<int>(trail_.size()) - 1;
        int cid = confl_cid;

        while (true) {
            const auto& lits = clauses_[cid].lits;
            for (size_t i = (p == -1 ? 0 : 1); i < lits.size(); ++i) {
                int q = lits[i];
                int v = q >> 1;
                if (!seen_[v] && level_[v] > 0) {
                    bump_var(v);
                    seen_[v] = 1;
                    if (level_[v] >= max_lvl) {
                        pathC++;
                    } else {
                        out_learnt.push_back(q);
                    }
                }
            }
            while (!seen_[trail_[idx] >> 1]) idx--;
            p = trail_[idx--];
            int pv = p >> 1;
            seen_[pv] = 0;
            pathC--;
            if (pathC == 0) break;
            cid = reason_[pv];
        }
        out_learnt[0] = p ^ 1;

        for (size_t i = 1; i < out_learnt.size(); ++i) {
            seen_[out_learnt[i] >> 1] = 0;
        }

        int bj_lvl = 0;
        if (out_learnt.size() > 1) {
            size_t best = 1;
            for (size_t i = 2; i < out_learnt.size(); ++i) {
                if (level_[out_learnt[i] >> 1] > level_[out_learnt[best] >> 1]) best = i;
            }
            std::swap(out_learnt[1], out_learnt[best]);
            bj_lvl = level_[out_learnt[1] >> 1];
        }
        var_inc_ *= 1.05;
        return bj_lvl;
    }

    int pick_branch_var() const {
        int best = -1;
        double best_act = -1.0;
        for (int v = 0; v < nVars_; ++v) {
            if (val_[v] == -1) {
                double a = activity_[v];
                if (v < nE_) a += 1e-6;
                if (a > best_act) {
                    best_act = a;
                    best = v;
                }
            }
        }
        return best;
    }

    bool build_cnf() {
        // 1. Vertex degrees in {0, 2}
        for (int v = 0; v < nVerts_; ++v) {
            int deg = v_deg_[v];
            int e[4];
            for (int i = 0; i < deg; ++i) e[i] = v_edges_[v][i];
            for (int mask = 0; mask < (1 << deg); ++mask) {
                int pc = __builtin_popcount(mask);
                if (pc == 0 || pc == 2) continue;
                std::vector<int> cl;
                for (int i = 0; i < deg; ++i) {
                    cl.push_back((mask & (1 << i)) ? (2 * e[i] + 1) : (2 * e[i]));
                }
                if (!add_base_clause(std::move(cl))) return false;
            }
        }

        // 2. Clue cell edge counts
        for (int ci : clue_cells_) {
            int d = clue_[ci];
            const auto& e = c_edges_[ci];
            if (d == 0) {
                for (int i = 0; i < 4; ++i)
                    if (!add_base_clause({2 * e[i] + 1})) return false;
            } else if (d == 1) {
                if (!add_base_clause({2 * e[0], 2 * e[1], 2 * e[2], 2 * e[3]})) return false;
                for (int i = 0; i < 4; ++i)
                    for (int j = i + 1; j < 4; ++j)
                        if (!add_base_clause({2 * e[i] + 1, 2 * e[j] + 1})) return false;
            } else if (d == 2) {
                for (int i = 0; i < 4; ++i) {
                    std::vector<int> pos, neg;
                    for (int j = 0; j < 4; ++j) {
                        if (j != i) {
                            pos.push_back(2 * e[j]);
                            neg.push_back(2 * e[j] + 1);
                        }
                    }
                    if (!add_base_clause(std::move(pos))) return false;
                    if (!add_base_clause(std::move(neg))) return false;
                }
            } else if (d == 3) {
                if (!add_base_clause({2 * e[0] + 1, 2 * e[1] + 1, 2 * e[2] + 1, 2 * e[3] + 1})) return false;
                for (int i = 0; i < 4; ++i)
                    for (int j = i + 1; j < 4; ++j)
                        if (!add_base_clause({2 * e[i], 2 * e[j]})) return false;
            }
        }

        // 3. Edge <-> Cell IN/OUT XOR coupling
        auto add_xor_eq = [&](int e, int u_var, int v_var) -> bool {
            if (u_var == -1 && v_var == -1) return true;
            if (u_var == -1) {
                return add_base_clause({2 * e + 1, 2 * v_var}) &&
                       add_base_clause({2 * e, 2 * v_var + 1});
            }
            if (v_var == -1) {
                return add_base_clause({2 * e + 1, 2 * u_var}) &&
                       add_base_clause({2 * e, 2 * u_var + 1});
            }
            return add_base_clause({2 * e + 1, 2 * u_var, 2 * v_var}) &&
                   add_base_clause({2 * e + 1, 2 * u_var + 1, 2 * v_var + 1}) &&
                   add_base_clause({2 * e, 2 * u_var + 1, 2 * v_var}) &&
                   add_base_clause({2 * e, 2 * u_var, 2 * v_var + 1});
        };

        for (int r = 0; r <= H_; ++r) {
            for (int c = 0; c < W_; ++c) {
                int u = (r > 0) ? cell_var(r - 1, c) : -1;
                int v = (r < H_) ? cell_var(r, c) : -1;
                if (!add_xor_eq(h_edge(r, c), u, v)) return false;
            }
        }
        for (int r = 0; r < H_; ++r) {
            for (int c = 0; c <= W_; ++c) {
                int u = (c > 0) ? cell_var(r, c - 1) : -1;
                int v = (c < W_) ? cell_var(r, c) : -1;
                if (!add_xor_eq(v_edge(r, c), u, v)) return false;
            }
        }

        // 4. Non-empty loop: at least one cell is IN.
        std::vector<int> non_empty;
        non_empty.reserve(nCells_);
        for (int r = 0; r < H_; ++r)
            for (int c = 0; c < W_; ++c)
                non_empty.push_back(2 * cell_var(r, c));
        if (!add_base_clause(std::move(non_empty))) return false;

        return true;
    }

public:
    SlitherCDCL(int H, int W, const std::vector<int>& clue)
        : H_(H), W_(W), clue_(clue) {
        nH_ = (H_ + 1) * W_;
        nV_ = H_ * (W_ + 1);
        nE_ = nH_ + nV_;
        nCells_ = H_ * W_;
        nVars_ = nE_ + nCells_;
        nVerts_ = (H_ + 1) * (W_ + 1);

        v_edges_.assign(nVerts_, {-1, -1, -1, -1});
        v_nbrs_.assign(nVerts_, {-1, -1, -1, -1});
        v_deg_.assign(nVerts_, 0);
        e_ends_.resize(nE_);

        auto add_e = [&](int eid, int u, int v) {
            e_ends_[eid] = {u, v};
            v_edges_[u][v_deg_[u]] = eid;
            v_nbrs_[u][v_deg_[u]++] = v;
            v_edges_[v][v_deg_[v]] = eid;
            v_nbrs_[v][v_deg_[v]++] = u;
        };

        for (int r = 0; r <= H_; ++r)
            for (int c = 0; c < W_; ++c)
                add_e(h_edge(r, c), r * (W_ + 1) + c, r * (W_ + 1) + (c + 1));
        for (int r = 0; r < H_; ++r)
            for (int c = 0; c <= W_; ++c)
                add_e(v_edge(r, c), r * (W_ + 1) + c, (r + 1) * (W_ + 1) + c);

        c_edges_.resize(nCells_);
        for (int r = 0; r < H_; ++r) {
            for (int c = 0; c < W_; ++c) {
                int ci = r * W_ + c;
                c_edges_[ci] = {h_edge(r, c), h_edge(r + 1, c), v_edge(r, c), v_edge(r, c + 1)};
                if (clue_[ci] >= 0) clue_cells_.push_back(ci);
            }
        }

        watches_.resize(2 * nVars_);
        val_.assign(nVars_, -1);
        level_.assign(nVars_, 0);
        reason_.assign(nVars_, -1);
        activity_.assign(nVars_, 0.0);
        saved_phase_.assign(nVars_, 0);
        seen_.assign(nVars_, 0);

        vis_e_.assign(nE_, 0);
        in_loop_.assign(nE_, 0);
        loop_edges_.reserve(nE_);
        vis_v_.assign(nVerts_, 0);
        bfs_q_.reserve(nVerts_);

        for (int ci : clue_cells_) {
            double bonus = (clue_[ci] == 3 || clue_[ci] == 0) ? 2.0 : 1.0;
            for (int k = 0; k < 4; ++k) activity_[c_edges_[ci][k]] += bonus;
        }
    }

    int count_solutions(int max_sols = 6) {
        max_sols_ = max_sols;
        found_sols_.clear();
        if (!build_cnf()) return 0;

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
        int restart_idx = 1;
        uint64_t conflicts = 0;
        uint64_t next_restart = 100;

        while (true) {
            int confl = bcp();
            if (confl == -1) {
                confl = theory_check();
                if (confl == -2) return static_cast<int>(found_sols_.size());
            }
            if (confl != -1) {
                conflicts++;
                int bj = analyze(confl, learnt_lits_);
                if (bj < 0) return static_cast<int>(found_sols_.size());
                cancel_until(bj);
                if (learnt_lits_.size() == 1) {
                    if (!enqueue(learnt_lits_[0], -1)) return static_cast<int>(found_sols_.size());
                } else {
                    int lcid = add_learnt_clause(learnt_lits_, false);
                    enqueue(clauses_[lcid].lits[0], lcid);
                }
                if (conflicts >= next_restart) {
                    cancel_until(0);
                    if (clauses_.size() > 60000) gc_learnts();
                    restart_idx++;
                    next_restart = conflicts + 100ULL * static_cast<uint64_t>(luby(restart_idx));
                }
            } else {
                int v = pick_branch_var();
                if (v == -1) return static_cast<int>(found_sols_.size());
                trail_lim_.push_back(static_cast<int>(trail_.size()));
                int lit = saved_phase_[v] ? (2 * v) : (2 * v + 1);
                enqueue(lit, -1);
            }
        }
    }
};

bool read_mode(std::FILE* fin, int& mode) {
    char buf[64];
    size_t n = std::fread(buf, 1, sizeof(buf) - 1, fin);
    buf[n] = '\0';
    size_t i = 0;
    while (i < n && (buf[i] == ' ' || buf[i] == '\n' || buf[i] == '\r' || buf[i] == '\t')) i++;
    if (i >= n) return false;
    if (buf[i] != '0' && buf[i] != '1') return false;
    mode = buf[i] - '0';
    i++;
    while (i < n && (buf[i] == ' ' || buf[i] == '\n' || buf[i] == '\r' || buf[i] == '\t')) i++;
    return i == n;
}

} // namespace

int main(int argc, char** argv) {
    if (argc < 3) fail();

    std::FILE* fin = std::fopen(argv[1], "rb");
    std::FILE* fout = std::fopen(argv[2], "rb");
    if (!fin || !fout) {
        if (fin) std::fclose(fin);
        if (fout) std::fclose(fout);
        fail();
    }

    int mode = -1;
    if (!read_mode(fin, mode)) fail();
    std::fclose(fin);

    // Strictly read 12 lines, each exactly 12 characters (+ optional '\r' before '\n').
    // Allow optional final '\n' after line 12, reject any extra bytes or lines.
    char raw[512];
    size_t nread = std::fread(raw, 1, sizeof(raw), fout);
    // If file has more than 512 bytes, it cannot be a valid 12x12 grid.
    if (nread == sizeof(raw) || nread < 12 * 12 + 11) fail();
    std::fclose(fout);

    for (size_t i = 0; i < nread; ++i) {
        if (raw[i] == '\0') fail();
    }

    std::vector<int> clue(144, -1);
    int ones = 0;
    size_t pos = 0;

    for (int r = 0; r < 12; ++r) {
        if (pos + 12 > nread) fail();
        for (int c = 0; c < 12; ++c) {
            char ch = raw[pos + c];
            if (TEMPLATE[r][c] == ' ') {
                if (ch != ' ') fail();
            } else {
                if (mode == 0) {
                    if (ch < '0' || ch > '3') fail();
                } else {
                    if (ch < '1' || ch > '3') fail();
                }
                int d = ch - '0';
                clue[r * 12 + c] = d;
                if (d == 1) ones++;
            }
        }
        pos += 12;
        if (r < 11) {
            if (pos < nread && raw[pos] == '\r') pos++;
            if (pos >= nread || raw[pos] != '\n') fail();
            pos++;
        } else {
            if (pos < nread && raw[pos] == '\r') pos++;
            if (pos < nread && raw[pos] == '\n') pos++;
            if (pos != nread) fail();
        }
    }

    SlitherCDCL solver(12, 12, clue);
    int c = solver.count_solutions(6);

    double u = static_cast<double>(ones) / 56.0;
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
        int E = 56 - ones;
        if (E == 0) {
            pts = 100.0;
        } else if (5 * ones <= 56) {
            pts = 50.0 + 50.0 * u;
        } else {
            double r = 44.8 / static_cast<double>(E);
            pts = std::min(100.0, 60.0 + std::log(r));
        }
    }
    finish(pts);
}
