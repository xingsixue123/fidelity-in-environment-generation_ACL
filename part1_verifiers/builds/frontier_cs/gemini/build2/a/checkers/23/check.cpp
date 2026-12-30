#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <random>
#include <string>
#include <utility>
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

inline int char_to_id(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'Z') return 10 + (c - 'A');
    if (c >= 'a' && c <= 'z') return 36 + (c - 'a');
    return -1;
}

inline char id_to_char(int id) {
    if (id < 10) return static_cast<char>('0' + id);
    if (id < 36) return static_cast<char>('A' + (id - 10));
    return static_cast<char>('a' + (id - 36));
}

struct Rule {
    uint8_t l1 = 0;
    uint8_t l2 = 0;
    uint8_t s1[3] = {0, 0, 0};
    uint8_t s2[3] = {0, 0, 0};
    bool is_return = false;
};

struct Program {
    std::vector<Rule> rules;
    int16_t rule1[62];
    int16_t rule2[62][62];
    int16_t rule3[62][62][62];
    int empty_rule = -1;

    Program() {
        std::memset(rule1, -1, sizeof(rule1));
        std::memset(rule2, -1, sizeof(rule2));
        std::memset(rule3, -1, sizeof(rule3));
    }

    bool add_rule(const Rule& r) {
        if (empty_rule != -1) return true; // unreachable after empty-LHS rule
        int idx = static_cast<int>(rules.size());
        if (r.l1 == 0) {
            empty_rule = idx;
            rules.push_back(r);
        } else if (r.l1 == 1) {
            if (rule1[r.s1[0]] == -1) {
                rule1[r.s1[0]] = static_cast<int16_t>(idx);
                rules.push_back(r);
            }
        } else if (r.l1 == 2) {
            if (rule2[r.s1[0]][r.s1[1]] == -1) {
                rule2[r.s1[0]][r.s1[1]] = static_cast<int16_t>(idx);
                rules.push_back(r);
            }
        } else {
            if (rule3[r.s1[0]][r.s1[1]][r.s1[2]] == -1) {
                rule3[r.s1[0]][r.s1[1]][r.s1[2]] = static_cast<int16_t>(idx);
                rules.push_back(r);
            }
        }
        return true;
    }
};

// Block-indexed fast A=B virtual machine.
class FastABVM {
    static constexpr int MAX_BLKS = 256;
    static constexpr int BLK_CAP = 140;
    static constexpr int SPLIT_THRESH = 120;
    static constexpr int MERGE_THRESH = 60;
    static constexpr int MAX_RULES = 1000;

    const Program& prog_;
    int num_rules_ = 0;

    uint8_t data_[MAX_BLKS][BLK_CAP];
    int blen_[MAX_BLKS];
    int blk_order_[MAX_BLKS];
    int nb_ = 0;
    int free_stk_[MAX_BLKS];
    int free_top_ = 0;
    int total_len_ = 0;

    // blk_cnt_[r][b] = occurrences of rule r starting in block b
    uint8_t blk_cnt_[MAX_RULES][MAX_BLKS];
    int global_cnt_[MAX_RULES];
    uint64_t active_mask_[16]; // 16 * 64 = 1024 >= 1000 rules

    int alloc_blk() {
        int b = free_stk_[--free_top_];
        blen_[b] = 0;
        return b;
    }

    void free_blk(int b) {
        blen_[b] = 0;
        free_stk_[free_top_++] = b;
    }

    inline void update_rule_cnt(int r, int b, int delta) {
        blk_cnt_[r][b] = static_cast<uint8_t>(static_cast<int>(blk_cnt_[r][b]) + delta);
        int ng = global_cnt_[r] + delta;
        global_cnt_[r] = ng;
        if (delta > 0 && ng == delta) {
            active_mask_[r >> 6] |= (1ULL << (r & 63));
        } else if (delta < 0 && ng == 0) {
            active_mask_[r >> 6] &= ~(1ULL << (r & 63));
        }
    }

    // Advance one character position forward from (oi, p). Returns false if at end.
    inline bool step_fwd(int& oi, int& p) const {
        p++;
        while (oi < nb_ && p >= blen_[blk_order_[oi]]) {
            oi++;
            p = 0;
        }
        return oi < nb_;
    }

