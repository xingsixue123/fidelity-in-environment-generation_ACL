// Checker for problem 48: Sphere Packing in a Cube.
// usage: check <input> <contestant output> <ref file> [grid]
// Prints diagnostics and, as the LAST stdout line, "POINTS <x>".
//
// ref file: first two numbers  "B R"  (baseline radius, comparison radius), anything after is ignored.
// If the ref file is empty/missing/invalid, B is recomputed (simple cubic grid) and R is taken from a built-in table
// (the same values as the shipped ref files) or, for unknown n, from the best axis-aligned SC/BCC/FCC lattice.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <vector>
using namespace std;

static void finish(double pts, const char* why) {
  if (why && *why) printf("%s\n", why);
  if (!(pts >= 0)) pts = 0;
  if (pts > 100) pts = 100;
  printf("POINTS %.12f\n", pts);
  fflush(stdout);
  exit(0);
}

// ---------------- built-in fallback table (n -> R) ----------------
struct TabEnt { long long n; double R; };
static const TabEnt TABLE[] = {
//@@TABLE_BEGIN@@
    {2, 0.31698729810778059},
    {5, 0.26393202250019854},
    {8, 0.249999999999999},
    {13, 0.20710678118654036},
    {24, 0.17054068870099279},
    {35, 0.1516685226449859},
    {48, 0.13995884403842798},
    {64, 0.12674201432930809},
    {100, 0.11138234751207166},
    {171, 0.095371784915273039},
    {256, 0.084037180176719795},
    {375, 0.072607765566948673},
    {729, 0.058580652237666765},
    {1024, 0.052863024737060393},
    {4096, 0.033892535265444328},
//@@TABLE_END@@
    {0, 0}};

static double baselineB(long long n) {
  long long k = (long long)floor(cbrt((double)n));
  if (k < 1) k = 1;
  while (k * k * k < n) k++;
  while (k > 1 && (k - 1) * (k - 1) * (k - 1) >= n) k--;
  return 1.0 / (2.0 * k);
}
static double rOfD(double D) { return D / (2.0 * (1.0 + D)); }
// best axis-aligned lattice radius (SC, BCC, FCC) for n points, as a conservative fallback comparison radius
static double latticeR(long long n) {
  double best = baselineB(n);
  // FCC: points (i,j,k)*a/2, i+j+k even, i,j,k in [0,m-1]; unit min distance => side (m-1)/sqrt2
  for (long long m = 2; m < 400; m++) {
    long long cnt = (m * m * m + 1) / 2;
    if (cnt >= n) { best = max(best, rOfD(sqrt(2.0) / (double)(m - 1))); break; }
  }
  // BCC: corners m^3 + centres (m-1)^3, side (m-1)*2/sqrt3
  for (long long m = 2; m < 400; m++) {
    long long cnt = m * m * m + (m - 1) * (m - 1) * (m - 1);
    if (cnt >= n) { best = max(best, rOfD(sqrt(3.0) / (2.0 * (double)(m - 1)))); break; }
  }
  return best;
}

