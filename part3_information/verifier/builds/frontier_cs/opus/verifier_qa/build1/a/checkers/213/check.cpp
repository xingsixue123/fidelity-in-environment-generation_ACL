// Checker for problem 213 (sequence shift / moqueve).
// Output: x, m, then m triples (l r d). Valid iff 1 <= x <= n, 0 <= m <= 230n,
// every op has 1 <= l <= r <= n, r-l+1 = x, d in {0,1}, and the final sequence is 1..n.
#include "checklib.h"
#include <algorithm>
using namespace chk;

int main(int argc, char** argv) {
    if (argc < 3) grader_fail("usage: check <input> <output> [ref]");
    check_output_size(argv[2]);
    FILE* fin = fopen(argv[1], "r");
    if (!fin) grader_fail("cannot open input");
    int n;
    if (fscanf(fin, "%d", &n) != 1 || n < 1) grader_fail("bad input");
    std::vector<int> a(n);
    for (int i = 0; i < n; ++i)
        if (fscanf(fin, "%d", &a[i]) != 1) grader_fail("bad input");
    fclose(fin);

    TokenReader tr(argv[2]);
    if (!tr.ok()) invalid("cannot open output");
    std::string tok;
    long long x, m;
    if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, n, x))
        invalid("first token must be the segment length x with 1 <= x <= n");
    if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 0, 230LL * n, m))
        invalid("second token must be m with 0 <= m <= 230n");
    for (long long i = 0; i < m; ++i) {
        long long l, r, d;
        std::string where = "operation " + std::to_string(i + 1) + ": ";
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, n, l)) invalid(where + "bad l");
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 1, n, r)) invalid(where + "bad r");
        if (!tr.next(tok) || tr.lastTooLong() || !parse_int(tok, 0, 1, d)) invalid(where + "bad d");
        if (r - l + 1 != x) invalid(where + "r-l+1 != x");
        int* seg = a.data() + (l - 1);
        if (x > 1) {
            if (d == 0) std::rotate(seg, seg + 1, seg + x);       // left: first goes to the end
            else std::rotate(seg, seg + (x - 1), seg + x);        // right: last goes to the front
        }
    }
    if (!tr.onlyWhitespaceLeft()) invalid("extra output after the operations");
    for (int i = 0; i < n; ++i)
        if (a[i] != i + 1) invalid("final sequence is not sorted");

    double T = (double)m;
    double ref = 23.0 * n;
    double Plow = 60.0 * std::max(0.0, (230.0 * n - T) / (207.0 * n));
    char msg[128];
    snprintf(msg, sizeof msg, "OK x=%lld T=%lld n=%d", x, m, n);
    finish(score_min(T, ref, Plow), msg);
}