    // Advance one character position backward from (oi, p). Returns false if before start.
    inline bool step_bwd(int& oi, int& p) const {
        if (p > 0) {
            p--;
            return true;
        }
        while (oi > 0) {
            oi--;
            int len = blen_[blk_order_[oi]];
            if (len > 0) {
                p = len - 1;
                return true;
            }
        }
        return false;
    }

    inline void get_three(int oi, int p, int& c0, int& c1, int& c2) const {
        int b = blk_order_[oi];
        c0 = data_[b][p];
        c1 = -1;
        c2 = -1;
        int oi1 = oi, p1 = p;
        if (step_fwd(oi1, p1)) {
            c1 = data_[blk_order_[oi1]][p1];
            int oi2 = oi1, p2 = p1;
            if (step_fwd(oi2, p2)) {
                c2 = data_[blk_order_[oi2]][p2];
            }
        }
    }

    inline void add_pos_contrib(int oi, int p, int delta) {
        int b = blk_order_[oi];
        int c0, c1, c2;
        get_three(oi, p, c0, c1, c2);
        int r1 = prog_.rule1[c0];
        if (r1 != -1) update_rule_cnt(r1, b, delta);
        if (c1 != -1) {
            int r2 = prog_.rule2[c0][c1];
            if (r2 != -1) update_rule_cnt(r2, b, delta);
            if (c2 != -1) {
                int r3 = prog_.rule3[c0][c1][c2];
                if (r3 != -1) update_rule_cnt(r3, b, delta);
            }
        }
    }

    inline void move_pos_blk(int oi, int p, int old_b, int new_b) {
        int c0, c1, c2;
        get_three(oi, p, c0, c1, c2);
        int r1 = prog_.rule1[c0];
        if (r1 != -1) {
            blk_cnt_[r1][old_b]--;
            blk_cnt_[r1][new_b]++;
        }
        if (c1 != -1) {
            int r2 = prog_.rule2[c0][c1];
            if (r2 != -1) {
                blk_cnt_[r2][old_b]--;
                blk_cnt_[r2][new_b]++;
            }
            if (c2 != -1) {
                int r3 = prog_.rule3[c0][c1][c2];
                if (r3 != -1) {
                    blk_cnt_[r3][old_b]--;
                    blk_cnt_[r3][new_b]++;
                }
            }
        }
    }

    void split_block(int oi) {
        int b = blk_order_[oi];
        int len = blen_[b];
        int mid = len / 2;
        int b2 = alloc_blk();
        int rlen = len - mid;

        // First move rule counts for positions [mid..len-1] from b to b2 while string is intact.
        for (int p = mid; p < len; ++p) {
            move_pos_blk(oi, p, b, b2);
        }

        std::memcpy(data_[b2], data_[b] + mid, static_cast<size_t>(rlen));
        blen_[b] = mid;
        blen_[b2] = rlen;

        std::memmove(blk_order_ + oi + 2, blk_order_ + oi + 1,
                     static_cast<size_t>(nb_ - oi - 1) * sizeof(int));
        blk_order_[oi + 1] = b2;
        nb_++;
    }

    void merge_blocks(int oi) {
        // Merge blk_order_[oi] and blk_order_[oi + 1] into blk_order_[oi].
        int b1 = blk_order_[oi];
        int b2 = blk_order_[oi + 1];
        int len2 = blen_[b2];
        for (int p = 0; p < len2; ++p) {
            move_pos_blk(oi + 1, p, b2, b1);
        }
        std::memcpy(data_[b1] + blen_[b1], data_[b2], static_cast<size_t>(len2));
        blen_[b1] += len2;

        std::memmove(blk_order_ + oi + 1, blk_order_ + oi + 2,
                     static_cast<size_t>(nb_ - oi - 2) * sizeof(int));
        nb_--;
        free_blk(b2);
    }

    inline int first_active_rule() const {
        for (int w = 0; w < 16; ++w) {
            if (active_mask_[w]) {
                return (w << 6) + __builtin_ctzll(active_mask_[w]);
            }
        }
        return -1;
    }

