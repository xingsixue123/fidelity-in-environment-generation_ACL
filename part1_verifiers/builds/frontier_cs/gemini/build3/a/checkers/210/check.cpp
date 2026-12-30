#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <limits>
#include <string>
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

bool parse_strict_ll(const char* s, size_t len, long long& out) {
    if (len == 0 || len > 20) return false;
    size_t i = 0;
    bool neg = false;
    if (s[0] == '-') {
        neg = true;
        i = 1;
        if (len == 1) return false;
    }
    unsigned long long val = 0;
    constexpr unsigned long long kMaxPos = static_cast<unsigned long long>(std::numeric_limits<long long>::max());
    constexpr unsigned long long kMaxNeg = kMaxPos + 1ULL;
    const unsigned long long lim = neg ? kMaxNeg : kMaxPos;
    for (; i < len; ++i) {
        unsigned char c = static_cast<unsigned char>(s[i]);
        if (c < '0' || c > '9') return false;
        unsigned long long d = static_cast<unsigned long long>(c - '0');
        if (val > (lim - d) / 10ULL) return false;
        val = val * 10ULL + d;
    }
    if (neg) {
        if (val == kMaxNeg) out = std::numeric_limits<long long>::min();
        else out = -static_cast<long long>(val);
    } else {
        out = static_cast<long long>(val);
    }
    return true;
}

struct BlueBase {
    int x, y;
    long long g;  // remaining fuel supply
    long long c;  // remaining missile supply
};

struct RedBase {
    int x, y;
    long long d;       // defense
    long long v;       // military value
    long long damage;  // cumulative missiles received
    bool destroyed;
};

