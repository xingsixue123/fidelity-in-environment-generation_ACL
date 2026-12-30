#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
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

static bool parse_strict_ll(const char* s, size_t len, long long& out) {
    if (len == 0 || len > 20) return false;
    size_t i = 0;
    bool neg = false;
    if (s[0] == '-') {
        neg = true;
        i = 1;
        if (len == 1) return false;
    }
    unsigned long long val = 0;
    const unsigned long long lim =
        neg ? (static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL)
            : static_cast<unsigned long long>(std::numeric_limits<long long>::max());
    for (; i < len; ++i) {
        char c = s[i];
        if (c < '0' || c > '9') return false;
        int d = c - '0';
        if (val > (lim - static_cast<unsigned long long>(d)) / 10ULL) return false;
        val = val * 10ULL + static_cast<unsigned long long>(d);
    }
    if (neg) {
        if (val == static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL) {
            out = std::numeric_limits<long long>::min();
        } else {
            out = -static_cast<long long>(val);
        }
    } else {
        out = static_cast<long long>(val);
    }
    return true;
}

class FastInput {
public:
    explicit FastInput(const char* path) { fp_ = std::fopen(path, "rb"); }
    ~FastInput() { if (fp_) std::fclose(fp_); }
    bool ok() const { return fp_ != nullptr; }

    int next_char() {
        if (pos_ >= len_) {
            if (!fp_) return EOF;
            len_ = std::fread(buf_, 1, sizeof(buf_), fp_);
            pos_ = 0;
            if (len_ == 0) return EOF;
        }
        return static_cast<unsigned char>(buf_[pos_++]);
    }

    static bool is_ws(int c) {
        return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f';
    }

    bool read_token(std::string& out, size_t max_len = 512) {
        out.clear();
        int c = next_char();
        while (c != EOF && is_ws(c)) c = next_char();
        if (c == EOF) return false;
        while (c != EOF && !is_ws(c)) {
            if (out.size() >= max_len) return false;
            out.push_back(static_cast<char>(c));
            c = next_char();
        }
        return true;
    }

    bool read_ll(long long& out) {
        std::string tok;
        if (!read_token(tok, 32)) return false;
        return parse_strict_ll(tok.data(), tok.size(), out);
    }

private:
    FILE* fp_ = nullptr;
    char buf_[1 << 16];
    size_t pos_ = 0, len_ = 0;
};

struct BlueBase {
    int x, y;
    long long g, c;
};

struct RedBase {
    int x, y;
    long long d, v;
    long long damage;
    bool destroyed;
};

struct Fighter {
    int x, y;
    long long G, C;
    long long fuel, missile;
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    FastInput in(argv[1]);
    if (!in.ok()) finish(0.0);

    long long n_ll = 0, m_ll = 0;
    if (!in.read_ll(n_ll) || !in.read_ll(m_ll) || n_ll < 1 || n_ll > 200 || m_ll < 1 || m_ll > 200) {
        finish(0.0);
    }
    int n = static_cast<int>(n_ll);
    int m = static_cast<int>(m_ll);

    std::vector<std::string> grid(n);
    for (int i = 0; i < n; ++i) {
        if (!in.read_token(grid[i], 256) || static_cast<int>(grid[i].size()) != m) {
            finish(0.0);
        }
    }

    std::vector<int> blue_idx(n * m, -1);
    std::vector<int> red_idx(n * m, -1);

    long long nb_ll = 0;
    if (!in.read_ll(nb_ll) || nb_ll < 0 || nb_ll > n * m) finish(0.0);
    int nb = static_cast<int>(nb_ll);
    std::vector<BlueBase> blues(nb);
    for (int i = 0; i < nb; ++i) {
        long long x, y, g, c, d, v;
        if (!in.read_ll(x) || !in.read_ll(y) || !in.read_ll(g) || !in.read_ll(c) ||
            !in.read_ll(d) || !in.read_ll(v)) {
            finish(0.0);
        }
        if (x < 0 || x >= n || y < 0 || y >= m) finish(0.0);
        blues[i] = {static_cast<int>(x), static_cast<int>(y), g, c};
        blue_idx[x * m + y] = i;
    }

