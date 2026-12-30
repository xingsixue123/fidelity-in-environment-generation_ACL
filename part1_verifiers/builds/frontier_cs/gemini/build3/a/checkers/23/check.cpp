#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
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

// Map allowed non-reserved characters [0-9A-Za-z] to [0..61], else -1.
inline int char_to_code(unsigned char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'Z') return 10 + (c - 'A');
    if (c >= 'a' && c <= 'z') return 36 + (c - 'a');
    return -1;
}

inline char code_to_char(uint8_t code) {
    if (code < 10) return static_cast<char>('0' + code);
    if (code < 36) return static_cast<char>('A' + (code - 10));
    return static_cast<char>('a' + (code - 36));
}

struct Rule {
    uint8_t lhs[3] = {0, 0, 0};
    uint8_t rhs[3] = {0, 0, 0};
    uint8_t lhs_len = 0;
    uint8_t rhs_len = 0;
    bool is_return = false;
};

struct SplitMix64 {
    uint64_t state;
    explicit SplitMix64(uint64_t seed) : state(seed) {}
    uint64_t next() {
        uint64_t z = (state += 0x9e3779b97f4a7c15ULL);
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }
    int randint(int lo, int hi) {
        return lo + static_cast<int>(next() % static_cast<uint64_t>(hi - lo + 1));
    }
};

std::string rand_str(SplitMix64& rng, int len, int alpha) {
    std::string res(len, 'a');
    for (int i = 0; i < len; ++i) {
        res[i] = static_cast<char>('a' + rng.randint(0, alpha - 1));
    }
    return res;
}

