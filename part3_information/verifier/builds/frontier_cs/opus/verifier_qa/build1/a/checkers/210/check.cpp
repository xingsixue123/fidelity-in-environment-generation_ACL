// Checker for problem 210 (blue-side fighter scheduling).
// Simulates the command stream line by line. Rules (statement + owner clarifications):
//  * commands execute immediately in output order; "OK" (a line consisting of exactly the token OK)
//    ends a frame; commands after the last OK still execute (unclosed final frame);
//  * at most 15000 frames: any non-whitespace after the 15000th OK -> invalid (0 points);
//  * malformed / unknown / infeasible command lines are ignored;
//  * move: one successful move per fighter per frame, needs >= 1 fuel, stays in grid, cannot enter an
//    undestroyed red base; a failed move does not use up the frame's move;
//  * fuel / missile: fighter must be on a blue base; count must be >= 1 and <= base supply and
//    <= free capacity, otherwise ignored (no clamping);
//  * attack: adjacent cell must hold an undestroyed red base; 1 <= count <= carried missiles;
//    a base is destroyed when cumulative missiles reach its defense;
//  * red bases with defense 0 are destroyed from the start and never add to V (still count in W).
// Output files larger than 256 MiB are rejected (resource limit, see DECISIONS.md).
#include "checklib.h"
#include <algorithm>
#include <sys/stat.h>
using namespace chk;

// Chunked line reader. Lines longer than 200 bytes are reported as "long" (only whether they
// contain non-whitespace is tracked); shorter lines are returned as pointers into the buffer.
class LineReader {
public:
    explicit LineReader(const char* path) : buf_(1 << 22) { f_ = fopen(path, "rb"); }
    ~LineReader() { if (f_) fclose(f_); }
    bool ok() const { return f_ != nullptr; }
    unsigned long long total() const { return total_; }
    bool next(const char*& p, size_t& n, bool& longLine, bool& nonWs) {
        longLine = nonWs = false;
        if (pos_ == len_ && !fill()) return false;
        for (;;) {
            char* s = buf_.data() + pos_;
            size_t avail = len_ - pos_;
            char* nl = (char*)memchr(s, '\n', avail);
            if (nl) {
                n = (size_t)(nl - s);
                p = s;
                pos_ += n + 1;
                if (n > 200) { longLine = true; nonWs = anyNonWs(s, n); }
                return true;
            }
            if (avail > 200) break;  // long line: stream through it
            if (!fill()) {           // last line without newline
                p = buf_.data() + pos_;
                n = len_ - pos_;
                pos_ = len_;
                return true;
            }
        }
        longLine = true;
        for (;;) {
            char* s = buf_.data() + pos_;
            size_t avail = len_ - pos_;
            char* nl = (char*)memchr(s, '\n', avail);
            size_t take = nl ? (size_t)(nl - s) : avail;
            if (anyNonWs(s, take)) nonWs = true;
            if (nl) { pos_ += take + 1; return true; }
            pos_ = len_;
            if (!fill()) return true;
        }
    }

private:
    static bool anyNonWs(const char* s, size_t n) {
        for (size_t i = 0; i < n; ++i)
            if (!is_ws((unsigned char)s[i])) return true;
        return false;
    }
    bool fill() {
        if (!f_ || eof_) return false;
        size_t rem = len_ - pos_;
        if (rem) memmove(buf_.data(), buf_.data() + pos_, rem);
        pos_ = 0;
        len_ = rem;
        size_t r = fread(buf_.data() + len_, 1, buf_.size() - len_, f_);
        total_ += r;
        if (r == 0) { eof_ = true; return false; }
        len_ += r;
        return true;
    }
    FILE* f_ = nullptr;
    std::vector<char> buf_;
    size_t pos_ = 0, len_ = 0;
    bool eof_ = false;
    unsigned long long total_ = 0;
};

struct Base { int x, y; long long g, c, d, v; };
struct Fighter { int x, y; long long G, C, fuel, mis; int movedFrame; };