    long long nr_ll = 0;
    if (!in.read_ll(nr_ll) || nr_ll < 0 || nr_ll > n * m) finish(0.0);
    int nr = static_cast<int>(nr_ll);
    std::vector<RedBase> reds(nr);
    long long W = 0;
    for (int i = 0; i < nr; ++i) {
        long long x, y, g, c, d, v;
        if (!in.read_ll(x) || !in.read_ll(y) || !in.read_ll(g) || !in.read_ll(c) ||
            !in.read_ll(d) || !in.read_ll(v)) {
            finish(0.0);
        }
        if (x < 0 || x >= n || y < 0 || y >= m) finish(0.0);
        reds[i] = {static_cast<int>(x), static_cast<int>(y), d, v, 0, false};
        red_idx[x * m + y] = i;
        W += v;
    }

    long long k_ll = 0;
    if (!in.read_ll(k_ll) || k_ll < 0 || k_ll > 100) finish(0.0);
    int k = static_cast<int>(k_ll);
    std::vector<Fighter> fighters(k);
    for (int i = 0; i < k; ++i) {
        long long x, y, G, C;
        if (!in.read_ll(x) || !in.read_ll(y) || !in.read_ll(G) || !in.read_ll(C)) {
            finish(0.0);
        }
        if (x < 0 || x >= n || y < 0 || y >= m) finish(0.0);
        fighters[i] = {static_cast<int>(x), static_cast<int>(y), G, C, 0, 0};
    }

    // Simulate contestant output line-by-line with bounded per-line buffer and byte cap.
    FILE* fout = std::fopen(argv[2], "rb");
    if (!fout) finish(0.0);

    constexpr int MAX_FRAMES = 15000;
    constexpr size_t MAX_BYTES = 256ULL << 20;
    constexpr int dx[4] = {-1, 1, 0, 0};  // 0:up, 1:down, 2:left, 3:right
    constexpr int dy[4] = {0, 0, -1, 1};

    std::vector<uint8_t> moved(k, 0);
    int frame = 0;
    long long V = 0;

    static char fbuf[1 << 16];
    size_t fpos = 0, flen = 0, total_bytes = 0;
    auto getc_fast = [&]() -> int {
        if (fpos >= flen) {
            if (total_bytes >= MAX_BYTES) return EOF;
            flen = std::fread(fbuf, 1, sizeof(fbuf), fout);
            fpos = 0;
            if (flen == 0) return EOF;
            total_bytes += flen;
        }
        return static_cast<unsigned char>(fbuf[fpos++]);
    };