    bool find_match_in_block(int oi, const Rule& rule, int& out_p) const {
        int b = blk_order_[oi];
        int len = blen_[b];
        if (rule.l1 == 1) {
            uint8_t t0 = rule.s1[0];
            for (int p = 0; p < len; ++p) {
                if (data_[b][p] == t0) {
                    out_p = p;
                    return true;
                }
            }
            return false;
        }
        if (rule.l1 == 2) {
            uint8_t t0 = rule.s1[0], t1 = rule.s1[1];
            for (int p = 0; p + 1 < len; ++p) {
                if (data_[b][p] == t0 && data_[b][p + 1] == t1) {
                    out_p = p;
                    return true;
                }
            }
            if (len > 0 && data_[b][len - 1] == t0) {
                int oi1 = oi, p1 = len - 1;
                if (step_fwd(oi1, p1) && data_[blk_order_[oi1]][p1] == t1) {
                    out_p = len - 1;
                    return true;
                }
            }
            return false;
        }
        // rule.l1 == 3
        uint8_t t0 = rule.s1[0], t1 = rule.s1[1], t2 = rule.s1[2];
        for (int p = 0; p + 2 < len; ++p) {
            if (data_[b][p] == t0 && data_[b][p + 1] == t1 && data_[b][p + 2] == t2) {
                out_p = p;
                return true;
            }
        }
        int start = std::max(0, len - 2);
        for (int p = start; p < len; ++p) {
            if (data_[b][p] == t0) {
                int c0, c1, c2;
                get_three(oi, p, c0, c1, c2);
                if (c1 == t1 && c2 == t2) {
                    out_p = p;
                    return true;
                }
            }
        }
        return false;
    }

    void init_string(const std::string& s) {
        std::memset(blk_cnt_, 0, sizeof(uint8_t) * MAX_BLKS * static_cast<size_t>(num_rules_));
        std::memset(global_cnt_, 0, sizeof(int) * static_cast<size_t>(num_rules_));
        std::memset(active_mask_, 0, sizeof(active_mask_));

        free_top_ = MAX_BLKS;
        for (int i = 0; i < MAX_BLKS; ++i) {
            free_stk_[i] = MAX_BLKS - 1 - i;
            blen_[i] = 0;
        }
        nb_ = 0;
        total_len_ = static_cast<int>(s.size());

        if (s.empty()) {
            int b = alloc_blk();
            blk_order_[0] = b;
            nb_ = 1;
        } else {
            size_t pos = 0;
            while (pos < s.size()) {
                int b = alloc_blk();
                size_t take = std::min<size_t>(64, s.size() - pos);
                for (size_t i = 0; i < take; ++i) {
                    data_[b][i] = static_cast<uint8_t>(char_to_id(s[pos + i]));
                }
                blen_[b] = static_cast<int>(take);
                blk_order_[nb_++] = b;
                pos += take;
            }
        }

        if (prog_.empty_rule != -1) {
            active_mask_[prog_.empty_rule >> 6] |= (1ULL << (prog_.empty_rule & 63));
        }

        for (int oi = 0; oi < nb_; ++oi) {
            int len = blen_[blk_order_[oi]];
            for (int p = 0; p < len; ++p) {
                add_pos_contrib(oi, p, +1);
            }
        }
    }

    std::string extract_string() const {
        std::string res;
        res.reserve(static_cast<size_t>(total_len_));
        for (int oi = 0; oi < nb_; ++oi) {
            int b = blk_order_[oi];
            for (int p = 0; p < blen_[b]; ++p) {
                res.push_back(id_to_char(data_[b][p]));
            }
        }
        return res;
    }

public:
    explicit FastABVM(const Program& prog)
        : prog_(prog), num_rules_(static_cast<int>(prog.rules.size())) {}

