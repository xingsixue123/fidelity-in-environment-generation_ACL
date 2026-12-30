#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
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

static inline int char_to_id(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'Z') return 10 + (c - 'A');
    if (c >= 'a' && c <= 'z') return 36 + (c - 'a');
    return -1;
}

static inline char id_to_char(uint8_t id) {
    if (id < 10) return static_cast<char>('0' + id);
    if (id < 36) return static_cast<char>('A' + (id - 10));
    return static_cast<char>('a' + (id - 36));
}

struct Rule {
    uint8_t lhs[3];
    uint8_t rhs[3];
    uint8_t len1;
    uint8_t len2;
    bool is_ret;
};

class ABProgram {
public:
    bool parse_file(const char* path) {
        FILE* fp = std::fopen(path, "rb");
        if (!fp) return false;

        // Max valid program: <= 1000 lines, each <= 16 bytes => ~16KB. Cap at 1MB.
        constexpr size_t MAX_READ = 1ULL << 20;
        std::string raw;
        raw.reserve(4096);
        char buf[1 << 14];
        while (true) {
            size_t got = std::fread(buf, 1, sizeof(buf), fp);
            if (got == 0) break;
            if (raw.size() + got > MAX_READ) {
                std::fclose(fp);
                return false;
            }
            raw.append(buf, got);
        }
        std::fclose(fp);

        if (raw.find('\0') != std::string::npos) return false;

        // Split into lines.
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
            if (lines.size() > 1000) return false;
        }

        if (lines.empty() || lines.size() > 1000) return false;

        rule0_ = -1;
        std::fill(std::begin(rule1_), std::end(rule1_), -1);
        std::memset(rule2_, -1, sizeof(rule2_));
        std::memset(rule3_, -1, sizeof(rule3_));
        rules_.clear();