// Generate deterministic, diverse, thorough test subcases (s, t) from Tid.
// Every subcase satisfies s, t non-empty over {'a','b','c'} and 3 <= |s| + 1 + |t| <= 1000.
std::vector<std::pair<std::string, std::string>> generate_subcases(uint64_t tid) {
    SplitMix64 rng(tid ^ 0x517cc1b727220a95ULL);
    std::vector<std::pair<std::string, std::string>> cases;
    cases.reserve(12);

    // 0. Tiny corner cases (L = 3..5)
    static const std::pair<const char*, const char*> tiny[8] = {
        {"a", "a"}, {"a", "b"}, {"c", "c"}, {"b", "c"},
        {"a", "aa"}, {"ab", "ba"}, {"aa", "a"}, {"ab", "ab"}
    };
    {
        auto p = tiny[tid % 8];
        cases.emplace_back(p.first, p.second);
    }

    // 1. Small |s| < |t| (negative)
    {
        int ls = rng.randint(2, 6);
        int lt = ls + rng.randint(1, 5);
        int alpha = rng.randint(2, 3);
        cases.emplace_back(rand_str(rng, ls, alpha), rand_str(rng, lt, alpha));
    }

    // 2. Small |s| == |t| (exact match or 1-char mismatch)
    {
        int len = rng.randint(4, 10);
        std::string s = rand_str(rng, len, 3);
        std::string t = s;
        if (((tid >> 1) & 1ULL) == 0) {
            int pos = (tid % 3 == 0) ? 0 : (tid % 3 == 1 ? len - 1 : len / 2);
            t[pos] = static_cast<char>('a' + ((t[pos] - 'a' + 1 + rng.randint(0, 1)) % 3));
        }
        cases.emplace_back(s, t);
    }

    // 3. Small backtracking / overlap trap (classic naive-skip killer)
    {
        int k = rng.randint(2, 4);
        std::string pat(k, 'a');
        pat.push_back('b');
        std::string s;
        int reps = rng.randint(2, 4);
        for (int i = 0; i < reps; ++i) {
            s.append(k - 1, 'a');
            s.push_back('b');
        }
        if (tid & 1ULL) {
            s.append(pat);  // match only at the very end
        } else {
            s.append(k, 'a');
            s.push_back('c');  // near-miss at the very end
        }
        cases.emplace_back(s, pat);
    }

    // 4. Medium random positive (match at start, middle, or end)
    {
        int lt = rng.randint(5, 20);
        int ls = rng.randint(35, 60);
        std::string s = rand_str(rng, ls, 3);
        std::string t = rand_str(rng, lt, 3);
        int mode = static_cast<int>((tid + 1) % 3);
        int pos = (mode == 0) ? 0 : (mode == 1 ? ls - lt : rng.randint(1, ls - lt - 1));
        s.replace(pos, lt, t);
        cases.emplace_back(s, t);
    }

    // 5. Medium near-miss negative (substring mutated by 1 char)
    {
        int lt = rng.randint(8, 25);
        int ls = rng.randint(45, 75);
        std::string s = rand_str(rng, ls, 3);
        int pos = rng.randint(0, ls - lt);
        std::string t = s.substr(pos, lt);
        int mpos = rng.randint(0, lt - 1);
        t[mpos] = static_cast<char>('a' + ((t[mpos] - 'a' + 1 + rng.randint(0, 1)) % 3));
        cases.emplace_back(s, t);
    }

    // 6. Medium 2-letter periodic / KMP-killer case (L ~ 120..180)
    {
        int lt = rng.randint(15, 30);
        int ls = rng.randint(90, 140);
        std::string s(ls, 'a');
        std::string t(lt, 'a');
        if ((tid & 2ULL) == 0) {
            // a...ab pattern with lots of a's
            t[lt - 1] = 'b';
            for (int i = lt - 2; i < ls; i += lt) s[i] = 'c';
            if (tid & 1ULL) {
                s.replace(ls - lt, lt, t);
            } else {
                s[ls - 1] = 'c';
            }
        } else {
            // alternating abab... with a twist at the end
            for (int i = 0; i < ls; ++i) s[i] = (i & 1) ? 'b' : 'a';
            for (int i = 0; i < lt; ++i) t[i] = (i & 1) ? 'b' : 'a';
            t[lt - 1] = 'c';
            if (tid & 1ULL) {
                s[ls - 1] = 'c';
            }
        }
        cases.emplace_back(s, t);
    }

    // 7. Medium-large random positive (L ~ 220..300)
    {
        int lt = rng.randint(25, 90);
        int ls = rng.randint(180, 210);
        std::string s = rand_str(rng, ls, 3);
        std::string t = rand_str(rng, lt, 3);
        int pos = rng.randint(0, ls - lt);
        s.replace(pos, lt, t);
        cases.emplace_back(s, t);
    }

    // 8. Medium-large multi-near-miss negative (L ~ 280..380)
    {
        int lt = rng.randint(30, 80);
        int ls = rng.randint(240, 295);
        std::string s = rand_str(rng, ls, 2);
        std::string t = rand_str(rng, lt, 2);
        // Plant several almost-matches failing only at the last character
        for (int p = 0; p + lt <= ls; p += lt + 3) {
            s.replace(p, lt, t);
            s[p + lt - 1] = (t[lt - 1] == 'a') ? 'b' : 'a';
        }
        cases.emplace_back(s, t);
    }

    // 9. Large periodic / backtracking stress (L ~ 480..580)
    {
        int lt = rng.randint(80, 140);
        int ls = rng.randint(380, 435);
        std::string unit = rand_str(rng, rng.randint(2, 4), 2);
        std::string s(ls, 'a'), t(lt, 'a');
        for (int i = 0; i < ls; ++i) s[i] = unit[i % unit.size()];
        for (int i = 0; i < lt; ++i) t[i] = unit[i % unit.size()];
        t[lt - 1] = 'c';
        if ((tid & 4ULL) != 0) {
            // Embed match near the end
            int pos = ls - lt - rng.randint(0, 10);
            s.replace(pos, lt, t);
        } else {
            // Break near-matches at the end
            s[ls - 1] = 'b';
        }
        cases.emplace_back(s, t);
    }

    // 10. Large random positive (L ~ 650..820)
    {
        int lt = rng.randint(100, 260);
        int ls = rng.randint(520, 555);
        std::string s = rand_str(rng, ls, 3);
        std::string t = rand_str(rng, lt, 3);
        int pos = rng.randint(0, ls - lt);
        s.replace(pos, lt, t);
        cases.emplace_back(s, t);
    }

    // 11. Max-scale L ~ 950..1000
    {
        int lt = rng.randint(150, 350);
        int ls = 999 - lt - rng.randint(0, 40);
        std::string s = rand_str(rng, ls, 3);
        std::string t = rand_str(rng, lt, 3);
        // Plant 2 near-matches first
        if (ls >= 2 * lt + 10) {
            s.replace(5, lt, t);
            s[5 + lt - 1] = static_cast<char>('a' + ((t[lt - 1] - 'a' + 1) % 3));
            int p2 = ls / 2;
            if (p2 + lt <= ls) {
                s.replace(p2, lt, t);
                s[p2] = static_cast<char>('a' + ((t[0] - 'a' + 1) % 3));
            }
        }
        if ((tid & 1ULL) == 0) {
            // Positive: place true match near end
            int pos = ls - lt - rng.randint(0, std::min(15, ls - lt));
            s.replace(pos, lt, t);
        }
        cases.emplace_back(s, t);
    }

    return cases;
}