    // Returns true if finished within limits, false if exec_limit or len_limit exceeded.
    bool run(const std::string& input, long long exec_limit, int len_limit,
             std::string& out_str, long long& exec_count) {
        init_string(input);
        exec_count = 0;

        while (true) {
            int r = first_active_rule();
            if (r == -1) {
                out_str = extract_string();
                return true;
            }
            exec_count++;
            if (exec_count > exec_limit) return false;

            const Rule& rule = prog_.rules[r];
            if (rule.is_return) {
                out_str.clear();
                for (int i = 0; i < rule.l2; ++i) out_str.push_back(id_to_char(rule.s2[i]));
                return true;
            }

            int new_total_len = total_len_ - static_cast<int>(rule.l1) + static_cast<int>(rule.l2);
            if (new_total_len > len_limit) return false;

            // Find leftmost match (oi, p)
            int oi = 0, p = 0;
            if (rule.l1 > 0) {
                const uint8_t* row = blk_cnt_[r];
                int found_oi = -1;
                for (int i = 0; i < nb_; ++i) {
                    if (row[blk_order_[i]] > 0) {
                        found_oi = i;
                        break;
                    }
                }
                if (found_oi == -1) return false; // should never happen
                oi = found_oi;
                if (!find_match_in_block(oi, rule, p)) return false; // should never happen
            }

            // Collect positions to decrement BEFORE edit: up to 2 before (oi, p) and the l1 matched positions.
            int p_oi[5], p_pos[5], n_before = 0;
            {
                int toi = oi, tp = p;
                if (step_bwd(toi, tp)) {
                    int toi2 = toi, tp2 = tp;
                    if (step_bwd(toi2, tp2)) {
                        p_oi[n_before] = toi2;
                        p_pos[n_before] = tp2;
                        n_before++;
                    }
                    p_oi[n_before] = toi;
                    p_pos[n_before] = tp;
                    n_before++;
                }
                int moi = oi, mp = p;
                for (int k = 0; k < rule.l1; ++k) {
                    p_oi[n_before] = moi;
                    p_pos[n_before] = mp;
                    n_before++;
                    if (k + 1 < rule.l1) step_fwd(moi, mp);
                }
            }
            for (int i = 0; i < n_before; ++i) {
                add_pos_contrib(p_oi[i], p_pos[i], -1);
            }

            // Perform deletion of l1 chars starting at (oi, p).
            int del_rem = rule.l1;
            int coi = oi, cp = p;
            while (del_rem > 0) {
                int cb = blk_order_[coi];
                int avail = blen_[cb] - cp;
                int take = std::min(del_rem, avail);
                if (take > 0) {
                    std::memmove(data_[cb] + cp, data_[cb] + cp + take,
                                 static_cast<size_t>(avail - take));
                    blen_[cb] -= take;
                    del_rem -= take;
                }
                if (del_rem > 0) {
                    coi++;
                    cp = 0;
                }
            }

            // Insert l2 chars at (oi, p) in blk_order_[oi].
            if (rule.l2 > 0) {
                int b = blk_order_[oi];
                int tail = blen_[b] - p;
                if (tail > 0) {
                    std::memmove(data_[b] + p + rule.l2, data_[b] + p, static_cast<size_t>(tail));
                }
                for (int k = 0; k < rule.l2; ++k) {
                    data_[b][p + k] = rule.s2[k];
                }
                blen_[b] += rule.l2;
            }
            total_len_ = new_total_len;

            // Remove any emptied blocks among [oi .. min(nb_-1, oi+2)] while keeping at least 1 block.
            int check_end = std::min(nb_ - 1, oi + 2);
            for (int i = check_end; i >= oi; --i) {
                if (nb_ > 1 && blen_[blk_order_[i]] == 0) {
                    int eb = blk_order_[i];
                    std::memmove(blk_order_ + i, blk_order_ + i + 1,
                                 static_cast<size_t>(nb_ - i - 1) * sizeof(int));
                    nb_--;
                    free_blk(eb);
                }
            }

            // Determine anchor position right after the edit (first inserted char, or char after deletion).
            int aoi = oi, ap = p;
            if (total_len_ > 0) {
                if (aoi >= nb_) {
                    aoi = nb_ - 1;
                    ap = blen_[blk_order_[aoi]]; // one past end
                } else if (ap > blen_[blk_order_[aoi]]) {
                    ap = blen_[blk_order_[aoi]];
                }

                // Increment contributions for up to 2 positions before (aoi, ap) and the l2 newly inserted chars.
                int add_oi[5], add_p[5], n_after = 0;
                {
                    int toi = aoi, tp = ap;
                    if (step_bwd(toi, tp)) {
                        int toi2 = toi, tp2 = tp;
                        if (step_bwd(toi2, tp2)) {
                            add_oi[n_after] = toi2;
                            add_p[n_after] = tp2;
                            n_after++;
                        }
                        add_oi[n_after] = toi;
                        add_p[n_after] = tp;
                        n_after++;
                    }
                    if (rule.l2 > 0) {
                        int ioi = aoi, ip = ap;
                        for (int k = 0; k < rule.l2; ++k) {
                            add_oi[n_after] = ioi;
                            add_p[n_after] = ip;
                            n_after++;
                            if (k + 1 < rule.l2) step_fwd(ioi, ip);
                        }
                    }
                }
                for (int i = 0; i < n_after; ++i) {
                    add_pos_contrib(add_oi[i], add_p[i], +1);
                }
            }

            // Local rebalance around oi.
            if (oi < nb_ && blen_[blk_order_[oi]] >= SPLIT_THRESH) {
                split_block(oi);
            }
            if (oi < nb_ && oi + 1 < nb_ &&
                blen_[blk_order_[oi]] + blen_[blk_order_[oi + 1]] <= MERGE_THRESH) {
                merge_blocks(oi);
            }
            if (oi > 0 && oi < nb_ &&
                blen_[blk_order_[oi - 1]] + blen_[blk_order_[oi]] <= MERGE_THRESH) {
                merge_blocks(oi - 1);
            }
        }
    }
};