static bool parse_small(const char* s, size_t len, long long& out) {
    // strict optional-sign integer, magnitude limited to 18 digits
    size_t i = 0;
    bool neg = false;
    if (i < len && (s[i] == '-' || s[i] == '+')) { neg = s[i] == '-'; ++i; }
    if (i == len || len - i > 18) return false;
    long long v = 0;
    for (; i < len; ++i) {
        if (s[i] < '0' || s[i] > '9') return false;
        v = v * 10 + (s[i] - '0');
    }
    out = neg ? -v : v;
    return true;
}

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    // ---- input
    TokenReader in(argv[1]);
    if (!in.ok()) grader_fail("cannot open input");
    std::string t;
    auto rd = [&](long long& v) {
        if (!in.next(t, 64) || !parse_int(t, -(long long)4e18, (long long)4e18, v)) grader_fail("bad input");
    };
    long long n, m;
    rd(n); rd(m);
    if (n < 1 || m < 1 || n > 1000 || m > 1000) grader_fail("bad grid size");
    std::vector<std::string> grid(n);
    for (int i = 0; i < n; ++i) {
        if (!in.next(grid[i], 4096) || (long long)grid[i].size() != m) grader_fail("bad grid row");
    }
    long long nb, nr, k;
    std::vector<Base> blue, red;
    rd(nb);
    for (long long i = 0; i < nb; ++i) {
        Base b; long long x, y; rd(x); rd(y); rd(b.g); rd(b.c); rd(b.d); rd(b.v);
        b.x = (int)x; b.y = (int)y;
        if (x < 0 || x >= n || y < 0 || y >= m) grader_fail("blue base outside grid");
        blue.push_back(b);
    }
    rd(nr);
    for (long long i = 0; i < nr; ++i) {
        Base b; long long x, y; rd(x); rd(y); rd(b.g); rd(b.c); rd(b.d); rd(b.v);
        b.x = (int)x; b.y = (int)y;
        if (x < 0 || x >= n || y < 0 || y >= m) grader_fail("red base outside grid");
        red.push_back(b);
    }
    rd(k);
    if (k < 1 || k > 1000) grader_fail("bad fighter count");
    std::vector<Fighter> F(k);
    for (long long i = 0; i < k; ++i) {
        long long x, y, G, C; rd(x); rd(y); rd(G); rd(C);
        if (x < 0 || x >= n || y < 0 || y >= m) grader_fail("fighter outside grid");
        F[i] = Fighter{(int)x, (int)y, G, C, 0, 0, -1};
    }

    // cell -> base index maps (-1 none)
    std::vector<int> blueAt(n * m, -1), redAt(n * m, -1);
    for (size_t i = 0; i < blue.size(); ++i) blueAt[blue[i].x * m + blue[i].y] = (int)i;
    for (size_t i = 0; i < red.size(); ++i) redAt[red[i].x * m + red[i].y] = (int)i;
    // red-base cells that are blocked: '#' cells, plus listed red base cells
    std::vector<char> redCell(n * m, 0);
    for (int i = 0; i < n; ++i)
        for (int j = 0; j < m; ++j) redCell[i * m + j] = grid[i][j] == '#';
    std::vector<long long> received(red.size(), 0);
    std::vector<char> destroyed(red.size(), 0);
    double W = 0;
    for (size_t i = 0; i < red.size(); ++i) {
        W += (double)red[i].v;
        redCell[red[i].x * m + red[i].y] = 1;
        if (red[i].d <= 0) destroyed[i] = 1;  // defense 0: destroyed from the start, no value
    }
    auto blockedRed = [&](int cell) {
        if (!redCell[cell]) return false;
        int r = redAt[cell];
        if (r < 0) return true;  // '#' without a listed base: never destroyable
        return !destroyed[r];
    };

    // ---- output
    struct stat stt;
    const long long MAXBYTES = 256LL << 20;
    if (stat(argv[2], &stt) == 0 && (long long)stt.st_size > MAXBYTES)
        invalid("output larger than 256 MiB");
    LineReader out(argv[2]);
    if (!out.ok()) invalid("cannot open output");

    const int MAXFRAMES = 15000;
    const int dx[4] = {-1, 1, 0, 0}, dy[4] = {0, 0, -1, 1};
    long long frame = 0;  // number of completed frames (OK lines seen)
    double V = 0;
    long long executed = 0, ignored = 0;
    const char* lp;
    size_t ll;
    bool longLine, longNonWs;
    while (out.next(lp, ll, longLine, longNonWs)) {
        if (out.total() > (unsigned long long)MAXBYTES) invalid("output larger than 256 MiB");
        if (longLine) {
            // a line longer than 200 bytes can never be a valid command
            if (!longNonWs) continue;
            if (frame >= MAXFRAMES) invalid("content after the 15000th OK");
            ++ignored;
            continue;
        }
        // tokenize
        const char* tk[6];
        size_t tl[6];
        int nt = 0;
        bool tooMany = false;
        for (size_t i = 0; i < ll;) {
            while (i < ll && is_ws((unsigned char)lp[i])) ++i;
            if (i >= ll) break;
            size_t j = i;
            while (j < ll && !is_ws((unsigned char)lp[j])) ++j;
            if (nt < 6) { tk[nt] = lp + i; tl[nt] = j - i; ++nt; }
            else tooMany = true;
            i = j;
        }
        if (nt == 0) continue;  // blank line
        if (frame >= MAXFRAMES) invalid("content after the 15000th OK");
        if (tooMany) { ++ignored; continue; }
        auto is = [&](const char* w) { size_t L = strlen(w); return tl[0] == L && memcmp(tk[0], w, L) == 0; };
        if (nt == 1 && is("OK")) { ++frame; continue; }
        long long a[4] = {0, 0, 0, 0};
        bool okp = true;
        for (int i = 1; i < nt; ++i) okp = okp && parse_small(tk[i], tl[i], a[i - 1]);
        if (!okp) { ++ignored; continue; }
        bool done = false;
        if (is("move") && nt == 3) {
            long long id = a[0], dir = a[1];
            if (id >= 0 && id < k && dir >= 0 && dir < 4) {
                Fighter& f = F[id];
                if (f.movedFrame != frame && f.fuel >= 1) {
                    int nx = f.x + dx[dir], ny = f.y + dy[dir];
                    if (nx >= 0 && nx < n && ny >= 0 && ny < m && !blockedRed(nx * m + ny)) {
                        f.x = nx, f.y = ny, f.fuel -= 1, f.movedFrame = (int)frame;
                        done = true;
                    }
                }
            }
        } else if (is("attack") && nt == 4) {
            long long id = a[0], dir = a[1], cnt = a[2];
            if (id >= 0 && id < k && dir >= 0 && dir < 4 && cnt >= 1) {
                Fighter& f = F[id];
                int nx = f.x + dx[dir], ny = f.y + dy[dir];
                if (cnt <= f.mis && nx >= 0 && nx < n && ny >= 0 && ny < m) {
                    int r = redAt[nx * m + ny];
                    if (r >= 0 && !destroyed[r]) {
                        f.mis -= cnt;
                        received[r] += cnt;
                        if (received[r] >= red[r].d) { destroyed[r] = 1; V += (double)red[r].v; }
                        done = true;
                    }
                }
            }
        } else if ((is("fuel") || is("missile")) && nt == 3) {
            long long id = a[0], cnt = a[1];
            if (id >= 0 && id < k && cnt >= 1) {
                Fighter& f = F[id];
                int b = blueAt[f.x * m + f.y];
                if (b >= 0) {
                    if (is("fuel")) {
                        if (cnt <= blue[b].g && cnt <= f.G - f.fuel) { blue[b].g -= cnt; f.fuel += cnt; done = true; }
                    } else {
                        if (cnt <= blue[b].c && cnt <= f.C - f.mis) { blue[b].c -= cnt; f.mis += cnt; done = true; }
                    }
                }
            }
        }
        if (done) ++executed; else ++ignored;
    }

    double Plow = W > 0 ? 100.0 * V / W : 0.0;
    double pts;
    if (Plow <= 60) pts = std::max(0.0, Plow);
    else pts = std::min(100.0, 60.0 + std::log(V / (0.6 * W)));
    char msg[256];
    snprintf(msg, sizeof msg, "OK frames=%lld executed=%lld ignored=%lld V=%.0f W=%.0f", frame, executed, ignored, V, W);
    finish(pts, msg);
}