// SWAR search helpers on uint8_t buffer
static inline int find1_buf(const uint8_t* s, int start, int len, uint8_t c0) {
    if (start >= len) return -1;
    const void* p = std::memchr(s + start, c0, static_cast<size_t>(len - start));
    return p ? static_cast<int>(static_cast<const uint8_t*>(p) - s) : -1;
}

static inline int find2_swar(const uint8_t* s, int start, int len, uint8_t c0, uint8_t c1) {
    int i = start;
    const uint64_t m0 = static_cast<uint64_t>(c0) * 0x0101010101010101ULL;
    const uint64_t m1 = static_cast<uint64_t>(c1) * 0x0101010101010101ULL;
    const int limit = len - 9;
    for (; i <= limit; i += 8) {
        uint64_t w0, w1;
        std::memcpy(&w0, s + i, 8);
        std::memcpy(&w1, s + i + 1, 8);
        uint64_t x0 = w0 ^ m0;
        uint64_t x1 = w1 ^ m1;
        // All byte codes are in [0, 61] (< 128), so (x | 0x80) - 0x01 never borrows across bytes.
        uint64_t z0 = ~((x0 | 0x8080808080808080ULL) - 0x0101010101010101ULL) & 0x8080808080808080ULL;
        uint64_t z1 = ~((x1 | 0x8080808080808080ULL) - 0x0101010101010101ULL) & 0x8080808080808080ULL;
        uint64_t both = z0 & z1;
        if (both) return i + (__builtin_ctzll(both) >> 3);
    }
    for (; i <= len - 2; ++i) {
        if (s[i] == c0 && s[i + 1] == c1) return i;
    }
    return -1;
}

