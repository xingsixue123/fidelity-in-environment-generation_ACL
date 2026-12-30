// Checker for problem 183 (Maximum Independent Set).
// usage: check <input> <contestant_output> <reference>
#include "checklib.h"
#include <unordered_map>
using namespace chk;

static uint64_t fnv1a(const char* path) {
    FILE* f = std::fopen(path, "rb");
    if (!f) return 0;
    uint64_t h = 1469598103934665603ULL;
    static unsigned char b[1 << 16];
    size_t n;
    while ((n = std::fread(b, 1, sizeof b, f)) > 0)
        for (size_t i = 0; i < n; ++i) { h ^= b[i]; h *= 1099511628211ULL; }
    std::fclose(f);
    return h;
}

// Fallback reference sizes (same values as ref/<case>.ref), keyed by FNV-1a of the input file.
static const std::unordered_map<uint64_t, long long> kFallback = {
#include "fallback_table.inc"
};

int main(int argc, char** argv) {
    if (argc < 3) finish(0, "INTERNAL ERROR: usage: check <input> <output> [reference]");
    Reader in;
    if (!in.open(argv[1], false)) finish(0, "INTERNAL ERROR: cannot open input");
    int N = (int)in.readInt(1, 10000000, "N");
    long long M = in.readInt(0, 100000000, "M");
    std::vector<int> eu(M), ev(M);
    for (long long i = 0; i < M; ++i) {
        eu[i] = (int)in.readInt(1, N, "u") - 1;
        ev[i] = (int)in.readInt(1, N, "v") - 1;
    }

    // ---- reference value R ----
    long long R = -1;
    std::string how;
    if (argc >= 4) {
        Reader rf;
        if (rf.open(argv[3], false) && !rf.seekEof()) {
            std::string t;
            if (rf.token(t, 40)) {
                char* e = nullptr;
                long long v = std::strtoll(t.c_str(), &e, 10);
                if (e && *e == 0 && v > 0) { R = v; how = "ref file"; }
            }
        }
    }
    if (R <= 0) {
        auto it = kFallback.find(fnv1a(argv[1]));
        if (it != kFallback.end()) { R = it->second; how = "embedded table"; }
    }
    if (R <= 0) {
        // Last resort: min-degree greedy independent set (weak; documented in DECISIONS.md).
        std::vector<int> deg(N, 0);
        for (long long i = 0; i < M; ++i) if (eu[i] != ev[i]) { deg[eu[i]]++; deg[ev[i]]++; }
        std::vector<int> off(N + 1, 0);
        for (int v = 0; v < N; ++v) off[v + 1] = off[v] + deg[v];
        std::vector<int> adj(off[N]); std::vector<int> fl(off.begin(), off.end() - 1);
        for (long long i = 0; i < M; ++i) if (eu[i] != ev[i]) { adj[fl[eu[i]]++] = ev[i]; adj[fl[ev[i]]++] = eu[i]; }
        std::vector<int> ord(N); for (int v = 0; v < N; ++v) ord[v] = v;
        std::sort(ord.begin(), ord.end(), [&](int a, int b) { return deg[a] < deg[b] || (deg[a] == deg[b] && a < b); });
        std::vector<char> blocked(N, 0); long long cnt = 0;
        for (int v : ord) if (!blocked[v]) { cnt++; blocked[v] = 1; for (int i = off[v]; i < off[v + 1]; ++i) blocked[adj[i]] = 1; }
        R = std::max(1LL, cnt); how = "on-the-fly greedy";
    }

    // ---- contestant output ----
    Reader out;
    out.open(argv[2], true);   // a missing file reads as empty -> invalid below
    std::vector<char> x(N);
    long long K = 0;
    for (int i = 0; i < N; ++i) {
        long long v = out.readInt(0, 1, "x_i");
        x[i] = (char)v; K += v;
    }
    out.expectEof();
    for (long long i = 0; i < M; ++i)
        if (eu[i] != ev[i] && x[eu[i]] && x[ev[i]])
            invalid(fmt("vertices %d and %d are both selected but adjacent", eu[i] + 1, ev[i] + 1));

    double Plow = 60.0 * (double)K / (double)R;
    double P = bandScore(Plow, (double)K / (double)R);
    finish(P, fmt("OK K=%lld R=%lld (%s) Plow=%.6f", K, R, how.c_str(), Plow));
}