// ---------------- buffered tokenizer ----------------
struct Tok {
  FILE* f; unsigned char buf[1 << 16]; size_t pos = 0, len = 0; bool eof = false;
  explicit Tok(FILE* f_) : f(f_) {}
  int get() {
    if (pos == len) {
      if (eof) return -1;
      len = fread(buf, 1, sizeof(buf), f); pos = 0;
      if (len == 0) { eof = true; return -1; }
    }
    return buf[pos++];
  }
  // returns 1 token read, 0 eof, -1 token too long
  int next(char* out, size_t cap, size_t& tl) {
    int c;
    do { c = get(); } while (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f');
    if (c < 0) return 0;
    tl = 0;
    while (c >= 0 && !(c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f')) {
      if (tl + 1 >= cap) return -1;
      out[tl++] = (char)c;
      c = get();
    }
    out[tl] = 0;
    return 1;
  }
};

// ---------------- closest pair ----------------
// Brute force (exact; min over squared distances == min over distances, sqrt is monotone).
static double minpair_sq_brute(const vector<double>& p, int n) {
  double md2 = 1e300;
  for (int i = 0; i < n; i++) {
    double xi = p[3 * i], yi = p[3 * i + 1], zi = p[3 * i + 2];
    for (int j = i + 1; j < n; j++) {
      double dx = xi - p[3 * j], dy = yi - p[3 * j + 1], dz = zi - p[3 * j + 2];
      double d2 = dx * dx + dy * dy + dz * dz;
      if (d2 < md2) md2 = d2;
    }
  }
  return md2;
}
// Grid based exact closest pair for big n. Points lie in [-1e-12, 1+1e-12]^3.
// 'prune_d' is a distance below which the answer is irrelevant (score is 0): if a pair closer than prune_d is found
// we return that distance immediately (still a valid upper bound; the caller then knows rho < prune_d/2).
static double minpair_sq_grid(const vector<double>& p, int n, double s0) {
  double s = max(s0, 1e-4);
  while (true) {
    int G = (int)min(256.0, floor(1.0 / s)); if (G < 1) G = 1;
    double side = 1.0 / G; // >= s
    vector<int> head((size_t)G * G * G, -1), nxt(n);
    auto cid = [&](double v) { int c = (int)floor(v * G); return min(max(c, 0), G - 1); };
    for (int i = 0; i < n; i++) {
      size_t c = ((size_t)cid(p[3 * i]) * G + cid(p[3 * i + 1])) * G + cid(p[3 * i + 2]);
      nxt[i] = head[c]; head[c] = i;
    }
    double lim2 = side * side, best = lim2;
    bool bestset = false;
    for (int i = 0; i < n; i++) {
      int cx = cid(p[3 * i]), cy = cid(p[3 * i + 1]), cz = cid(p[3 * i + 2]);
      for (int a = max(0, cx - 1); a <= min(G - 1, cx + 1); a++)
        for (int b = max(0, cy - 1); b <= min(G - 1, cy + 1); b++)
          for (int c = max(0, cz - 1); c <= min(G - 1, cz + 1); c++)
            for (int j = head[((size_t)a * G + b) * G + c]; j >= 0; j = nxt[j])
              if (j > i) {
                double dx = p[3 * i] - p[3 * j], dy = p[3 * i + 1] - p[3 * j + 1], dz = p[3 * i + 2] - p[3 * j + 2];
                double d2 = dx * dx + dy * dy + dz * dz;
                if (d2 < best) { best = d2; bestset = true; }
              }
      // early exit: a pair closer than the pruning distance makes the score 0 whatever the exact value is
      if (bestset && best < s0 * s0 * 0.999999) return best;
    }
    if (bestset) return best;           // exact: every pair with distance < side lies in adjacent cells
    if (G == 1) return 3.0 + 1e-6;      // only one cell and no pair found (n==1?) cannot happen for n>=2
    s = side * 2.0;                     // nothing closer than 'side': enlarge cells and retry
  }
}

static double scoreOf(double rho, double B, double R) {
  if (R <= B + 1e-15) return (rho + 1e-18 >= R) ? 60.0 : 0.0;
  double L = 60.0 * max(0.0, (rho - B) / (R - B));
  if (L <= 60.0) return L;
  return min(100.0, 60.0 + log(rho / R));
}

int main(int argc, char** argv) {
  if (argc < 4) finish(0, "usage: check input output ref");
  bool forceGrid = (argc >= 5 && strcmp(argv[4], "grid") == 0);
  // ---- input: n ----
  long long n = -1;
  {
    FILE* f = fopen(argv[1], "rb");
    if (!f) finish(0, "cannot open input");
    char b[64]; size_t tl; Tok t(f);
    if (t.next(b, sizeof b, tl) == 1) { char* e; n = strtoll(b, &e, 10); if (*e) n = -1; }
    fclose(f);
  }
  if (n < 2 || n > 2000000) finish(0, "bad n in input");
  // ---- ref: B R ----
  double B = baselineB(n), R = -1;
  bool haveRef = false;
  {
    FILE* f = fopen(argv[3], "rb");
    if (f) {
      Tok t(f); char b[128]; size_t tl; double v[2]; int got = 0;
      while (got < 2 && t.next(b, sizeof b, tl) == 1) {
        char* e; double x = strtod(b, &e);
        if (*e || !(x > 0) || !isfinite(x) || x > 1) break;
        v[got++] = x;
      }
      if (got == 2) { B = v[0]; R = v[1]; haveRef = true; }
      fclose(f);
    }
  }
  if (!haveRef) {
    B = baselineB(n); R = -1;
    for (const TabEnt* e = TABLE; e->n; e++) if (e->n == n) R = e->R;
    if (R < 0) R = latticeR(n);
    printf("ref file missing/invalid: using fallback B=%.17g R=%.17g\n", B, R);
  }
  // ---- contestant output ----
  FILE* f = fopen(argv[2], "rb");
  if (!f) finish(0, "cannot open output");
  size_t need = (size_t)3 * (size_t)n;
  vector<double> p; p.reserve(need);
  {
    Tok t(f); char b[256]; size_t tl;
    while (true) {
      int r = t.next(b, sizeof b, tl);
      if (r == 0) break;
      if (r < 0) { fclose(f); finish(0, "INVALID: token too long"); }
      if (p.size() >= need) { fclose(f); finish(0, "INVALID: too many tokens"); }
      char* e; double v = strtod(b, &e);
      if (e == b || *e != 0 || (size_t)(e - b) != tl) { fclose(f); finish(0, "INVALID: bad token"); }
      if (!isfinite(v)) { fclose(f); finish(0, "INVALID: non-finite number"); }
      if (v < -1e-12 || v > 1.0 + 1e-12) { fclose(f); finish(0, "INVALID: coordinate outside [0,1]"); }
      p.push_back(v);
    }
  }
  fclose(f);
  if (p.size() != need) {
    printf("tokens=%zu expected=%zu\n", p.size(), need);
    finish(0, "INVALID: wrong number of values");
  }
  // ---- geometry ----
  // distance to the nearest face; a coordinate within the 1e-12 tolerance outside [0,1] has distance max(0, signed)=0
  double bd = 1e300;
  for (size_t i = 0; i < need; i++) { double v = p[i], m = min(v, 1.0 - v); if (m < bd) bd = m; }
  if (bd < 0) bd = 0;
  double md2;
  double T = 0.999999 * min(R, B); // below this radius the score is 0 whatever the exact value
  if (n <= 20000 && !forceGrid) md2 = minpair_sq_brute(p, (int)n);
  else md2 = minpair_sq_grid(p, (int)n, 2.0 * T);
  double rho = min(0.5 * sqrt(md2), bd);
  double pts = scoreOf(rho, B, R);
  printf("n=%lld rho=%.17g B=%.17g R=%.17g boundary=%.17g halfmin=%.17g\n", n, rho, B, R, bd, 0.5 * sqrt(md2));
  finish(pts, "");
  return 0;
}
