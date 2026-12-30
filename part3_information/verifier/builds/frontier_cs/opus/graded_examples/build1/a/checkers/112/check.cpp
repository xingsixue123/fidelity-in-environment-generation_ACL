// Checker for problem 112 (SphereSpread: n points in the unit ball, maximise min pairwise distance).
#include "common.h"
#include <map>
using namespace chk;

// Fallback reference distances (same values as ref/<case>.ref), keyed by n.
static const std::map<int, double> kRef = {
    {1000, 0.105173629327094}, {999, 0.106079338378147}, {998, 0.105390442144341},
    {997, 0.105709182611828}, {996, 0.105833563933514}, {995, 0.105842245854340},
    {994, 0.105696276475355}, {993, 0.106403442484219}, {992, 0.106341402758201},
    {991, 0.106222361759446}, {990, 0.106563869731213}, {123, 0.310910750922602},
    {234, 0.227764848449158}, {345, 0.181589030877047}, {456, 0.158766255564486},
    {567, 0.143062578122276}, {678, 0.130011073386804}, {789, 0.118533858296704},
    {890, 0.112044825817843}, {527, 0.148404073832266}};

int main(int argc, char **argv) {
    if (argc < 3) finish(0, "usage: check <in> <out> [ref]");
    Reader in, out;
    if (!in.open(argv[1])) finish(0, "cannot open input");
    long long n = readInt(in, 1, 100000, "n");

    // Reference distance R: from the reference file if present, else built-in table, else estimate.
    double R = -1;
    if (argc >= 4) {
        Reader rf;
        std::string t;
        double v;
        if (rf.open(argv[3]) && rf.token(t, 400) && parseDouble(t, v) && v > 0) R = v;
    }
    if (R <= 0) {
        auto it = kRef.find((int)n);
        if (it != kRef.end()) R = it->second;
        else R = 0.88 * std::sqrt(8.0 * M_PI / (std::sqrt(3.0) * std::max<long long>(n, 2)));
    }

    if (!out.open(argv[2])) fail("cannot open contestant output");
    double X = readReal(out, "min_dist");
    std::vector<double> px(n), py(n), pz(n);
    for (long long i = 0; i < n; i++) {
        px[i] = readReal(out, "x");
        py[i] = readReal(out, "y");
        pz[i] = readReal(out, "z");
        double r2 = px[i] * px[i] + py[i] * py[i] + pz[i] * pz[i];
        if (!(r2 <= 1.0 + 1e-9)) fail("point " + std::to_string(i + 1) + " lies outside the unit sphere");
    }
    double best = INFINITY;
    for (long long i = 0; i < n; i++)
        for (long long j = i + 1; j < n; j++) {
            double dx = px[i] - px[j], dy = py[i] - py[j], dz = pz[i] - pz[j];
            double d = dx * dx + dy * dy + dz * dz;
            if (d < best) best = d;
        }
    double D = (n >= 2) ? std::sqrt(best) : 0.0;
    if (!(std::fabs(X - D) <= 1e-6 * std::max(1.0, std::fabs(D))))
        fail("claimed min_dist " + std::to_string(X) + " does not match actual " + std::to_string(D));

    double L = 60.0 * X / R;
    double P;
    if (L <= 60) P = std::max(0.0, L);
    else P = std::min(100.0, 60 + std::log(X / R));
    char buf[200];
    snprintf(buf, sizeof buf, "OK min_dist=%.12g actual=%.12g R=%.12g", X, D, R);
    finish(P, buf);
}