struct Subcase {
    std::string input; // s + "S" + t
    bool ans;          // true if t is substring of s
};

std::string rand_str(std::mt19937_64& rng, int len, int alpha) {
    std::string s(static_cast<size_t>(len), 'a');
    for (int i = 0; i < len; ++i) {
        s[i] = static_cast<char>('a' + (rng() % static_cast<uint64_t>(alpha)));
    }
    return s;
}

int rand_range(std::mt19937_64& rng, int lo, int hi) {
    return lo + static_cast<int>(rng() % static_cast<uint64_t>(hi - lo + 1));
}

std::vector<Subcase> generate_subcases(uint64_t tid) {
    uint64_t seed = tid * 0x9e3779b97f4a7c15ULL ^ 0x517cc1b727220a95ULL;
    std::mt19937_64 rng(seed);
    std::vector<Subcase> cases;
    cases.reserve(16);

    auto push = [&](const std::string& s, const std::string& t) {
        bool ok = (s.find(t) != std::string::npos);
        cases.push_back({s + "S" + t, ok});
    };

    // 1. Minimal YES (L=3)
    {
        char c = static_cast<char>('a' + (rng() % 3));
        push(std::string(1, c), std::string(1, c));
    }
    // 2. Minimal NO (L=3)
    {
        int c1 = static_cast<int>(rng() % 3);
        int c2 = (c1 + 1 + static_cast<int>(rng() % 2)) % 3;
        push(std::string(1, static_cast<char>('a' + c1)),
             std::string(1, static_cast<char>('a' + c2)));
    }
    // 3. |s| < |t| (NO)
    {
        int ls = rand_range(rng, 3, 12);
        int lt = ls + rand_range(rng, 1, 8);
        push(rand_str(rng, ls, 3), rand_str(rng, lt, 3));
    }
    // 4. |s| == |t| exact match (YES)
    {
        int len = rand_range(rng, 5, 16);
        std::string s = rand_str(rng, len, 3);
        push(s, s);
    }
    // 5. |s| == |t| single-char difference (NO)
    {
        int len = rand_range(rng, 5, 16);
        std::string s = rand_str(rng, len, 3);
        std::string t = s;
        int pos = (rng() % 3 == 0) ? 0 : (rng() % 2 == 0 ? len - 1 : rand_range(rng, 0, len - 1));
        t[pos] = static_cast<char>('a' + ((t[pos] - 'a' + 1 + static_cast<int>(rng() % 2)) % 3));
        push(s, t);
    }
    // 6. All same character (YES)
    {
        char c = static_cast<char>('a' + (rng() % 3));
        int ls = rand_range(rng, 10, 24);
        int lt = rand_range(rng, 4, ls);
        push(std::string(ls, c), std::string(lt, c));
    }
    // 7. Match at boundary (prefix or suffix only) (YES)
    {
        int ls = rand_range(rng, 18, 30);
        int lt = rand_range(rng, 5, 10);
        std::string s = rand_str(rng, ls, 3);
        bool at_end = (rng() & 1) != 0;
        std::string t = at_end ? s.substr(ls - lt, lt) : s.substr(0, lt);
        push(s, t);
    }
    // 8. Small near-match differing at 1 char (NO)
    {
        int ls = rand_range(rng, 20, 35);
        int lt = rand_range(rng, 6, 12);
        std::string s = rand_str(rng, ls, 2);
        std::string t = s.substr(rand_range(rng, 0, ls - lt), lt);
        for (int tries = 0; tries < 20; ++tries) {
            std::string cand = t;
            int p = rand_range(rng, 0, lt - 1);
            cand[p] = (cand[p] == 'a') ? 'b' : 'a';
            if (s.find(cand) == std::string::npos) {
                t = cand;
                break;
            }
        }
        if (s.find(t) != std::string::npos) t.back() = 'c';
        push(s, t);
    }
    // 9. Medium binary planted match (YES)
    {
        int ls = rand_range(rng, 90, 140);
        int lt = rand_range(rng, 14, 28);
        std::string s = rand_str(rng, ls, 2);
        std::string t = rand_str(rng, lt, 2);
        int pos = rand_range(rng, 0, ls - lt);
        s.replace(pos, lt, t);
        push(s, t);
    }
    // 10. Medium binary non-match (NO)
    {
        int ls = rand_range(rng, 90, 140);
        int lt = rand_range(rng, 12, 24);
        std::string s = rand_str(rng, ls, 2);
        std::string t = rand_str(rng, lt, 2);
        if (s.find(t) != std::string::npos) t[lt / 2] = 'c';
        push(s, t);
    }
    // 11. Medium periodic / KMP killer (NO)
    {
        int k = rand_range(rng, 5, 11);
        std::string blk(k, 'a');
        blk.push_back('b');
        std::string s;
        while (static_cast<int>(s.size()) + k + 1 <= 180) s += blk;
        s += std::string(k, 'a');
        std::string t;
        int reps = rand_range(rng, 2, 4);
        for (int i = 0; i < reps; ++i) t += blk;
        t += std::string(k + 1, 'a'); // requires k+1 consecutive 'a's, never occurs!
        push(s, t);
    }
    // 12. Medium periodic / KMP killer matching at very end (YES)
    {
        int k = rand_range(rng, 5, 11);
        std::string blk(k, 'a');
        blk.push_back('b');
        std::string s;
        while (static_cast<int>(s.size()) + k + 1 <= 165) s += blk;
        s += std::string(k, 'a');
        s.push_back('c');
        std::string t;
        int reps = rand_range(rng, 2, 4);
        for (int i = 0; i < reps; ++i) t += blk;
        t += std::string(k, 'a');
        t.push_back('c');
        push(s, t);
    }
    // 13. Large random 3-char planted (YES)
    {
        int ls = rand_range(rng, 380, 480);
        int lt = rand_range(rng, 140, 220);
        std::string s = rand_str(rng, ls, 3);
        std::string t = rand_str(rng, lt, 3);
        int pos = rand_range(rng, 0, ls - lt);
        s.replace(pos, lt, t);
        push(s, t);
    }
    // 14. Large random 3-char near-match (NO)
    {
        int ls = rand_range(rng, 420, 520);
        int lt = rand_range(rng, 150, 230);
        std::string s = rand_str(rng, ls, 3);
        int pos = rand_range(rng, 0, ls - lt);
        std::string t = s.substr(pos, lt);
        int mpos = (rng() & 1) ? (lt - 1) : (lt / 2);
        t[mpos] = static_cast<char>('a' + ((t[mpos] - 'a' + 1) % 3));
        if (s.find(t) != std::string::npos) {
            t[0] = static_cast<char>('a' + ((t[0] - 'a' + 1) % 3));
        }
        push(s, t);
    }
    // 15. Max-length L=1000 periodic-with-tail match at end (YES)
    {
        int lt = rand_range(rng, 180, 320);
        int ls = 999 - lt;
        int k = rand_range(rng, 6, 14);
        std::string s;
        s.reserve(ls);
        while (static_cast<int>(s.size()) < ls - 1) {
            s.push_back((static_cast<int>(s.size()) % (k + 1) == k) ? 'b' : 'a');
        }
        s.push_back('c');
        std::string t = s.substr(ls - lt, lt);
        push(s, t);
    }
    // 16. Max-length L=1000 periodic trap (NO)
    {
        int lt = rand_range(rng, 180, 320);
        int ls = 999 - lt;
        int k = rand_range(rng, 6, 14);
        std::string s;
        s.reserve(ls);
        while (static_cast<int>(s.size()) < ls) {
            s.push_back((static_cast<int>(s.size()) % (k + 1) == k) ? 'b' : 'a');
        }
        std::string t = s.substr(ls - lt, lt);
        t.back() = 'c'; // 'c' never appears in s, forces full partial prefix matches!
        push(s, t);
    }

    return cases;
}

