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

class SafeReader {
    std::FILE* fp_;
    static constexpr size_t BUF_SZ = 1 << 16;
    unsigned char buf_[BUF_SZ];
    size_t pos_ = 0, len_ = 0;

    int next_byte() {
        if (pos_ >= len_) {
            len_ = std::fread(buf_, 1, BUF_SZ, fp_);
            pos_ = 0;
            if (len_ == 0) return -1;
        }
        return buf_[pos_++];
    }

    static bool is_ws(int c) {
        return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f';
    }

public:
    explicit SafeReader(std::FILE* fp) : fp_(fp) {}

    bool read_ll(long long& out, long long lo, long long hi) {
        int c = next_byte();
        while (c != -1 && is_ws(c)) c = next_byte();
        if (c == -1) return false;

        char tok[32];
        int tlen = 0;
        while (c != -1 && !is_ws(c)) {
            if (c == 0 || tlen >= 30) return false;
            tok[tlen++] = static_cast<char>(c);
            c = next_byte();
        }
        tok[tlen] = '\0';

        int i = 0;
        bool neg = false;
        if (tok[0] == '-') {
            neg = true;
            i = 1;
        }
        if (i >= tlen) return false;

        unsigned long long val = 0;
        const unsigned long long limit =
            neg ? (static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL)
                : static_cast<unsigned long long>(std::numeric_limits<long long>::max());

        for (; i < tlen; ++i) {
            if (tok[i] < '0' || tok[i] > '9') return false;
            unsigned long long d = static_cast<unsigned long long>(tok[i] - '0');
            if (val > (limit - d) / 10ULL) return false;
            val = val * 10ULL + d;
        }

        long long sval;
        if (neg) {
            if (val == static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL) {
                sval = std::numeric_limits<long long>::min();
            } else {
                sval = -static_cast<long long>(val);
            }
        } else {
            sval = static_cast<long long>(val);
        }
        if (sval < lo || sval > hi) return false;
        out = sval;
        return true;
    }

    bool read_token(std::string& out, size_t max_len) {
        int c = next_byte();
        while (c != -1 && is_ws(c)) c = next_byte();
        if (c == -1) return false;
        out.clear();
        while (c != -1 && !is_ws(c)) {
            if (c == 0 || out.size() >= max_len) return false;
            out.push_back(static_cast<char>(c));
            c = next_byte();
        }
        return true;
    }
};