struct Fighter {
    int x, y;
    long long G;
    long long C;
    long long fuel;
    long long missiles;
    bool moved_this_frame;
};

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) finish(0.0);

    std::ifstream fin(argv[1]);
    if (!fin) finish(0.0);

    int n = 0, m = 0;
    if (!(fin >> n >> m) || n < 1 || n > 200 || m < 1 || m > 200) finish(0.0);

    std::vector<std::string> grid(n);
    for (int i = 0; i < n; ++i) {
        if (!(fin >> grid[i]) || static_cast<int>(grid[i].size()) != m) finish(0.0);
    }

    std::vector<int> blue_at(n * m, -1);
    std::vector<int> red_at(n * m, -1);

    int nb = 0;
    if (!(fin >> nb) || nb < 0) finish(0.0);
    std::vector<BlueBase> blues(nb);
    for (int i = 0; i < nb; ++i) {
        long long g = 0, c = 0, d = 0, v = 0;
        if (!(fin >> blues[i].x >> blues[i].y >> g >> c >> d >> v)) finish(0.0);
        if (blues[i].x < 0 || blues[i].x >= n || blues[i].y < 0 || blues[i].y >= m) finish(0.0);
        blues[i].g = g;
        blues[i].c = c;
        blue_at[blues[i].x * m + blues[i].y] = i;
    }

    int nr = 0;
    if (!(fin >> nr) || nr < 0) finish(0.0);
    std::vector<RedBase> reds(nr);
    long long W = 0;
    for (int i = 0; i < nr; ++i) {
        long long g = 0, c = 0, d = 0, v = 0;
        if (!(fin >> reds[i].x >> reds[i].y >> g >> c >> d >> v)) finish(0.0);
        if (reds[i].x < 0 || reds[i].x >= n || reds[i].y < 0 || reds[i].y >= m) finish(0.0);
        reds[i].d = d;
        reds[i].v = v;
        reds[i].damage = 0;
        reds[i].destroyed = false;
        W += v;
        red_at[reds[i].x * m + reds[i].y] = i;
    }

    int k = 0;
    if (!(fin >> k) || k < 0 || k > 100) finish(0.0);
    std::vector<Fighter> fighters(k);
    for (int i = 0; i < k; ++i) {
        if (!(fin >> fighters[i].x >> fighters[i].y >> fighters[i].G >> fighters[i].C)) finish(0.0);
        fighters[i].fuel = 0;
        fighters[i].missiles = 0;
        fighters[i].moved_this_frame = false;
    }

    FILE* fout = std::fopen(argv[2], "rb");
    if (!fout) finish(0.0);

    static constexpr int dx[4] = {-1, 1, 0, 0};  // 0: up, 1: down, 2: left, 3: right
    static constexpr int dy[4] = {0, 0, -1, 1};
    static constexpr int kMaxFrames = 15000;
    static constexpr size_t kMaxBytes = 256ULL * 1024ULL * 1024ULL;  // 256 MB safety cap

    long long V = 0;
    int frame = 0;

    auto process_line = [&](const char* line, size_t len) -> bool {
        // Strip trailing \r
        if (len > 0 && line[len - 1] == '\r') len--;
        // Tokenize up to 5 tokens (commands have at most 4 tokens)
        const char* tok_ptr[5];
        size_t tok_len[5];
        int ntok = 0;
        size_t i = 0;
        while (i < len) {
            while (i < len && (line[i] == ' ' || line[i] == '\t')) i++;
            if (i >= len) break;
            if (ntok >= 5) return true;  // malformed (>4 tokens), ignore
            size_t st = i;
            while (i < len && line[i] != ' ' && line[i] != '\t') i++;
            tok_ptr[ntok] = line + st;
            tok_len[ntok] = i - st;
            ntok++;
        }
        if (ntok == 0) return true;

        if (ntok == 1 && tok_len[0] == 2 && tok_ptr[0][0] == 'O' && tok_ptr[0][1] == 'K') {
            frame++;
            for (int f = 0; f < k; ++f) fighters[f].moved_this_frame = false;
            return frame < kMaxFrames;
        }

        if (ntok == 3 && tok_len[0] == 4 && std::memcmp(tok_ptr[0], "move", 4) == 0) {
            long long id = 0, dir = 0;
            if (!parse_strict_ll(tok_ptr[1], tok_len[1], id) ||
                !parse_strict_ll(tok_ptr[2], tok_len[2], dir)) return true;
            if (id < 0 || id >= k || dir < 0 || dir > 3) return true;
            Fighter& f = fighters[id];
            if (f.moved_this_frame || f.fuel < 1) return true;
            int nx = f.x + dx[dir];
            int ny = f.y + dy[dir];
            if (nx < 0 || nx >= n || ny < 0 || ny >= m) return true;
            int rid = red_at[nx * m + ny];
            if (rid >= 0 && !reds[rid].destroyed) return true;
            f.x = nx;
            f.y = ny;
            f.fuel -= 1;
            f.moved_this_frame = true;
            return true;
        }

        if (ntok == 3 && tok_len[0] == 4 && std::memcmp(tok_ptr[0], "fuel", 4) == 0) {
            long long id = 0, cnt = 0;
            if (!parse_strict_ll(tok_ptr[1], tok_len[1], id) ||
                !parse_strict_ll(tok_ptr[2], tok_len[2], cnt)) return true;
            if (id < 0 || id >= k || cnt <= 0) return true;
            Fighter& f = fighters[id];
            int bid = blue_at[f.x * m + f.y];
            if (bid < 0) return true;
            long long cap_rem = f.G - f.fuel;
            long long actual = std::min(cnt, std::min(blues[bid].g, cap_rem));
            if (actual > 0) {
                blues[bid].g -= actual;
                f.fuel += actual;
            }
            return true;
        }

        if (ntok == 3 && tok_len[0] == 7 && std::memcmp(tok_ptr[0], "missile", 7) == 0) {
            long long id = 0, cnt = 0;
            if (!parse_strict_ll(tok_ptr[1], tok_len[1], id) ||
                !parse_strict_ll(tok_ptr[2], tok_len[2], cnt)) return true;
            if (id < 0 || id >= k || cnt <= 0) return true;
            Fighter& f = fighters[id];
            int bid = blue_at[f.x * m + f.y];
            if (bid < 0) return true;
            long long cap_rem = f.C - f.missiles;
            long long actual = std::min(cnt, std::min(blues[bid].c, cap_rem));
            if (actual > 0) {
                blues[bid].c -= actual;
                f.missiles += actual;
            }
            return true;
        }

        if (ntok == 4 && tok_len[0] == 6 && std::memcmp(tok_ptr[0], "attack", 6) == 0) {
            long long id = 0, dir = 0, cnt = 0;
            if (!parse_strict_ll(tok_ptr[1], tok_len[1], id) ||
                !parse_strict_ll(tok_ptr[2], tok_len[2], dir) ||
                !parse_strict_ll(tok_ptr[3], tok_len[3], cnt)) return true;
            if (id < 0 || id >= k || dir < 0 || dir > 3 || cnt < 0) return true;
            Fighter& f = fighters[id];
            if (cnt > f.missiles) return true;
            int tx = f.x + dx[dir];
            int ty = f.y + dy[dir];
            if (tx < 0 || tx >= n || ty < 0 || ty >= m) return true;
            int rid = red_at[tx * m + ty];
            if (rid < 0 || reds[rid].destroyed) return true;
            f.missiles -= cnt;
            reds[rid].damage += cnt;
            if (reds[rid].damage >= reds[rid].d) {
                reds[rid].destroyed = true;
                V += reds[rid].v;
            }
            return true;
        }

        // Malformed or unknown command -> ignore.
        return true;
    };

    char io_buf[65536];
    char line_buf[256];
    size_t line_len = 0;
    bool line_overflow = false;
    size_t total_read = 0;
    bool keep_going = true;

    while (keep_going && total_read < kMaxBytes) {
        size_t got = std::fread(io_buf, 1, sizeof(io_buf), fout);
        if (got == 0) break;
        total_read += got;
        for (size_t i = 0; i < got; ++i) {
            char ch = io_buf[i];
            if (ch == '\n') {
                if (!line_overflow) {
                    keep_going = process_line(line_buf, line_len);
                }
                line_len = 0;
                line_overflow = false;
                if (!keep_going) break;
            } else if (!line_overflow) {
                if (ch == '\0' || line_len >= sizeof(line_buf) - 1) {
                    line_overflow = true;
                } else {
                    line_buf[line_len++] = ch;
                }
            }
        }
    }
    if (keep_going && line_len > 0 && !line_overflow) {
        process_line(line_buf, line_len);
    }
    std::fclose(fout);

    if (W <= 0 || V <= 0) {
        finish(0.0);
    }
    // P_low = 100 * V / W; P_low <= 60 <=> 5 * V <= 3 * W.
    if (5LL * V <= 3LL * W) {
        double p_low = 100.0 * static_cast<double>(V) / static_cast<double>(W);
        finish(std::max(0.0, p_low));
    } else {
        double a = 0.6 * static_cast<double>(W);
        double r = static_cast<double>(V) / a;
        finish(std::min(100.0, 60.0 + std::log(r)));
    }
}