bool read_tid(std::FILE* fin, uint64_t& out) {
    char buf[64];
    size_t n = std::fread(buf, 1, sizeof(buf) - 1, fin);
    buf[n] = '\0';
    size_t i = 0;
    while (i < n && (buf[i] == ' ' || buf[i] == '\n' || buf[i] == '\r' || buf[i] == '\t')) i++;
    if (i >= n) return false;
    uint64_t val = 0;
    size_t digits = 0;
    while (i < n && buf[i] >= '0' && buf[i] <= '9') {
        if (digits >= 12) return false;
        val = val * 10ULL + static_cast<uint64_t>(buf[i] - '0');
        digits++;
        i++;
    }
    if (digits == 0) return false;
    out = val;
    return true;
}

bool parse_program(std::FILE* fout, Program& prog) {
    static constexpr size_t BUF_SZ = 1 << 16;
    unsigned char buf[BUF_SZ];
    size_t bpos = 0, blen = 0;
    auto next_byte = [&]() -> int {
        if (bpos >= blen) {
            blen = std::fread(buf, 1, BUF_SZ, fout);
            bpos = 0;
            if (blen == 0) return -1;
        }
        return buf[bpos++];
    };

    int total_lines = 0;
    int rule_count = 0;
    while (true) {
        char line[64];
        int llen = 0;
        int c = next_byte();
        if (c == -1) break;
        while (c != -1 && c != '\n') {
            if (c == 0 || llen >= 32) return false;
            line[llen++] = static_cast<char>(c);
            c = next_byte();
        }
        if (++total_lines > 5000) return false;
        if (llen > 0 && line[llen - 1] == '\r') llen--;
        if (llen == 0) continue; // skip empty lines
        line[llen] = '\0';

        if (++rule_count > 1000) return false;

        // Find exact single '='
        int eq_pos = -1;
        for (int i = 0; i < llen; ++i) {
            if (line[i] == '=') {
                if (eq_pos != -1) return false;
                eq_pos = i;
            }
        }
        if (eq_pos == -1) return false;

        int l1 = eq_pos;
        if (l1 > 3) return false;

        Rule rule;
        rule.l1 = static_cast<uint8_t>(l1);
        for (int i = 0; i < l1; ++i) {
            int id = char_to_id(line[i]);
            if (id < 0) return false;
            rule.s1[i] = static_cast<uint8_t>(id);
        }

        int rstart = eq_pos + 1;
        int rlen = llen - rstart;
        if (rlen >= 8 && std::memcmp(line + rstart, "(return)", 8) == 0) {
            rule.is_return = true;
            rstart += 8;
            rlen -= 8;
        }
        if (rlen > 3) return false;
        rule.l2 = static_cast<uint8_t>(rlen);
        for (int i = 0; i < rlen; ++i) {
            int id = char_to_id(line[rstart + i]);
            if (id < 0) return false;
            rule.s2[i] = static_cast<uint8_t>(id);
        }

        prog.add_rule(rule);
    }

    return true;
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

    uint64_t tid = 0;
    if (!read_tid(fin, tid)) fail();
    std::fclose(fin);

    Program prog;
    if (!parse_program(fout, prog)) fail();
    std::fclose(fout);

    std::vector<Subcase> cases = generate_subcases(tid);
    FastABVM vm(prog);

    double sum_pts = 0.0;
    for (const auto& sc : cases) {
        long long L = static_cast<long long>(sc.input.size());
        long long C = std::max(2LL * L * L, 50LL);
        long long exec_limit = 2LL * C;
        int len_limit = static_cast<int>(2LL * (2LL * L + 10LL));

        std::string out_str;
        long long E = 0;
        if (!vm.run(sc.input, exec_limit, len_limit, out_str, E)) {
            fail();
        }
        const char* expected = sc.ans ? "1" : "0";
        if (out_str != expected) {
            fail();
        }

        double p = 0.0;
        if (E == 0) {
            p = 100.0;
        } else if (E >= C) {
            p = 60.0 * std::max(0.0, static_cast<double>(2LL * C - E) / static_cast<double>(C));
        } else {
            double r = static_cast<double>(C) / static_cast<double>(E);
            p = std::min(100.0, 60.0 + std::log(r));
        }
        sum_pts += p;
    }

    double avg_pts = sum_pts / static_cast<double>(cases.size());
    finish(avg_pts);
}