static inline int find3_swar(const uint8_t* s, int start, int len, uint8_t c0, uint8_t c1, uint8_t c2) {
    int i = start;
    const uint64_t m0 = static_cast<uint64_t>(c0) * 0x0101010101010101ULL;
    const uint64_t m1 = static_cast<uint64_t>(c1) * 0x0101010101010101ULL;
    const uint64_t m2 = static_cast<uint64_t>(c2) * 0x0101010101010101ULL;
    const int limit = len - 10;
    for (; i <= limit; i += 8) {
        uint64_t w0, w1, w2;
        std::memcpy(&w0, s + i, 8);
        std::memcpy(&w1, s + i + 1, 8);
        std::memcpy(&w2, s + i + 2, 8);
        uint64_t x0 = w0 ^ m0;
        uint64_t x1 = w1 ^ m1;
        uint64_t x2 = w2 ^ m2;
        uint64_t z0 = ~((x0 | 0x8080808080808080ULL) - 0x0101010101010101ULL) & 0x8080808080808080ULL;
        uint64_t z1 = ~((x1 | 0x8080808080808080ULL) - 0x0101010101010101ULL) & 0x8080808080808080ULL;
        uint64_t z2 = ~((x2 | 0x8080808080808080ULL) - 0x0101010101010101ULL) & 0x8080808080808080ULL;
        uint64_t all = z0 & z1 & z2;
        if (all) return i + (__builtin_ctzll(all) >> 3);
    }
    for (; i <= len - 3; ++i) {
        if (s[i] == c0 && s[i + 1] == c1 && s[i + 2] == c2) return i;
    }
    return -1;
}

struct Simulator {
    std::vector<Rule> rules;
    int R = 0;
    int empty_rule = -1;
    std::array<int16_t, 62> id1;
    std::array<int16_t, 62 * 62> id2;
    std::vector<int16_t> id3;  // 62^3 = 238328

    explicit Simulator(const std::vector<Rule>& raw_rules) : id3(62 * 62 * 62, -1) {
        id1.fill(-1);
        id2.fill(-1);
        for (const auto& rule : raw_rules) {
            if (rule.lhs_len == 0) {
                empty_rule = static_cast<int>(rules.size());
                rules.push_back(rule);
                break;  // Nothing after an empty-LHS rule can ever match.
            } else if (rule.lhs_len == 1) {
                int idx = rule.lhs[0];
                if (id1[idx] == -1) {
                    id1[idx] = static_cast<int16_t>(rules.size());
                    rules.push_back(rule);
                }
            } else if (rule.lhs_len == 2) {
                int idx = rule.lhs[0] * 62 + rule.lhs[1];
                if (id2[idx] == -1) {
                    id2[idx] = static_cast<int16_t>(rules.size());
                    rules.push_back(rule);
                }
            } else {
                int idx = (rule.lhs[0] * 62 + rule.lhs[1]) * 62 + rule.lhs[2];
                if (id3[idx] == -1) {
                    id3[idx] = static_cast<int16_t>(rules.size());
                    rules.push_back(rule);
                }
            }
        }
        R = static_cast<int>(rules.size());
    }