        for (const std::string& line : lines) {
            size_t eq = line.find('=');
            if (eq == std::string::npos) return false;
            if (line.find('=', eq + 1) != std::string::npos) return false;

            std::string lhs_s = line.substr(0, eq);
            std::string rhs_s = line.substr(eq + 1);
            bool is_ret = false;
            if (rhs_s.size() >= 8 && rhs_s.compare(0, 8, "(return)") == 0) {
                is_ret = true;
                rhs_s = rhs_s.substr(8);
            }

            if (lhs_s.size() > 3 || rhs_s.size() > 3) return false;

            Rule r{};
            r.len1 = static_cast<uint8_t>(lhs_s.size());
            r.len2 = static_cast<uint8_t>(rhs_s.size());
            r.is_ret = is_ret;
            for (size_t i = 0; i < lhs_s.size(); ++i) {
                int id = char_to_id(lhs_s[i]);
                if (id < 0) return false;
                r.lhs[i] = static_cast<uint8_t>(id);
            }
            for (size_t i = 0; i < rhs_s.size(); ++i) {
                int id = char_to_id(rhs_s[i]);
                if (id < 0) return false;
                r.rhs[i] = static_cast<uint8_t>(id);
            }

            // Register first rule with this lhs (later rules with identical lhs are shadowed).
            int16_t* slot = nullptr;
            if (r.len1 == 0) slot = &rule0_;
            else if (r.len1 == 1) slot = &rule1_[r.lhs[0]];
            else if (r.len1 == 2) slot = &rule2_[r.lhs[0]][r.lhs[1]];
            else slot = &rule3_[r.lhs[0]][r.lhs[1]][r.lhs[2]];

            if (*slot == -1) {
                int16_t rid = static_cast<int16_t>(rules_.size());
                *slot = rid;
                rules_.push_back(r);
            }
        }
        return true;
    }

    struct SimResult {
        bool ok;  // false if step limit or length limit exceeded
        long long steps;
        std::string output;
    };

    SimResult simulate(const std::string& input, long long max_steps, int max_len) const {
        int R = static_cast<int>(rules_.size());
        if (static_cast<int>(input.size()) > max_len) {
            return {false, 0, ""};
        }

        // Convert input to IDs.
        std::vector<uint8_t> flat;
        flat.reserve(max_len + 16);
        for (char c : input) {
            int id = char_to_id(c);
            if (id < 0) return {false, 0, ""};
            flat.push_back(static_cast<uint8_t>(id));
        }

        // Chunked state: MAX_CHUNKS = 64, target chunk size = 128, max chunk size = 240.
        constexpr int MAX_CHUNKS = 64;
        constexpr int TARGET_SZ = 128;
        constexpr int MAX_SZ = 240;

        uint8_t data[MAX_CHUNKS][256];
        int sz[MAX_CHUNKS];
        int num_chunks = 0;
        int total_len = static_cast<int>(flat.size());

        // Per-chunk rule counts and bitmasks.
        std::vector<uint8_t> chunk_cnt(static_cast<size_t>(MAX_CHUNKS) * R, 0);
        std::vector<uint64_t> chunk_has(R, 0);
        std::vector<int> global_cnt(R, 0);
        uint64_t active_mask[16];
        std::memset(active_mask, 0, sizeof(active_mask));

        auto add_rule_occ = [&](int c, int rid, int delta) {
            uint8_t& cc = chunk_cnt[static_cast<size_t>(c) * R + rid];
            if (delta > 0) {
                if (cc == 0) chunk_has[rid] |= (1ULL << c);
                ++cc;
                if (global_cnt[rid] == 0) active_mask[rid >> 6] |= (1ULL << (rid & 63));
                ++global_cnt[rid];
            } else {
                --cc;
                if (cc == 0) chunk_has[rid] &= ~(1ULL << c);
                --global_cnt[rid];
                if (global_cnt[rid] == 0) active_mask[rid >> 6] &= ~(1ULL << (rid & 63));
            }
        };

        auto next_pos = [&](int& c, int& off) -> bool {
            ++off;
            while (c < num_chunks && off >= sz[c]) {
                off -= sz[c];
                ++c;
            }
            return c < num_chunks;
        };

        auto prev_pos = [&](int& c, int& off) -> bool {
            --off;
            while (off < 0) {
                --c;
                if (c < 0) return false;
                off += sz[c];
            }
            return true;
        };

        auto update_pos_substrings = [&](int c, int off, int delta) {
            uint8_t a = data[c][off];
            int16_t r1 = rule1_[a];
            if (r1 >= 0) add_rule_occ(c, r1, delta);

            int c2 = c, o2 = off;
            if (!next_pos(c2, o2)) return;
            uint8_t b = data[c2][o2];
            int16_t r2 = rule2_[a][b];
            if (r2 >= 0) add_rule_occ(c, r2, delta);

            int c3 = c2, o3 = o2;
            if (!next_pos(c3, o3)) return;
            uint8_t d = data[c3][o3];
            int16_t r3 = rule3_[a][b][d];
            if (r3 >= 0) add_rule_occ(c, r3, delta);
        };

        auto rebuild_from_chunks = [&](bool initial) {
            if (!initial) {
                flat.clear();
                for (int c = 0; c < num_chunks; ++c) {
                    flat.insert(flat.end(), data[c], data[c] + sz[c]);
                }
            }
            total_len = static_cast<int>(flat.size());
            if (total_len == 0) {
                num_chunks = 1;
                sz[0] = 0;
            } else {
                num_chunks = 0;
                int p = 0;
                while (p < total_len) {
                    int take = std::min(TARGET_SZ, total_len - p);
                    std::memcpy(data[num_chunks], flat.data() + p, take);
                    sz[num_chunks] = take;
                    p += take;
                    ++num_chunks;
                }
            }
            std::memset(chunk_cnt.data(), 0, static_cast<size_t>(num_chunks) * R);
            std::fill(chunk_has.begin(), chunk_has.end(), 0ULL);
            std::fill(global_cnt.begin(), global_cnt.end(), 0);
            std::memset(active_mask, 0, sizeof(active_mask));

            if (rule0_ >= 0) {
                global_cnt[rule0_] = 1;
                active_mask[rule0_ >> 6] |= (1ULL << (rule0_ & 63));
            }
            for (int c = 0; c < num_chunks; ++c) {
                for (int off = 0; off < sz[c]; ++off) {
                    update_pos_substrings(c, off, +1);
                }
            }
        };

        rebuild_from_chunks(true);

        int num_words = (R + 63) >> 6;
        long long steps = 0;

        while (true) {
            int rid = -1;
            for (int w = 0; w < num_words; ++w) {
                if (active_mask[w]) {
                    rid = (w << 6) + __builtin_ctzll(active_mask[w]);
                    break;
                }
            }
            if (rid < 0) break;  // Halted normally.

            ++steps;
            if (steps > max_steps) return {false, steps, ""};

            const Rule& rule = rules_[rid];
            if (rule.is_ret) {
                if (rule.len2 > max_len) return {false, steps, ""};
                std::string out_s;
                out_s.reserve(rule.len2);
                for (int i = 0; i < rule.len2; ++i) out_s.push_back(id_to_char(rule.rhs[i]));
                return {true, steps, std::move(out_s)};
            }

            int new_total = total_len - rule.len1 + rule.len2;
            if (new_total > max_len) return {false, steps, ""};

            // Locate leftmost occurrence (c, off).
            int c = 0, off = 0;
            if (rule.len1 == 0) {
                c = 0;
                off = 0;
            } else {
                uint64_t ch_mask = chunk_has[rid];
                c = __builtin_ctzll(ch_mask);
                bool found = false;
                if (rule.len1 == 1) {
                    uint8_t a0 = rule.lhs[0];
                    for (int i = 0; i < sz[c]; ++i) {
                        if (data[c][i] == a0) {
                            off = i;
                            found = true;
                            break;
                        }
                    }
                } else if (rule.len1 == 2) {
                    uint8_t a0 = rule.lhs[0], a1 = rule.lhs[1];
                    int lim = sz[c] - 1;
                    for (int i = 0; i < lim; ++i) {
                        if (data[c][i] == a0 && data[c][i + 1] == a1) {
                            off = i;
                            found = true;
                            break;
                        }
                    }
                    if (!found && lim >= 0 && data[c][lim] == a0 && c + 1 < num_chunks && data[c + 1][0] == a1) {
                        off = lim;
                        found = true;
                    }
                } else {
                    uint8_t a0 = rule.lhs[0], a1 = rule.lhs[1], a2 = rule.lhs[2];
                    int lim = sz[c] - 2;
                    for (int i = 0; i < lim; ++i) {
                        if (data[c][i] == a0 && data[c][i + 1] == a1 && data[c][i + 2] == a2) {
                            off = i;
                            found = true;
                            break;
                        }
                    }
                    if (!found) {
                        for (int i = std::max(0, lim); i < sz[c]; ++i) {
                            if (data[c][i] != a0) continue;
                            int c2 = c, o2 = i;
                            if (!next_pos(c2, o2) || data[c2][o2] != a1) continue;
                            int c3 = c2, o3 = o2;
                            if (!next_pos(c3, o3) || data[c3][o3] != a2) continue;
                            off = i;
                            found = true;
                            break;
                        }
                    }
                }
                if (!found) return {false, steps, ""};  // Should never happen.
            }

            // Collect up to 2 positions before (c, off).
            int prev_c[2], prev_o[2];
            int prev_n = 0;
            {
                int pc = c, po = off;
                if (prev_pos(pc, po)) {
                    prev_c[prev_n] = pc;
                    prev_o[prev_n] = po;
                    ++prev_n;
                    if (prev_pos(pc, po)) {
                        prev_c[prev_n] = pc;
                        prev_o[prev_n] = po;
                        ++prev_n;
                    }
                }
            }

            // Remove substrings starting at prev positions and deleted positions.
            for (int i = 0; i < prev_n; ++i) {
                update_pos_substrings(prev_c[i], prev_o[i], -1);
            }
            {
                int dc = c, doff = off;
                for (int i = 0; i < rule.len1; ++i) {
                    update_pos_substrings(dc, doff, -1);
                    if (i + 1 < rule.len1) next_pos(dc, doff);
                }
            }

            // Perform character replacement.
            bool need_rebuild = false;
            if (off + rule.len1 <= sz[c]) {
                int tail = sz[c] - off - rule.len1;
                if (rule.len1 != rule.len2 && tail > 0) {
                    std::memmove(data[c] + off + rule.len2, data[c] + off + rule.len1, tail);
                }
                for (int i = 0; i < rule.len2; ++i) {
                    data[c][off + i] = rule.rhs[i];
                }
                sz[c] += static_cast<int>(rule.len2) - static_cast<int>(rule.len1);
                if (sz[c] > MAX_SZ || (sz[c] == 0 && num_chunks > 1)) {
                    need_rebuild = true;
                }
            } else {
                // Replacement crosses chunk boundary into c+1 (and possibly c+2).
                int del_here = sz[c] - off;
                int rem = static_cast<int>(rule.len1) - del_here;
                for (int i = 0; i < rule.len2; ++i) {
                    data[c][off + i] = rule.rhs[i];
                }
                sz[c] = off + rule.len2;
                if (sz[c] > MAX_SZ || (sz[c] == 0 && num_chunks > 1)) {
                    need_rebuild = true;
                }
                int nc = c + 1;
                while (rem > 0 && nc < num_chunks) {
                    int take = std::min(rem, sz[nc]);
                    int tail = sz[nc] - take;
                    if (tail > 0) {
                        std::memmove(data[nc], data[nc] + take, tail);
                    }
                    sz[nc] = tail;
                    if (sz[nc] == 0 && num_chunks > 1) need_rebuild = true;
                    rem -= take;
                    ++nc;
                }
            }
            total_len = new_total;

            if (need_rebuild) {
                rebuild_from_chunks(false);
            } else {
                for (int i = 0; i < prev_n; ++i) {
                    update_pos_substrings(prev_c[i], prev_o[i], +1);
                }
                for (int i = 0; i < rule.len2; ++i) {
                    update_pos_substrings(c, off + i, +1);
                }
            }
        }

        // Convert remaining string back to ASCII.
        std::string out_s;
        out_s.reserve(total_len);
        for (int c = 0; c < num_chunks; ++c) {
            for (int i = 0; i < sz[c]; ++i) {
                out_s.push_back(id_to_char(data[c][i]));
            }
        }
        return {true, steps, std::move(out_s)};
    }

