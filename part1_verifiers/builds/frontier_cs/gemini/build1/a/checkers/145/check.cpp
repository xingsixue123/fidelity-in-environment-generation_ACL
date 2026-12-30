#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

namespace {

[[noreturn]] void finish(double pts) {
    if (!std::isfinite(pts) || pts < 0.0) pts = 0.0;
    if (pts > 100.0) pts = 100.0;
    if (pts == 0.0) {
        std::puts("POINTS 0");
    } else if (pts == 100.0) {
        std::puts("POINTS 100");
    } else {
        std::printf("POINTS %.10f\n", pts);
    }
    std::exit(0);
}

static const char* TEMPLATE_12[12] = {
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

// Exact Slitherlink solution counter (capped at MAX_SOL = 6) for an H x W cell grid.
// Uses vertex/clue unit propagation, rollbackable inside/outside parity-DSU with 16-pattern
// local cell consistency, premature-loop elimination, connectivity & dual-hole pruning,
// root failed-literal probing, and conflict-directed branching (dom/wdeg).
struct SlitherlinkSolver {
    static constexpr int MAX_H = 12;
    static constexpr int MAX_W = 12;
    static constexpr int MAX_V = (MAX_H + 1) * (MAX_W + 1);  // 169
    static constexpr int MAX_C = MAX_H * MAX_W + 1;          // 145 (last = exterior)
    static constexpr int MAX_E = (MAX_H + 1) * MAX_W + MAX_H * (MAX_W + 1);  // 312

    int H, W;
    int NV, NC, EXT, NE;
    int clue[MAX_C];  // -1 = blank, 0..3 = clue

    // Graph topology
    int e_u[MAX_E], e_v[MAX_E];          // endpoint vertices
    int e_c1[MAX_E], e_c2[MAX_E];        // adjacent cells (or EXT)
    int v_deg_tot[MAX_V];
    int v_edges[MAX_V][4];
    int c_edges[MAX_C][4];               // for 0..H*W-1
    int c_nbr[MAX_C][4];                 // neighbor cell across c_edges[c][k]
    int edge_between_v[MAX_V][4];        // parallel to v_edges
    int v_nbr[MAX_V][4];

    // Mutable search state
    int8_t eval[MAX_E];                  // -1 unk, 0 off, 1 on
    uint8_t v_on[MAX_V], v_unk[MAX_V];
    uint8_t c_on[MAX_C], c_unk[MAX_C];
    int other[MAX_V];                    // endpoint of open path (self if isolated)
    int plen[MAX_V];                     // length of open path if endpoint
    int total_on;
    int sol_count;
    int sol_limit;
    bool loop_closed;

    // Parity DSU over cells 0..NC-1 (EXT = NC-1)
    int dsu_p[MAX_C];
    uint8_t dsu_sz[MAX_C];
    uint8_t dsu_par[MAX_C];              // parity edge to parent (0 = same, 1 = diff)

    // Rollback trail
    struct ERec { int e; };
    struct PRec { int a, b, old_pa, old_pb, old_la, old_lb; };
    struct DRec { int child, root, old_sz; };
    std::vector<ERec> e_trail;
    std::vector<PRec> p_trail;
    std::vector<DRec> d_trail;

    // Propagation queues
    int q_v[MAX_V * 4], q_c[MAX_C * 4], q_e[MAX_E * 4];
    uint8_t in_qv[MAX_V], in_qc[MAX_C];

    // Conflict weights for dom/wdeg branching
    double w_edge[MAX_E];
    double w_cell[MAX_C];
    double w_vert[MAX_V];
    long long nodes = 0;

    // List of edges adjacent to each cell-pair (for parity propagation)
    // Actually each edge e connects e_c1[e] and e_c2[e], and there are only <= 312 edges.
    // Maintaining active unknown edges list is super cheap (<= 312 ints)!

    void init(int h, int w, const int* clues_in, int limit = 6) {
        H = h;
        W = w;
        NV = (H + 1) * (W + 1);
        NC = H * W + 1;
        EXT = H * W;
        NE = (H + 1) * W + H * (W + 1);
        sol_limit = limit;
        sol_count = 0;
        total_on = 0;
        loop_closed = false;
        nodes = 0;

        for (int c = 0; c < H * W; ++c) clue[c] = clues_in[c];
        clue[EXT] = -1;

        std::memset(v_deg_tot, 0, sizeof(v_deg_tot));

        auto vid = [&](int r, int c) { return r * (W + 1) + c; };
        auto cid = [&](int r, int c) {
            if (r < 0 || r >= H || c < 0 || c >= W) return EXT;
            return r * W + c;
        };

        int ei = 0;
        // Horizontal edges: (r, c) -- (r, c+1)
        for (int r = 0; r <= H; ++r) {
            for (int c = 0; c < W; ++c) {
                int u = vid(r, c), v = vid(r, c + 1);
                int c1 = cid(r - 1, c), c2 = cid(r, c);
                e_u[ei] = u; e_v[ei] = v;
                e_c1[ei] = c1; e_c2[ei] = c2;
                v_edges[u][v_deg_tot[u]] = ei; v_nbr[u][v_deg_tot[u]++] = v;
                v_edges[v][v_deg_tot[v]] = ei; v_nbr[v][v_deg_tot[v]++] = u;
                if (c1 != EXT) { c_edges[c1][2] = ei; c_nbr[c1][2] = c2; }  // bottom
                if (c2 != EXT) { c_edges[c2][0] = ei; c_nbr[c2][0] = c1; }  // top
                ++ei;
            }
        }
        // Vertical edges: (r, c) -- (r+1, c)
        for (int r = 0; r < H; ++r) {
            for (int c = 0; c <= W; ++c) {
                int u = vid(r, c), v = vid(r + 1, c);
                int c1 = cid(r, c - 1), c2 = cid(r, c);
                e_u[ei] = u; e_v[ei] = v;
                e_c1[ei] = c1; e_c2[ei] = c2;
                v_edges[u][v_deg_tot[u]] = ei; v_nbr[u][v_deg_tot[u]++] = v;
                v_edges[v][v_deg_tot[v]] = ei; v_nbr[v][v_deg_tot[v]++] = u;
                if (c1 != EXT) { c_edges[c1][1] = ei; c_nbr[c1][1] = c2; }  // right
                if (c2 != EXT) { c_edges[c2][3] = ei; c_nbr[c2][3] = c1; }  // left
                ++ei;
            }
        }

        for (int e = 0; e < NE; ++e) {
            eval[e] = -1;
            w_edge[e] = 1.0;
        }
        for (int v = 0; v < NV; ++v) {
            v_on[v] = 0;
            v_unk[v] = static_cast<uint8_t>(v_deg_tot[v]);
            other[v] = v;
            plen[v] = 0;
            w_vert[v] = 1.0;
        }
        for (int c = 0; c < NC; ++c) {
            c_on[c] = 0;
            c_unk[c] = (c < EXT) ? 4 : 0;
            dsu_p[c] = c;
            dsu_sz[c] = 1;
            dsu_par[c] = 0;
            w_cell[c] = 1.0;
        }
        e_trail.clear(); e_trail.reserve(NE * 2);
        p_trail.clear(); p_trail.reserve(NE * 2);
        d_trail.clear(); d_trail.reserve(NC * 2);
    }

    struct Mark {
        size_t et, pt, dt;
        int total_on;
        bool loop_closed;
    };

    Mark mark() const {
        return {e_trail.size(), p_trail.size(), d_trail.size(), total_on, loop_closed};
    }

    void rollback(const Mark& m) {
        while (d_trail.size() > m.dt) {
            auto r = d_trail.back();
            d_trail.pop_back();
            dsu_p[r.child] = r.child;
            dsu_par[r.child] = 0;
            dsu_sz[r.root] = static_cast<uint8_t>(r.old_sz);
        }
        while (p_trail.size() > m.pt) {
            auto r = p_trail.back();
            p_trail.pop_back();
            other[r.a] = r.old_pa;
            other[r.b] = r.old_pb;
            plen[r.a] = r.old_la;
            plen[r.b] = r.old_lb;
        }
        while (e_trail.size() > m.et) {
            int e = e_trail.back().e;
            e_trail.pop_back();
            int val = eval[e];
            eval[e] = -1;
            int u = e_u[e], v = e_v[e];
            ++v_unk[u]; ++v_unk[v];
            if (val == 1) { --v_on[u]; --v_on[v]; }
            int c1 = e_c1[e], c2 = e_c2[e];
            if (c1 != EXT) { ++c_unk[c1]; if (val == 1) --c_on[c1]; }
            if (c2 != EXT) { ++c_unk[c2]; if (val == 1) --c_on[c2]; }
        }
        total_on = m.total_on;
        loop_closed = m.loop_closed;
    }

    // Parity DSU find (no path compression so rollback is O(1); depth <= log2(145) <= 8).
    inline std::pair<int, uint8_t> dsu_find(int x) const {
        uint8_t par = 0;
        while (dsu_p[x] != x) {
            par ^= dsu_par[x];
            x = dsu_p[x];
        }
        return {x, par};
    }

    // Returns: -1 contradiction, 0 already implied, 1 newly merged.
    inline int dsu_unite(int a, int b, uint8_t rel) {
        auto [ra, pa] = dsu_find(a);
        auto [rb, pb] = dsu_find(b);
        if (ra == rb) {
            return ((pa ^ pb) == rel) ? 0 : -1;
        }
        if (dsu_sz[ra] < dsu_sz[rb]) {
            std::swap(ra, rb);
            std::swap(pa, pb);
        }
        d_trail.push_back({rb, ra, dsu_sz[ra]});
        dsu_p[rb] = ra;
        dsu_par[rb] = pa ^ pb ^ rel;
        dsu_sz[ra] = static_cast<uint8_t>(dsu_sz[ra] + dsu_sz[rb]);
        return 1;
    }

    int find_edge_uv(int u, int v) const {
        for (int i = 0; i < v_deg_tot[u]; ++i) {
            if (v_nbr[u][i] == v) return v_edges[u][i];
        }
        return -1;
    }

    // Assign edge e = val (0 or 1), updating local counters, paths, and parity DSU.
    // Enqueues affected vertices/cells. Does NOT run full propagation loop yet.
    int qv_head, qv_tail, qc_head, qc_tail;
    bool dsu_dirty;

    inline void push_v(int v) {
        if (!in_qv[v]) { in_qv[v] = 1; q_v[qv_tail++] = v; }
    }
    inline void push_c(int c) {
        if (c != EXT && clue[c] >= 0 && !in_qc[c]) { in_qc[c] = 1; q_c[qc_tail++] = c; }
    }

    bool set_edge(int e, int val) {
        if (eval[e] != -1) {
            if (eval[e] != val) {
                w_edge[e] += 1.0;
                return false;
            }
            return true;
        }
        if (loop_closed && val == 1) {
            w_edge[e] += 1.0;
            return false;
        }

        // Check parity DSU first.
        int du = dsu_unite(e_c1[e], e_c2[e], static_cast<uint8_t>(val));
        if (du < 0) {
            w_edge[e] += 1.0;
            return false;
        }
        if (du == 1) dsu_dirty = true;

        eval[e] = static_cast<int8_t>(val);
        e_trail.push_back({e});

        int u = e_u[e], v = e_v[e];
        --v_unk[u]; --v_unk[v];
        int c1 = e_c1[e], c2 = e_c2[e];
        if (c1 != EXT) {
            --c_unk[c1];
            if (val == 1) ++c_on[c1];
        }
        if (c2 != EXT) {
            --c_unk[c2];
            if (val == 1) ++c_on[c2];
        }

        if (val == 1) {
            ++v_on[u]; ++v_on[v];
            ++total_on;
            if (v_on[u] > 2 || v_on[v] > 2) {
                w_vert[u] += 1.0; w_vert[v] += 1.0;
                return false;
            }
            // Path endpoint maintenance.
            if (other[u] == v) {
                // Closed a loop of length plen[u] + 1!
                int L = plen[u] + 1;
                if (L < total_on) {
                    w_edge[e] += 1.0;
                    return false;
                }
                loop_closed = true;
            } else {
                int a = other[u], b = other[v];
                int new_len = plen[u] + plen[v] + 1;
                p_trail.push_back({a, b, other[a], other[b], plen[a], plen[b]});
                other[a] = b;
                other[b] = a;
                plen[a] = new_len;
                plen[b] = new_len;
            }
        }

        if (c1 != EXT) {
            if (clue[c1] >= 0 && (c_on[c1] > clue[c1] || c_on[c1] + c_unk[c1] < clue[c1])) {
                w_cell[c1] += 1.0;
                return false;
            }
            push_c(c1);
        }
        if (c2 != EXT) {
            if (clue[c2] >= 0 && (c_on[c2] > clue[c2] || c_on[c2] + c_unk[c2] < clue[c2])) {
                w_cell[c2] += 1.0;
                return false;
            }
            push_c(c2);
        }
        push_v(u);
        push_v(v);
        return true;
    }

    // Deduce local consequences on clue cell c using 16-pattern check + parity DSU.
    bool propagate_cell(int c) {
        int d = clue[c];
        if (d < 0) return true;
        if (c_on[c] > d || c_on[c] + c_unk[c] < d) {
            w_cell[c] += 1.0;
            return false;
        }
        // Quick exact bounds.
        if (c_unk[c] == 0) return c_on[c] == d;
        if (c_on[c] == d) {
            for (int k = 0; k < 4; ++k) {
                int e = c_edges[c][k];
                if (eval[e] == -1 && !set_edge(e, 0)) return false;
            }
            return true;
        }
        if (c_on[c] + c_unk[c] == d) {
            for (int k = 0; k < 4; ++k) {
                int e = c_edges[c][k];
                if (eval[e] == -1 && !set_edge(e, 1)) return false;
            }
            return true;
        }

        // Parity-aware 16-subset check on cell c and its 4 neighbors!
        int roots[5];
        uint8_t pars[5];
        auto rc = dsu_find(c);
        roots[4] = rc.first; pars[4] = rc.second;
        int es[4];
        for (int k = 0; k < 4; ++k) {
            es[k] = c_edges[c][k];
            auto rn = dsu_find(c_nbr[c][k]);
            roots[k] = rn.first; pars[k] = rn.second;
        }

        // Check if any two of the 5 cells share a DSU root (otherwise standard bounds suffice,
        // except note: for d=1 or d=3, or d=2, two neighbors might share a root!).
        bool any_shared = false;
        for (int i = 0; i < 5 && !any_shared; ++i) {
            for (int j = i + 1; j < 5; ++j) {
                if (roots[i] == roots[j]) { any_shared = true; break; }
            }
        }
        if (!any_shared) return true;

        int must_on = 15, must_off = 15;
        int pair_same = 0x3F, pair_diff = 0x3F;  // 6 pairs among 4 neighbors
        int valid_cnt = 0;

        for (int mask = 0; mask < 16; ++mask) {
            if (__builtin_popcount(mask) != d) continue;
            bool ok = true;
            for (int k = 0; k < 4; ++k) {
                int bit = (mask >> k) & 1;
                if (eval[es[k]] != -1 && eval[es[k]] != bit) { ok = false; break; }
                if (roots[k] == roots[4] && ((pars[k] ^ pars[4]) != bit)) { ok = false; break; }
            }
            if (!ok) continue;
            // Check consistency between pairs of neighbors sharing a root.
            for (int i = 0; i < 4 && ok; ++i) {
                for (int j = i + 1; j < 4; ++j) {
                    if (roots[i] == roots[j]) {
                        int bi = (mask >> i) & 1;
                        int bj = (mask >> j) & 1;
                        if ((bi ^ bj) != (pars[i] ^ pars[j])) { ok = false; break; }
                    }
                }
            }
            if (!ok) continue;
            ++valid_cnt;
            must_on &= mask;
            must_off &= (~mask & 15);
            int pi = 0;
            for (int i = 0; i < 4; ++i) {
                for (int j = i + 1; j < 4; ++j) {
                    int diff = ((mask >> i) ^ (mask >> j)) & 1;
                    if (diff) pair_same &= ~(1 << pi);
                    else pair_diff &= ~(1 << pi);
                    ++pi;
                }
            }
        }

        if (valid_cnt == 0) {
            w_cell[c] += 1.0;
            return false;
        }
        for (int k = 0; k < 4; ++k) {
            if (eval[es[k]] == -1) {
                if ((must_on >> k) & 1) {
                    if (!set_edge(es[k], 1)) return false;
                } else if ((must_off >> k) & 1) {
                    if (!set_edge(es[k], 0)) return false;
                }
            }
        }
        // Apply deduced neighbor-pair parities into DSU!
        int pi = 0;
        for (int i = 0; i < 4; ++i) {
            for (int j = i + 1; j < 4; ++j) {
                if ((pair_same >> pi) & 1) {
                    int du = dsu_unite(c_nbr[c][i], c_nbr[c][j], 0);
                    if (du < 0) { w_cell[c] += 1.0; return false; }
                    if (du == 1) dsu_dirty = true;
                } else if ((pair_diff >> pi) & 1) {
                    int du = dsu_unite(c_nbr[c][i], c_nbr[c][j], 1);
                    if (du < 0) { w_cell[c] += 1.0; return false; }
                    if (du == 1) dsu_dirty = true;
                }
                ++pi;
            }
        }
        return true;
    }

    // Check if closing an edge e = (a, b) with path length L would be premature (impossible).
    bool would_be_premature(int e, int L) const {
        if (total_on > L) return true;
        // If any clue cell with clue > 0 currently has 0 ON edges and is NOT adjacent to e,
        // closing this loop would leave that clue unsatisfied!
        int ec1 = e_c1[e], ec2 = e_c2[e];
        for (int c = 0; c < EXT; ++c) {
            if (clue[c] > 0 && c_on[c] == 0) {
                if (c != ec1 && c != ec2) return true;
                if (clue[c] > 1) return true;
            }
        }
        return false;
    }

    bool propagate(bool check_global = true) {
        while (true) {
            while (qv_head < qv_tail || qc_head < qc_tail) {
                if (loop_closed) {
                    // Force all remaining unknown edges to OFF!
                    for (int e = 0; e < NE; ++e) {
                        if (eval[e] == -1 && !set_edge(e, 0)) return false;
                    }
                }
                while (qv_head < qv_tail) {
                    int v = q_v[qv_head++];
                    in_qv[v] = 0;
                    if (v_on[v] > 2) { w_vert[v] += 1.0; return false; }
                    if (v_on[v] == 2) {
                        if (v_unk[v] > 0) {
                            for (int i = 0; i < v_deg_tot[v]; ++i) {
                                int e = v_edges[v][i];
                                if (eval[e] == -1 && !set_edge(e, 0)) return false;
                            }
                        }
                    } else if (v_on[v] == 1) {
                        if (v_unk[v] == 0) { w_vert[v] += 1.0; return false; }
                        if (v_unk[v] == 1) {
                            for (int i = 0; i < v_deg_tot[v]; ++i) {
                                int e = v_edges[v][i];
                                if (eval[e] == -1 && !set_edge(e, 1)) return false;
                            }
                        } else {
                            // Check if any adjacent unknown edge closes a premature loop!
                            int ep = other[v];
                            if (ep != v) {
                                int L = plen[v];
                                for (int i = 0; i < v_deg_tot[v]; ++i) {
                                    int e = v_edges[v][i];
                                    if (eval[e] == -1 && v_nbr[v][i] == ep) {
                                        if (would_be_premature(e, L + 1)) {
                                            if (!set_edge(e, 0)) return false;
                                        }
                                    }
                                }
                            }
                        }
                    } else {  // v_on[v] == 0
                        if (v_unk[v] == 1) {
                            for (int i = 0; i < v_deg_tot[v]; ++i) {
                                int e = v_edges[v][i];
                                if (eval[e] == -1 && !set_edge(e, 0)) return false;
                            }
                        }
                    }
                }
                while (qc_head < qc_tail) {
                    int c = q_c[qc_head++];
                    in_qc[c] = 0;
                    if (!propagate_cell(c)) return false;
                }
            }

            // If DSU merged new cells, scan unknown edges for newly implied parities,
            // and re-check clue cells whose neighbors might now share roots.
            if (dsu_dirty) {
                dsu_dirty = false;
                bool changed = false;
                for (int e = 0; e < NE; ++e) {
                    if (eval[e] != -1) continue;
                    auto r1 = dsu_find(e_c1[e]);
                    auto r2 = dsu_find(e_c2[e]);
                    if (r1.first == r2.first) {
                        if (!set_edge(e, r1.second ^ r2.second)) return false;
                        changed = true;
                    }
                }
                for (int c = 0; c < EXT; ++c) {
                    if (clue[c] >= 0 && c_unk[c] > 0) {
                        push_c(c);
                    }
                }
                if (changed || qv_head < qv_tail || qc_head < qc_tail) continue;
            }
            break;
        }

        if (loop_closed) {
            // Ensure all edges are decided and every clue & vertex is satisfied.
            for (int e = 0; e < NE; ++e) {
                if (eval[e] == -1 && !set_edge(e, 0)) return false;
            }
            for (int v = 0; v < NV; ++v) {
                if (v_on[v] != 0 && v_on[v] != 2) return false;
            }
            for (int c = 0; c < EXT; ++c) {
                if (clue[c] >= 0 && c_on[c] != clue[c]) return false;
            }
            return total_on > 0;
        }

        if (!check_global) return true;

        // Global connectivity pruning #1 (primal):
        // All vertices with v_on > 0 and all clue cells with clue > 0 must be in ONE connected
        // component of usable edges (ON or UNK).
        {
            int seed = -1;
            for (int v = 0; v < NV; ++v) {
                if (v_on[v] > 0) { seed = v; break; }
            }
            if (seed == -1) {
                for (int c = 0; c < EXT; ++c) {
                    if (clue[c] > 0) {
                        for (int k = 0; k < 4; ++k) {
                            int e = c_edges[c][k];
                            if (eval[e] != 0) { seed = e_u[e]; break; }
                        }
                        break;
                    }
                }
            }
            if (seed != -1) {
                uint8_t vis[MAX_V];
                std::memset(vis, 0, NV);
                int bfs[MAX_V];
                int bh = 0, bt = 0;
                vis[seed] = 1;
                bfs[bt++] = seed;
                while (bh < bt) {
                    int u = bfs[bh++];
                    for (int i = 0; i < v_deg_tot[u]; ++i) {
                        int e = v_edges[u][i];
                        if (eval[e] == 0) continue;
                        int nb = v_nbr[u][i];
                        if (!vis[nb]) {
                            vis[nb] = 1;
                            bfs[bt++] = nb;
                        }
                    }
                }
                for (int v = 0; v < NV; ++v) {
                    if (v_on[v] > 0 && !vis[v]) return false;
                }
                for (int c = 0; c < EXT; ++c) {
                    if (clue[c] > 0) {
                        bool touches = false;
                        for (int k = 0; k < 4; ++k) {
                            int e = c_edges[c][k];
                            if (eval[e] != 0 && vis[e_u[e]]) { touches = true; break; }
                        }
                        if (!touches) { w_cell[c] += 1.0; return false; }
                    }
                }
            }
        }

        // Global connectivity pruning #2 (dual inside/outside):
        // - Every known OUTSIDE cell (same parity as EXT) must reach EXT without traversing known INSIDE cells or ON edges.
        // - Every known INSIDE cell (opposite parity to EXT) must be in the same component avoiding known OUTSIDE cells and ON edges.
        {
            auto rext = dsu_find(EXT);
            int8_t color[MAX_C];  // -1 unk, 0 outside, 1 inside
            int first_in = -1, in_cnt = 0;
            for (int c = 0; c < NC; ++c) {
                auto rc = dsu_find(c);
                if (rc.first == rext.first) {
                    color[c] = static_cast<int8_t>(rc.second ^ rext.second);
                    if (color[c] == 1) {
                        if (first_in < 0) first_in = c;
                        ++in_cnt;
                    }
                } else {
                    color[c] = -1;
                }
            }
            // Check OUTSIDE cells reach EXT via non-INSIDE cells and non-ON edges.
            uint8_t vis_out[MAX_C];
            std::memset(vis_out, 0, NC);
            int q[MAX_C];
            int qh = 0, qt = 0;
            vis_out[EXT] = 1;
            q[qt++] = EXT;
            // Border cells adjacent to EXT via non-ON edge
            for (int e = 0; e < NE; ++e) {
                if (eval[e] == 1) continue;
                int a = e_c1[e], b = e_c2[e];
                if (a == EXT && color[b] != 1 && !vis_out[b]) { vis_out[b] = 1; q[qt++] = b; }
                if (b == EXT && color[a] != 1 && !vis_out[a]) { vis_out[a] = 1; q[qt++] = a; }
            }
            while (qh < qt) {
                int c = q[qh++];
                if (c == EXT) continue;
                for (int k = 0; k < 4; ++k) {
                    int e = c_edges[c][k];
                    if (eval[e] == 1) continue;
                    int nb = c_nbr[c][k];
                    if (nb != EXT && !vis_out[nb] && color[nb] != 1) {
                        vis_out[nb] = 1;
                        q[qt++] = nb;
                    }
                }
            }
            for (int c = 0; c < EXT; ++c) {
                if (color[c] == 0 && !vis_out[c]) return false;
            }

            // Check INSIDE cells are connected via non-OUTSIDE cells and non-ON edges.
            if (in_cnt > 1) {
                uint8_t vis_in[MAX_C];
                std::memset(vis_in, 0, NC);
                qh = qt = 0;
                vis_in[first_in] = 1;
                q[qt++] = first_in;
                int seen_in = 1;
                while (qh < qt) {
                    int c = q[qh++];
                    for (int k = 0; k < 4; ++k) {
                        int e = c_edges[c][k];
                        if (eval[e] == 1) continue;
                        int nb = c_nbr[c][k];
                        if (nb != EXT && !vis_in[nb] && color[nb] != 0) {
                            vis_in[nb] = 1;
                            if (color[nb] == 1) ++seen_in;
                            q[qt++] = nb;
                        }
                    }
                }
                if (seen_in < in_cnt) return false;
            }
        }

        return true;
    }

    void reset_queues() {
        qv_head = qv_tail = 0;
        qc_head = qc_tail = 0;
        std::memset(in_qv, 0, NV);
        std::memset(in_qc, 0, NC);
        dsu_dirty = false;
    }

    // Root/shallow failed-literal probing: test e=1 and e=0; if one fails, force the other!
    bool probe_all(int max_rounds) {
        for (int round = 0; round < max_rounds; ++round) {
            bool progress = false;
            for (int e = 0; e < NE; ++e) {
                if (eval[e] != -1) continue;
                bool ok1, ok0;
                {
                    Mark m = mark();
                    reset_queues();
                    ok1 = set_edge(e, 1) && propagate(true);
                    rollback(m);
                }
                if (!ok1) {
                    reset_queues();
                    if (!set_edge(e, 0) || !propagate(true)) return false;
                    progress = true;
                    continue;
                }
                {
                    Mark m = mark();
                    reset_queues();
                    ok0 = set_edge(e, 0) && propagate(true);
                    rollback(m);
                }
                if (!ok0) {
                    reset_queues();
                    if (!set_edge(e, 1) || !propagate(true)) return false;
                    progress = true;
                }
            }
            if (!progress) break;
        }
        return true;
    }

    void dfs(int depth) {
        if (sol_count >= sol_limit) return;
        ++nodes;

        if (loop_closed) {
            // Already validated in propagate().
            ++sol_count;
            return;
        }

        // Check if all edges are decided!
        int best_e = -1;
        double best_score = -1.0;
        for (int e = 0; e < NE; ++e) {
            if (eval[e] != -1) continue;
            double sc = w_edge[e];
            int u = e_u[e], v = e_v[e];
            // Strongly prefer extending open path endpoints (v_on == 1)!
            if (v_on[u] == 1) sc += (v_unk[u] == 2 ? 40.0 : 20.0) + w_vert[u];
            if (v_on[v] == 1) sc += (v_unk[v] == 2 ? 40.0 : 20.0) + w_vert[v];
            // Strongly prefer edges touching unsatisfied clue cells (especially high clue / low unk)!
            int c1 = e_c1[e], c2 = e_c2[e];
            if (c1 != EXT && clue[c1] >= 0) {
                sc += (16.0 / c_unk[c1]) + 2.0 * w_cell[c1] + (clue[c1] == 3 ? 6.0 : 0.0);
            }
            if (c2 != EXT && clue[c2] >= 0) {
                sc += (16.0 / c_unk[c2]) + 2.0 * w_cell[c2] + (clue[c2] == 3 ? 6.0 : 0.0);
            }
            if (sc > best_score) {
                best_score = sc;
                best_e = e;
            }
        }

        if (best_e == -1) {
            // All edges decided without closing a loop => empty loop (invalid) or multiple loops.
            return;
        }

        // Try ON first if extending a path or adjacent to positive clue needing edges, else try ON first anyway
        // (trying ON first helps find solutions quickly when many solutions exist!).
        int first_val = 1;
        {
            int c1 = e_c1[best_e], c2 = e_c2[best_e];
            int need = 0;
            if (c1 != EXT && clue[c1] >= 0) need += (clue[c1] - c_on[c1]);
            if (c2 != EXT && clue[c2] >= 0) need += (clue[c2] - c_on[c2]);
            if (v_on[e_u[best_e]] == 0 && v_on[e_v[best_e]] == 0 && need == 0) {
                first_val = 1;
            }
        }

        int order[2] = {first_val, 1 - first_val};
        for (int k = 0; k < 2; ++k) {
            if (sol_count >= sol_limit) return;
            Mark m = mark();
            reset_queues();
            if (set_edge(best_e, order[k]) && propagate(true)) {
                dfs(depth + 1);
            }
            rollback(m);
        }
    }

    int count_solutions() {
        reset_queues();
        for (int c = 0; c < EXT; ++c) {
            if (clue[c] >= 0) push_c(c);
        }
        for (int v = 0; v < NV; ++v) push_v(v);
        dsu_dirty = true;
        if (!propagate(true)) return 0;
        if (loop_closed) return 1;
        if (!probe_all(3)) return 0;
        if (loop_closed) return 1;
        dfs(0);
        return sol_count;
    }
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FILE* fin = std::fopen(argv[1], "rb");
    if (!fin) finish(0.0);
    int mode = -1;
    if (std::fscanf(fin, "%d", &mode) != 1 || (mode != 0 && mode != 1)) {
        std::fclose(fin);
        finish(0.0);
    }
    std::fclose(fin);

    // Read contestant output (12 lines x 12 chars = ~156 bytes; cap at 4096 bytes).
    FILE* fout = std::fopen(argv[2], "rb");
    if (!fout) finish(0.0);
    char buf[4096];
    size_t got = std::fread(buf, 1, sizeof(buf), fout);
    int extra = std::fgetc(fout);
    std::fclose(fout);
    if (extra != EOF) finish(0.0);

    std::string raw(buf, got);
    if (raw.find('\0') != std::string::npos) finish(0.0);

    // Split into lines (do not strip trailing spaces!).
    std::vector<std::string> lines;
    size_t pos = 0;
    while (pos < raw.size()) {
        size_t nl = raw.find('\n', pos);
        std::string line;
        if (nl == std::string::npos) {
            line = raw.substr(pos);
            pos = raw.size();
        } else {
            line = raw.substr(pos, nl - pos);
            pos = nl + 1;
        }
        if (!line.empty() && line.back() == '\r') line.pop_back();
        lines.push_back(std::move(line));
        if (lines.size() > 12) finish(0.0);
    }

    if (lines.size() != 12) finish(0.0);

    int clues[144];
    int ones = 0;
    char min_digit = (mode == 0) ? '0' : '1';
    for (int r = 0; r < 12; ++r) {
        if (lines[r].size() != 12) finish(0.0);
        for (int c = 0; c < 12; ++c) {
            char tc = TEMPLATE_12[r][c];
            char ch = lines[r][c];
            if (tc == ' ') {
                if (ch != ' ') finish(0.0);
                clues[r * 12 + c] = -1;
            } else {
                if (ch < min_digit || ch > '3') finish(0.0);
                clues[r * 12 + c] = ch - '0';
                if (ch == '1') ++ones;
            }
        }
    }

    SlitherlinkSolver solver;
    solver.init(12, 12, clues, 6);
    int c = solver.count_solutions();

    if (c == 0) finish(0.0);

    double u = static_cast<double>(ones) / 56.0;
    if (c >= 6) {
        finish(1.0 + 9.0 * u);
    } else if (c == 5) {
        finish(10.0 + 10.0 * u);
    } else if (c == 4) {
        finish(20.0 + 10.0 * u);
    } else if (c == 3) {
        finish(30.0 + 10.0 * u);
    } else if (c == 2) {
        finish(40.0 + 10.0 * u);
    } else {  // c == 1
        int E_int = 56 - ones;
        if (E_int == 0) finish(100.0);
        // L = 50 + 50*u <= 60  <=>  50*ones/56 <= 10  <=>  ones <= 11.2  <=>  ones <= 11.
        if (ones <= 11) {
            finish(50.0 + 50.0 * u);
        } else {
            double P = std::min(100.0, 60.0 + std::log(44.8 / static_cast<double>(E_int)));
            finish(P);
        }
    }
}