    // Returns true if program terminated within step & length limits, storing output and step count.
    bool run(const std::string& input, std::string& output, long long& steps_out) const {
        const int L = static_cast<int>(input.size());
        const int max_len = 2 * (2 * L + 10);
        const long long C = std::max(2LL * L * L, 50LL);
        const long long max_steps = 2LL * C;

        static uint8_t s[4200];
        int len = L;
        int char_cnt[62] = {0};
        for (int i = 0; i < L; ++i) {
            int code = char_to_code(static_cast<unsigned char>(input[i]));
            if (code < 0) return false;
            s[i] = static_cast<uint8_t>(code);
            char_cnt[code]++;
        }

        const int num_words = (R + 63) >> 6;
        uint64_t active[16] = {0};
        int rule_cnt[1000] = {0};
        long long hint[1000];
        for (int i = 0; i < R; ++i) hint[i] = 0;
        long long neg_shift = 0;

        auto inc_rule = [&](int rid, int pos) {
            if (++rule_cnt[rid] == 1) {
                active[rid >> 6] |= (1ULL << (rid & 63));
            }
            long long val = static_cast<long long>(pos) + neg_shift;
            if (val < hint[rid]) hint[rid] = val;
        };
        auto dec_rule = [&](int rid) {
            if (--rule_cnt[rid] == 0) {
                active[rid >> 6] &= ~(1ULL << (rid & 63));
            }
        };

        if (empty_rule >= 0) {
            active[empty_rule >> 6] |= (1ULL << (empty_rule & 63));
        }

        for (int i = 0; i < len; ++i) {
            int r1 = id1[s[i]];
            if (r1 >= 0) {
                if (++rule_cnt[r1] == 1) active[r1 >> 6] |= (1ULL << (r1 & 63));
            }
            if (i + 1 < len) {
                int r2 = id2[s[i] * 62 + s[i + 1]];
                if (r2 >= 0) {
                    if (++rule_cnt[r2] == 1) active[r2 >> 6] |= (1ULL << (r2 & 63));
                }
            }
            if (i + 2 < len) {
                int r3 = id3[(s[i] * 62 + s[i + 1]) * 62 + s[i + 2]];
                if (r3 >= 0) {
                    if (++rule_cnt[r3] == 1) active[r3 >> 6] |= (1ULL << (r3 & 63));
                }
            }
        }

        auto find_leftmost = [&](int rid) -> int {
            const Rule& r = rules[rid];
            if (r.lhs_len == 0) return 0;
            int start = static_cast<int>(std::max(0LL, hint[rid] - neg_shift));
            if (r.lhs_len == 1) {
                return find1_buf(s, start, len, r.lhs[0]);
            }
            const int rem = len - start;
            if (r.lhs_len == 2) {
                uint8_t c0 = r.lhs[0], c1 = r.lhs[1];
                // Use memchr on rarer char if it is sparse; else SWAR.
                int best_off = (char_cnt[c0] <= char_cnt[c1]) ? 0 : 1;
                uint8_t rare = (best_off == 0) ? c0 : c1;
                if (char_cnt[rare] * 16 < rem) {
                    int p = start + best_off;
                    int end = len - 2 + best_off;
                    while (p <= end) {
                        const void* q = std::memchr(s + p, rare, static_cast<size_t>(end - p + 1));
                        if (!q) return -1;
                        int idx = static_cast<int>(static_cast<const uint8_t*>(q) - s) - best_off;
                        if (s[idx] == c0 && s[idx + 1] == c1) return idx;
                        p = idx + best_off + 1;
                    }
                    return -1;
                }
                return find2_swar(s, start, len, c0, c1);
            } else {
                uint8_t c0 = r.lhs[0], c1 = r.lhs[1], c2 = r.lhs[2];
                int best_off = 0;
                uint8_t rare = c0;
                if (char_cnt[c1] < char_cnt[rare]) { rare = c1; best_off = 1; }
                if (char_cnt[c2] < char_cnt[rare]) { rare = c2; best_off = 2; }
                if (char_cnt[rare] * 16 < rem) {
                    int p = start + best_off;
                    int end = len - 3 + best_off;
                    while (p <= end) {
                        const void* q = std::memchr(s + p, rare, static_cast<size_t>(end - p + 1));
                        if (!q) return -1;
                        int idx = static_cast<int>(static_cast<const uint8_t*>(q) - s) - best_off;
                        if (s[idx] == c0 && s[idx + 1] == c1 && s[idx + 2] == c2) return idx;
                        p = idx + best_off + 1;
                    }
                    return -1;
                }
                return find3_swar(s, start, len, c0, c1, c2);
            }
        };

        long long steps = 0;
        while (true) {
            // Find lowest active rule index
            int rid = -1;
            for (int w = 0; w < num_words; ++w) {
                if (active[w]) {
                    rid = (w << 6) + __builtin_ctzll(active[w]);
                    break;
                }
            }
            if (rid < 0) {
                // No rule matches -> halt and return current string.
                output.resize(len);
                for (int i = 0; i < len; ++i) output[i] = code_to_char(s[i]);
                steps_out = steps;
                return true;
            }

            if (steps >= max_steps) {
                return false;  // Exceeded execution limit
            }
            steps++;

            const Rule& r = rules[rid];
            if (r.is_return) {
                if (r.rhs_len > max_len) return false;
                output.resize(r.rhs_len);
                for (int i = 0; i < r.rhs_len; ++i) output[i] = code_to_char(r.rhs[i]);
                steps_out = steps;
                return true;
            }

            const int pos = find_leftmost(rid);
            if (pos < 0) {
                // Should never happen; defensive fallback.
                return false;
            }
            hint[rid] = static_cast<long long>(pos) + neg_shift;

            const int old_l = r.lhs_len;
            const int new_l = r.rhs_len;
            const int new_len = len - old_l + new_l;
            if (new_len > max_len) return false;

            // Remove affected n-grams before modifying s.
            const int end_old = (old_l > 0) ? (pos + old_l - 1) : (pos - 1);
            if (end_old >= 0) {
                // k = 1
                {
                    int lo = pos;
                    int hi = std::min(len - 1, end_old);
                    for (int i = lo; i <= hi; ++i) {
                        int id = id1[s[i]];
                        if (id >= 0) dec_rule(id);
                    }
                }
                // k = 2
                {
                    int lo = std::max(0, pos - 1);
                    int hi = std::min(len - 2, end_old);
                    for (int i = lo; i <= hi; ++i) {
                        int id = id2[s[i] * 62 + s[i + 1]];
                        if (id >= 0) dec_rule(id);
                    }
                }
                // k = 3
                {
                    int lo = std::max(0, pos - 2);
                    int hi = std::min(len - 3, end_old);
                    for (int i = lo; i <= hi; ++i) {
                        int id = id3[(s[i] * 62 + s[i + 1]) * 62 + s[i + 2]];
                        if (id >= 0) dec_rule(id);
                    }
                }
            }

            // Update char counts and string buffer.
            for (int i = 0; i < old_l; ++i) char_cnt[s[pos + i]]--;
            if (old_l != new_l) {
                int tail = len - (pos + old_l);
                if (tail > 0) {
                    std::memmove(s + pos + new_l, s + pos + old_l, static_cast<size_t>(tail));
                }
                if (new_l < old_l) {
                    neg_shift += (old_l - new_l);
                }
            }
            for (int i = 0; i < new_l; ++i) {
                s[pos + i] = r.rhs[i];
                char_cnt[r.rhs[i]]++;
            }
            len = new_len;

            // Add affected n-grams after modifying s.
            const int end_new = (new_l > 0) ? (pos + new_l - 1) : (pos - 1);
            if (end_new >= 0) {
                // k = 1
                {
                    int lo = pos;
                    int hi = std::min(len - 1, end_new);
                    for (int i = lo; i <= hi; ++i) {
                        int id = id1[s[i]];
                        if (id >= 0) inc_rule(id, i);
                    }
                }
                // k = 2
                {
                    int lo = std::max(0, pos - 1);
                    int hi = std::min(len - 2, end_new);
                    for (int i = lo; i <= hi; ++i) {
                        int id = id2[s[i] * 62 + s[i + 1]];
                        if (id >= 0) inc_rule(id, i);
                    }
                }
                // k = 3
                {
                    int lo = std::max(0, pos - 2);
                    int hi = std::min(len - 3, end_new);
                    for (int i = lo; i <= hi; ++i) {
                        int id = id3[(s[i] * 62 + s[i + 1]) * 62 + s[i + 2]];
                        if (id >= 0) inc_rule(id, i);
                    }
                }
            }
        }
    }
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    std::ifstream fin(argv[1]);
    if (!fin) finish(0.0);
    long long tid_ll = 0;
    if (!(fin >> tid_ll) || tid_ll < 0) finish(0.0);
    const uint64_t tid = static_cast<uint64_t>(tid_ll);