private:
    std::vector<Rule> rules_;
    int16_t rule0_ = -1;
    int16_t rule1_[62];
    int16_t rule2_[62][62];
    int16_t rule3_[62][62][62];
};

struct Subcase {
    std::string input;
    std::string expected;
};

static std::string rand_str(std::mt19937_64& rng, int len, int alpha) {
    std::string s(len, 'a');
    for (int i = 0; i < len; ++i) s[i] = static_cast<char>('a' + (rng() % alpha));
    return s;
}

static Subcase make_case(const std::string& s, const std::string& t) {
    std::string inp = s + "S" + t;
    std::string exp = (s.find(t) != std::string::npos) ? "1" : "0";
    return {std::move(inp), std::move(exp)};
}

static std::vector<Subcase> generate_subcases(uint64_t tid) {
    std::mt19937_64 rng(tid ^ 0x9e3779b97f4a7c15ULL);
    auto rint = [&](int lo, int hi) -> int {
        return lo + static_cast<int>(rng() % static_cast<uint64_t>(hi - lo + 1));
    };

    std::vector<Subcase> cases;
    cases.reserve(18);

    // 1. Minimal length L = 3: 1-char match and 1-char mismatch.
    {
        char ch1 = static_cast<char>('a' + (rng() % 3));
        char ch2 = static_cast<char>('a' + ((ch1 - 'a' + 1 + (rng() % 2)) % 3));
        cases.push_back(make_case(std::string(1, ch1), std::string(1, ch1)));
        cases.push_back(make_case(std::string(1, ch1), std::string(1, ch2)));
    }
    // 3. |t| > |s| (impossible match).
    {
        int sl = rint(2, 6);
        int tl = sl + rint(1, 5);
        cases.push_back(make_case(rand_str(rng, sl, 3), rand_str(rng, tl, 3)));
    }
    // 4. Exact equality s == t (small).
    {
        int len = rint(3, 8);
        std::string s = rand_str(rng, len, 3);
        cases.push_back(make_case(s, s));
    }
    // 5. Match only at prefix (index 0).
    {
        std::string t = "c" + rand_str(rng, rint(4, 10), 2);
        std::string s = t + rand_str(rng, rint(15, 35), 2);
        cases.push_back(make_case(s, t));
    }
    // 6. Match only at suffix (end of s).
    {
        std::string t = rand_str(rng, rint(4, 10), 2) + "c";
        std::string s = rand_str(rng, rint(15, 35), 2) + t;
        cases.push_back(make_case(s, t));
    }
    // 7. Single-char |t| = 1 in medium s (alternating absent/present at end).
    {
        std::string s = rand_str(rng, rint(35, 70), 2);
        if (tid & 1) {
            s.back() = 'c';
            cases.push_back(make_case(s, "c"));
        } else {
            cases.push_back(make_case(s, "c"));
        }
    }
    // 8. Medium backtracking YES: a^k b a^m b ... with t = a^r b.
    {
        int r = rint(10, 22);
        std::string s;
        for (int i = 0; i < 3; ++i) {
            s.append(r - 1, 'a');
            s.push_back('b');
        }
        s.append(r + 2, 'a');
        s.push_back('b');
        s.append(rint(3, 8), 'a');
        std::string t(r, 'a');
        t.push_back('b');
        cases.push_back(make_case(s, t));
    }
    // 9. Medium backtracking NO: near-miss with 1 char mismatch at end.
    {
        int r = rint(12, 24);
        std::string s;
        for (int i = 0; i < 3; ++i) {
            s.append(r, 'a');
            s.push_back('b');
        }
        std::string t(r, 'a');
        t.push_back('c');
        cases.push_back(make_case(s, t));
    }
    // 10. Binary alphabet near-miss NO (flip 1 char of a real substring).
    {
        int sl = rint(40, 80);
        int tl = rint(10, 25);
        std::string s = rand_str(rng, sl, 2);
        int pos = rint(0, sl - tl);
        std::string t = s.substr(pos, tl);
        int mut = rint(0, tl - 1);
        t[mut] = (t[mut] == 'a') ? 'b' : 'a';
        cases.push_back(make_case(s, t));
    }
    // 11. Medium-large random YES (L ~ 200..320).
    {
        int sl = rint(140, 220);
        int tl = rint(40, 95);
        std::string s = rand_str(rng, sl, 3);
        int pos = rint(0, sl - tl);
        std::string t = s.substr(pos, tl);
        cases.push_back(make_case(s, t));
    }
    // 12. Medium-large random NO (L ~ 200..320, near-miss).
    {
        int sl = rint(140, 220);
        int tl = rint(40, 95);
        std::string s = rand_str(rng, sl, 3);
        int pos = rint(0, sl - tl);
        std::string t = s.substr(pos, tl);
        int mut = rint(0, tl - 1);
        t[mut] = static_cast<char>('a' + ((t[mut] - 'a' + 1) % 3));
        cases.push_back(make_case(s, t));
    }
    // 13. Periodic overlap YES (L ~ 300..420).
    {
        std::string pat = rand_str(rng, rint(3, 5), 2);
        std::string s;
        while (static_cast<int>(s.size()) < 260) s += pat;
        s.resize(260);
        s[250] = 'c';
        int tl = rint(60, 120);
        int pos = 250 - tl + rint(1, 20);
        if (pos < 0) pos = 0;
        std::string t = s.substr(pos, tl);
        cases.push_back(make_case(s, t));
    }
    // 14. Periodic overlap NO (L ~ 300..420).
    {
        std::string pat = "aab";
        std::string s;
        while (static_cast<int>(s.size()) < 260) s += pat;
        s.resize(260);
        std::string t;
        while (static_cast<int>(t.size()) < 100) t += pat;
        t.resize(100);
        t[99] = 'c';
        cases.push_back(make_case(s, t));
    }
    // 15. Large random YES with exact maximum length L = 1000.
    {
        int tl = rint(150, 400);
        int sl = 999 - tl;
        std::string s = rand_str(rng, sl, 3);
        int pos = rint(0, sl - tl);
        std::string t = s.substr(pos, tl);
        cases.push_back(make_case(s, t));
    }
    // 16. Large random NO (near-miss) with exact maximum length L = 1000.
    {
        int tl = rint(150, 400);
        int sl = 999 - tl;
        std::string s = rand_str(rng, sl, 3);
        int pos = rint(0, sl - tl);
        std::string t = s.substr(pos, tl);
        t[tl / 2] = static_cast<char>('a' + ((t[tl / 2] - 'a' + 1) % 3));
        cases.push_back(make_case(s, t));
    }
    // 17. Large repetitive KMP-stress YES (L ~ 750..950).
    {
        int sl = rint(520, 620);
        int tl = rint(220, 320);
        std::string s(sl, 'a');
        s[sl - 1] = 'b';
        std::string t(tl, 'a');
        t[tl - 1] = 'b';
        cases.push_back(make_case(s, t));
    }
    // 18. Large repetitive KMP-stress NO (L ~ 750..950).
    {
        int sl = rint(520, 620);
        int tl = rint(220, 320);
        std::string s(sl, 'a');
        s[sl - 1] = 'b';
        std::string t(tl, 'a');
        t[tl - 1] = 'c';
        cases.push_back(make_case(s, t));
    }

    return cases;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FILE* fin = std::fopen(argv[1], "rb");
    if (!fin) finish(0.0);
    unsigned long long tid = 0;
    if (std::fscanf(fin, "%llu", &tid) != 1) {
        std::fclose(fin);
        finish(0.0);
    }
    std::fclose(fin);

    ABProgram prog;
    if (!prog.parse_file(argv[2])) finish(0.0);

    auto cases = generate_subcases(static_cast<uint64_t>(tid));
    double sum_points = 0.0;

    for (const auto& sc : cases) {
        long long L = static_cast<long long>(sc.input.size());
        long long C = std::max(2LL * L * L, 50LL);
        long long max_steps = 2LL * C;
        int max_len = static_cast<int>(2LL * (2LL * L + 10LL));

        auto res = prog.simulate(sc.input, max_steps, max_len);
        if (!res.ok || res.output != sc.expected) {
            finish(0.0);
        }

        double pts = 0.0;
        if (res.steps == 0) {
            pts = 100.0;
        } else if (res.steps >= C) {
            pts = 60.0 * std::max(0.0, static_cast<double>(2LL * C - res.steps) / static_cast<double>(C));
        } else {
            pts = std::min(100.0, 60.0 + std::log(static_cast<double>(C) / static_cast<double>(res.steps)));
        }
        sum_points += pts;
    }

    finish(sum_points / static_cast<double>(cases.size()));
}