    char line[256];
    while (frame < MAX_FRAMES) {
        int llen = 0;
        bool overflow = false;
        bool has_nul = false;
        int ch = getc_fast();
        if (ch == EOF) break;
        while (ch != EOF && ch != '\n') {
            if (ch == '\0') has_nul = true;
            if (llen < 255) {
                line[llen++] = static_cast<char>(ch);
            } else {
                overflow = true;
            }
            ch = getc_fast();
        }
        if (overflow || has_nul) continue;  // Malformed line -> ignore.
        line[llen] = '\0';

        // Tokenize line into up to 5 tokens.
        const char* tok_ptr[5];
        size_t tok_len[5];
        int ntok = 0;
        int p = 0;
        while (p < llen) {
            while (p < llen && (line[p] == ' ' || line[p] == '\t' || line[p] == '\r' || line[p] == '\v' || line[p] == '\f')) {
                ++p;
            }
            if (p >= llen) break;
            int s = p;
            while (p < llen && !(line[p] == ' ' || line[p] == '\t' || line[p] == '\r' || line[p] == '\v' || line[p] == '\f')) {
                ++p;
            }
            if (ntok < 5) {
                tok_ptr[ntok] = line + s;
                tok_len[ntok] = static_cast<size_t>(p - s);
                ++ntok;
            } else {
                ntok = 6;
                break;
            }
        }
        if (ntok == 0 || ntok > 4) continue;

        if (ntok == 1 && tok_len[0] == 2 && std::memcmp(tok_ptr[0], "OK", 2) == 0) {
            ++frame;
            std::fill(moved.begin(), moved.end(), 0);
            continue;
        }

        if (ntok == 3 && tok_len[0] == 4 && std::memcmp(tok_ptr[0], "move", 4) == 0) {
            long long id, dir;
            if (!parse_strict_ll(tok_ptr[1], tok_len[1], id) ||
                !parse_strict_ll(tok_ptr[2], tok_len[2], dir)) continue;
            if (id < 0 || id >= k || dir < 0 || dir >= 4) continue;
            if (moved[id] || fighters[id].fuel < 1) continue;
            int nx = fighters[id].x + dx[dir];
            int ny = fighters[id].y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int ridx = red_idx[nx * m + ny];
            if (ridx >= 0 && !reds[ridx].destroyed) continue;
            fighters[id].x = nx;
            fighters[id].y = ny;
            --fighters[id].fuel;
            moved[id] = 1;
            continue;
        }

        if (ntok == 4 && tok_len[0] == 6 && std::memcmp(tok_ptr[0], "attack", 6) == 0) {
            long long id, dir, cnt;
            if (!parse_strict_ll(tok_ptr[1], tok_len[1], id) ||
                !parse_strict_ll(tok_ptr[2], tok_len[2], dir) ||
                !parse_strict_ll(tok_ptr[3], tok_len[3], cnt)) continue;
            if (id < 0 || id >= k || dir < 0 || dir >= 4 || cnt < 0) continue;
            if (fighters[id].missile < cnt) continue;
            int nx = fighters[id].x + dx[dir];
            int ny = fighters[id].y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int ridx = red_idx[nx * m + ny];
            if (ridx < 0 || reds[ridx].destroyed) continue;
            fighters[id].missile -= cnt;
            reds[ridx].damage += cnt;
            if (reds[ridx].damage >= reds[ridx].d) {
                reds[ridx].destroyed = true;
                V += reds[ridx].v;
            }
            continue;
        }

        if (ntok == 3 && tok_len[0] == 4 && std::memcmp(tok_ptr[0], "fuel", 4) == 0) {
            long long id, cnt;
            if (!parse_strict_ll(tok_ptr[1], tok_len[1], id) ||
                !parse_strict_ll(tok_ptr[2], tok_len[2], cnt)) continue;
            if (id < 0 || id >= k || cnt <= 0) continue;
            int bidx = blue_idx[fighters[id].x * m + fighters[id].y];
            if (bidx < 0) continue;
            long long cap_rem = fighters[id].G - fighters[id].fuel;
            long long amt = std::min(cnt, std::min(blues[bidx].g, cap_rem));
            if (amt > 0) {
                blues[bidx].g -= amt;
                fighters[id].fuel += amt;
            }
            continue;
        }

        if (ntok == 3 && tok_len[0] == 7 && std::memcmp(tok_ptr[0], "missile", 7) == 0) {
            long long id, cnt;
            if (!parse_strict_ll(tok_ptr[1], tok_len[1], id) ||
                !parse_strict_ll(tok_ptr[2], tok_len[2], cnt)) continue;
            if (id < 0 || id >= k || cnt <= 0) continue;
            int bidx = blue_idx[fighters[id].x * m + fighters[id].y];
            if (bidx < 0) continue;
            long long cap_rem = fighters[id].C - fighters[id].missile;
            long long amt = std::min(cnt, std::min(blues[bidx].c, cap_rem));
            if (amt > 0) {
                blues[bidx].c -= amt;
                fighters[id].missile += amt;
            }
            continue;
        }
        // Unknown command -> silently ignore.
    }
    std::fclose(fout);

    if (W <= 0 || V <= 0) finish(0.0);

    if (5LL * V <= 3LL * W) {
        double P_low = 100.0 * static_cast<double>(V) / static_cast<double>(W);
        finish(std::max(0.0, P_low));
    } else {
        double a = 0.6 * static_cast<double>(W);
        double r = static_cast<double>(V) / a;
        finish(std::min(100.0, 60.0 + std::log(r)));
    }
}