bool parse_ll_strict(const char* s, size_t len, long long& out) {
    if (len == 0 || len > 20) return false;
    size_t i = 0;
    bool neg = false;
    if (s[0] == '-') {
        neg = true;
        i = 1;
    }
    if (i >= len) return false;
    unsigned long long val = 0;
    const unsigned long long limit =
        neg ? (static_cast<unsigned long long>(std::numeric_limits<long long>::max()) + 1ULL)
            : static_cast<unsigned long long>(std::numeric_limits<long long>::max());
    for (; i < len; ++i) {
        if (s[i] < '0' || s[i] > '9') return false;
        unsigned long long d = static_cast<unsigned long long>(s[i] - '0');
        if (val > (limit - d) / 10ULL) return false;
        val = val * 10ULL + d;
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

struct BlueBase {
    int x, y;
    long long g, c, d, v;
};

struct RedBase {
    int x, y;
    long long g, c, d, v;
    long long dmg = 0;
    bool destroyed = false;
};

struct Fighter {
    int x, y;
    long long G, C;
    long long fuel = 0;
    long long missiles = 0;
    bool moved_this_frame = false;
};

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

    SafeReader in(fin);
    long long n_ll = 0, m_ll = 0;
    if (!in.read_ll(n_ll, 1, 200) || !in.read_ll(m_ll, 1, 200)) fail();
    int n = static_cast<int>(n_ll);
    int m = static_cast<int>(m_ll);

    std::vector<std::string> grid(n);
    for (int i = 0; i < n; ++i) {
        if (!in.read_token(grid[i], static_cast<size_t>(m))) fail();
        if (static_cast<int>(grid[i].size()) != m) fail();
    }

    std::vector<std::vector<int>> blue_at(n, std::vector<int>(m, -1));
    std::vector<std::vector<int>> red_at(n, std::vector<int>(m, -1));

    long long nb_ll = 0;
    if (!in.read_ll(nb_ll, 0, n * m)) fail();
    int nb = static_cast<int>(nb_ll);
    std::vector<BlueBase> blue(nb);
    for (int i = 0; i < nb; ++i) {
        long long x, y, g, c, d, v;
        if (!in.read_ll(x, 0, n - 1) || !in.read_ll(y, 0, m - 1) ||
            !in.read_ll(g, 0, 1000000000LL) || !in.read_ll(c, 0, 1000000000LL) ||
            !in.read_ll(d, 0, 1000000000LL) || !in.read_ll(v, 0, 1000000000LL)) {
            fail();
        }
        blue[i] = {static_cast<int>(x), static_cast<int>(y), g, c, d, v};
        blue_at[x][y] = i;
    }

    long long nr_ll = 0;
    if (!in.read_ll(nr_ll, 0, n * m)) fail();
    int nr = static_cast<int>(nr_ll);
    std::vector<RedBase> red(nr);
    long long W = 0;
    for (int i = 0; i < nr; ++i) {
        long long x, y, g, c, d, v;
        if (!in.read_ll(x, 0, n - 1) || !in.read_ll(y, 0, m - 1) ||
            !in.read_ll(g, 0, 1000000000LL) || !in.read_ll(c, 0, 1000000000LL) ||
            !in.read_ll(d, 0, 1000000000LL) || !in.read_ll(v, 0, 1000000000LL)) {
            fail();
        }
        red[i] = {static_cast<int>(x), static_cast<int>(y), g, c, d, v, 0, false};
        red_at[x][y] = i;
        W += v;
    }

    long long k_ll = 0;
    if (!in.read_ll(k_ll, 1, 10)) fail();
    int k = static_cast<int>(k_ll);
    std::vector<Fighter> fighters(k);
    for (int i = 0; i < k; ++i) {
        long long x, y, G, C;
        if (!in.read_ll(x, 0, n - 1) || !in.read_ll(y, 0, m - 1) ||
            !in.read_ll(G, 0, 1000000000LL) || !in.read_ll(C, 0, 1000000000LL)) {
            fail();
        }
        fighters[i] = {static_cast<int>(x), static_cast<int>(y), G, C, 0, 0, false};
    }
    std::fclose(fin);

    // Directions: 0=up, 1=down, 2=left, 3=right
    static constexpr int dx[4] = {-1, 1, 0, 0};
    static constexpr int dy[4] = {0, 0, -1, 1};

    // Streaming line reader on fout with safety caps to protect against huge adversarial files.
    static constexpr size_t BUF_SZ = 1 << 16;
    unsigned char buf[BUF_SZ];
    size_t bpos = 0, blen = 0;
    uint64_t total_bytes = 0;
    static constexpr uint64_t MAX_BYTES = 256ULL * 1024ULL * 1024ULL;
    static constexpr uint64_t MAX_LINES = 20000000ULL;
    static constexpr int MAX_FRAMES = 15000;

    auto next_byte = [&]() -> int {
        if (total_bytes >= MAX_BYTES) return -1;
        if (bpos >= blen) {
            blen = std::fread(buf, 1, BUF_SZ, fout);
            bpos = 0;
            if (blen == 0) return -1;
        }
        total_bytes++;
        return buf[bpos++];
    };

    long long V = 0;
    int frame = 0;
    uint64_t line_count = 0;
    char line[256];

    while (frame < MAX_FRAMES && line_count < MAX_LINES) {
        int llen = 0;
        bool overflow = false;
        bool has_nul = false;
        int c = next_byte();
        if (c == -1) break;
        while (c != -1 && c != '\n') {
            if (c == 0) {
                has_nul = true;
            } else if (llen < 250) {
                line[llen++] = static_cast<char>(c);
            } else {
                overflow = true;
            }
            c = next_byte();
        }
        line_count++;
        if (overflow || has_nul) continue;
        if (llen > 0 && line[llen - 1] == '\r') llen--;
        line[llen] = '\0';

        // Tokenize line into up to 5 tokens.
        const char* tok_ptr[5];
        size_t tok_len[5];
        int ntok = 0;
        int i = 0;
        while (i < llen) {
            while (i < llen && (line[i] == ' ' || line[i] == '\t')) i++;
            if (i >= llen) break;
            if (ntok == 5) {
                ntok = 6;
                break;
            }
            int st = i;
            while (i < llen && line[i] != ' ' && line[i] != '\t') i++;
            tok_ptr[ntok] = line + st;
            tok_len[ntok] = static_cast<size_t>(i - st);
            ntok++;
        }

        if (ntok == 0 || ntok > 4) continue;

        if (ntok == 1 && tok_len[0] == 2 && tok_ptr[0][0] == 'O' && tok_ptr[0][1] == 'K') {
            frame++;
            for (int f = 0; f < k; ++f) fighters[f].moved_this_frame = false;
            continue;
        }

        if (ntok == 3 && tok_len[0] == 4 && std::memcmp(tok_ptr[0], "move", 4) == 0) {
            long long id = 0, dir = 0;
            if (!parse_ll_strict(tok_ptr[1], tok_len[1], id) ||
                !parse_ll_strict(tok_ptr[2], tok_len[2], dir)) continue;
            if (id < 0 || id >= k || dir < 0 || dir >= 4) continue;
            Fighter& f = fighters[id];
            if (f.moved_this_frame || f.fuel < 1) continue;
            int nx = f.x + dx[dir];
            int ny = f.y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) continue;
            int rid = red_at[nx][ny];
            if (rid != -1 && !red[rid].destroyed) continue;
            f.x = nx;
            f.y = ny;
            f.fuel -= 1;
            f.moved_this_frame = true;
            continue;
        }

        if (ntok == 3 && tok_len[0] == 4 && std::memcmp(tok_ptr[0], "fuel", 4) == 0) {
            long long id = 0, cnt = 0;
            if (!parse_ll_strict(tok_ptr[1], tok_len[1], id) ||
                !parse_ll_strict(tok_ptr[2], tok_len[2], cnt)) continue;
            if (id < 0 || id >= k || cnt <= 0) continue;
            Fighter& f = fighters[id];
            int bid = blue_at[f.x][f.y];
            if (bid == -1) continue;
            long long cap_rem = f.G - f.fuel;
            long long take = std::min({cnt, blue[bid].g, cap_rem});
            if (take > 0) {
                blue[bid].g -= take;
                f.fuel += take;
            }
            continue;
        }

        if (ntok == 3 && tok_len[0] == 7 && std::memcmp(tok_ptr[0], "missile", 7) == 0) {
            long long id = 0, cnt = 0;
            if (!parse_ll_strict(tok_ptr[1], tok_len[1], id) ||
                !parse_ll_strict(tok_ptr[2], tok_len[2], cnt)) continue;
            if (id < 0 || id >= k || cnt <= 0) continue;
            Fighter& f = fighters[id];
            int bid = blue_at[f.x][f.y];
            if (bid == -1) continue;
            long long cap_rem = f.C - f.missiles;
            long long take = std::min({cnt, blue[bid].c, cap_rem});
            if (take > 0) {
                blue[bid].c -= take;
                f.missiles += take;
            }
            continue;
        }

        if (ntok == 4 && tok_len[0] == 6 && std::memcmp(tok_ptr[0], "attack", 6) == 0) {
            long long id = 0, dir = 0, cnt = 0;
            if (!parse_ll_strict(tok_ptr[1], tok_len[1], id) ||
                !parse_ll_strict(tok_ptr[2], tok_len[2], dir) ||
                !parse_ll_strict(tok_ptr[3], tok_len[3], cnt)) continue;
            if (id < 0 || id >= k || dir < 0 || dir >= 4) continue;
            if (cnt < 0 || cnt > fighters[id].missiles) continue;
            Fighter& f = fighters[id];
            int tx = f.x + dx[dir];
            int ty = f.y + dy[dir];
            if (tx < 0 || tx >= n || ty < 0 || ty >= m) continue;
            int rid = red_at[tx][ty];
            if (rid == -1 || red[rid].destroyed) continue;
            f.missiles -= cnt;
            red[rid].dmg += cnt;
            if (red[rid].dmg >= red[rid].d) {
                red[rid].destroyed = true;
                V += red[rid].v;
            }
            continue;
        }
    }

    std::fclose(fout);

    double pts = 0.0;
    if (W <= 0) {
        pts = 0.0;
    } else if (5LL * V <= 3LL * W) {
        pts = std::max(0.0, 100.0 * static_cast<double>(V) / static_cast<double>(W));
    } else {
        double r = static_cast<double>(V) / (0.6 * static_cast<double>(W));
        pts = std::min(100.0, 60.0 + std::log(r));
    }
    finish(pts);
}
