// Problem 27: rectangle-free point set on an n x m grid (maximize k).
#include "common.h"
#include <algorithm>
using namespace chk;

static long long isqrtll(long long v) {  // floor(sqrt(v)) for v >= 0
    long long r = (long long)std::sqrt((long double)v);
    while (r > 0 && r * r > v) r--;
    while ((r + 1) * (r + 1) <= v) r++;
    return r;
}

int main(int argc, char** argv) {
    if (argc < 3) envError("usage: check <input> <output> [reference]");
    std::vector<std::string> in = readAllTokens(argv[1], 2);
    if (in.size() < 2) envError("cannot read n m from input");
    long long n = std::atoll(in[0].c_str()), m = std::atoll(in[1].c_str());
    if (n < 1 || m < 1 || n * m > 100000) envError("input out of range");

    TokenReader out;
    out.what = "output";
    out.openOutput(argv[2]);
    long long k = readInt(out, "k");
    if (k < 0 || k > n * m) reject("k = " + std::to_string(k) + " outside [0, n*m]");

    // Work on the transposed grid if needed so that the "column" side is the short one.
    bool tr = m > n;  // after transposition: R rows (long side), C columns (short side)
    long long R = tr ? m : n, C = tr ? n : m;
    std::vector<std::vector<int>> byRow(R);
    std::vector<char> used((size_t)(n * m), 0);
    for (long long i = 0; i < k; i++) {
        long long r = readInt(out, "r_" + std::to_string(i + 1));
        long long c = readInt(out, "c_" + std::to_string(i + 1));
        if (r < 1 || r > n || c < 1 || c > m)
            reject("point " + std::to_string(i + 1) + " (" + std::to_string(r) + "," + std::to_string(c) + ") outside the grid");
        size_t id = (size_t)((r - 1) * m + (c - 1));
        if (used[id]) reject("duplicate point (" + std::to_string(r) + "," + std::to_string(c) + ")");
        used[id] = 1;
        long long rr = tr ? c : r, cc = tr ? r : c;
        byRow[rr - 1].push_back((int)(cc - 1));
    }
    out.expectEnd();

    // A rectangle exists iff some pair of short-side columns is shared by two long-side rows.
    // Total work before a repeat is found is at most C*(C-1)/2 + 1 pair visits (C <= 316).
    std::vector<int> owner((size_t)(C * C), -1);
    for (long long r = 0; r < R; r++) {
        std::vector<int>& v = byRow[r];
        std::sort(v.begin(), v.end());
        for (size_t a = 0; a < v.size(); a++)
            for (size_t b = a + 1; b < v.size(); b++) {
                int& o = owner[(size_t)v[a] * C + v[b]];
                if (o != -1) {
                    long long ra = o + 1, rb = r + 1, ca = v[a] + 1, cb = v[b] + 1;
                    if (tr) { std::swap(ra, ca); std::swap(rb, cb); }  // back to original orientation
                    std::string rows = std::to_string(ra) + "," + std::to_string(rb);
                    std::string cols = std::to_string(ca) + "," + std::to_string(cb);
                    reject("four points form a rectangle (rows " + rows + ", columns " + cols + ")");
                }
                o = (int)r;
            }
    }

    // U = floor(min(n*sqrt(m)+m, m*sqrt(n)+n, n*m)), computed exactly with integers.
    long long u1 = isqrtll(n * n * m) + m;
    long long u2 = isqrtll(m * m * n) + n;
    long long U = std::min(u1, std::min(u2, n * m));
    double x = (double)k;
    double L = 100.0 * std::min(1.0, std::max(0.0, x / (1.5 * (double)U)));
    double a = 0.9 * (double)U;
    double P = (x > 0) ? logBand(L, x / a) : 0.0;
    finish(P, "OK: k = " + std::to_string(k) + ", U = " + std::to_string(U) + ", reference 0.9U = " + fmt(a));
}