    // Read contestant A=B program with strict size bound (valid <= 1000 lines * ~16 bytes).
    FILE* fout = std::fopen(argv[2], "rb");
    if (!fout) finish(0.0);

    constexpr size_t kMaxFileBytes = 1048576;  // 1 MB cap
    std::string content;
    char buf[65536];
    while (true) {
        size_t got = std::fread(buf, 1, sizeof(buf), fout);
        if (got == 0) break;
        if (content.size() + got > kMaxFileBytes) {
            std::fclose(fout);
            finish(0.0);
        }
        content.append(buf, got);
    }
    std::fclose(fout);

    // Parse lines into rules
    std::vector<Rule> raw_rules;
    size_t pos = 0;
    while (pos < content.size()) {
        size_t nl = content.find('\n', pos);
        if (nl == std::string::npos) nl = content.size();
        size_t line_end = nl;
        if (line_end > pos && content[line_end - 1] == '\r') line_end--;
        std::string line = content.substr(pos, line_end - pos);
        pos = (nl < content.size()) ? (nl + 1) : content.size();

        if (line.empty()) continue;  // skip blank lines

        if (raw_rules.size() >= 1000) finish(0.0);

        size_t eq_pos = std::string::npos;
        for (size_t i = 0; i < line.size(); ++i) {
            unsigned char ch = static_cast<unsigned char>(line[i]);
            if (ch == '=') {
                if (eq_pos != std::string::npos) finish(0.0);  // more than one '='
                eq_pos = i;
            } else if (ch != '(' && ch != ')' && char_to_code(ch) < 0) {
                finish(0.0);  // disallowed character
            }
        }
        if (eq_pos == std::string::npos) finish(0.0);

        std::string lhs_s = line.substr(0, eq_pos);
        std::string rhs_raw = line.substr(eq_pos + 1);

        Rule rule;
        if (lhs_s.size() > 3) finish(0.0);
        rule.lhs_len = static_cast<uint8_t>(lhs_s.size());
        for (size_t i = 0; i < lhs_s.size(); ++i) {
            int code = char_to_code(static_cast<unsigned char>(lhs_s[i]));
            if (code < 0) finish(0.0);  // reserved char in string1
            rule.lhs[i] = static_cast<uint8_t>(code);
        }

        std::string rhs_s;
        if (rhs_raw.size() >= 8 && rhs_raw.compare(0, 8, "(return)") == 0) {
            rule.is_return = true;
            rhs_s = rhs_raw.substr(8);
        } else {
            rule.is_return = false;
            rhs_s = rhs_raw;
        }
        if (rhs_s.size() > 3) finish(0.0);
        rule.rhs_len = static_cast<uint8_t>(rhs_s.size());
        for (size_t i = 0; i < rhs_s.size(); ++i) {
            int code = char_to_code(static_cast<unsigned char>(rhs_s[i]));
            if (code < 0) finish(0.0);  // reserved char in string2
            rule.rhs[i] = static_cast<uint8_t>(code);
        }
        raw_rules.push_back(rule);
    }

    Simulator sim(raw_rules);
    auto subcases = generate_subcases(tid);

    double total_pts = 0.0;
    for (const auto& sc : subcases) {
        const std::string& s = sc.first;
        const std::string& t = sc.second;
        std::string inp = s + "S" + t;
        const std::string expected = (s.find(t) != std::string::npos) ? "1" : "0";

        std::string out;
        long long steps = 0;
        if (!sim.run(inp, out, steps)) finish(0.0);
        if (out != expected) finish(0.0);

        const long long l = static_cast<long long>(inp.size());
        const long long C = std::max(2LL * l * l, 50LL);
        double pts = 0.0;
        if (steps == 0) {
            pts = 100.0;
        } else if (steps >= C) {
            pts = 60.0 * std::max(0.0, static_cast<double>(2LL * C - steps) / static_cast<double>(C));
        } else {
            double ratio = static_cast<double>(C) / static_cast<double>(steps);
            pts = std::min(100.0, 60.0 + std::log(ratio));
        }
        total_pts += pts;
    }

    finish(total_pts / static_cast<double>(subcases.size()));
}
