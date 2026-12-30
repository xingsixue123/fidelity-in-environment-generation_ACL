#include <bits/stdc++.h>
using namespace std;
using ll = long long;
using ld = long double;

static bool parseInt(const string &s, ll &v) {
    if (s.empty()) return false;
    size_t i = 0; bool neg = false;
    if (s[0] == '-') { neg = true; i = 1; if (i == s.size()) return false; }
    else if (s[0] == '+') return false;
    if (s[i] == '0' && i + 1 != s.size()) return false;
    __int128 x = 0;
    for (; i < s.size(); ++i) {
        if (s[i] < '0' || s[i] > '9') return false;
        x = x * 10 + (s[i] - '0');
        if (x > (__int128)4e18) return false;
    }
    if (neg) { if (x == 0) return false; x = -x; }
    v = (ll)x; return true;
}

static bool parseReal(const string &s, double &out) {
    if (s.empty()) return false;
    size_t i = 0, n = s.size();
    if (s[i] == '+' || s[i] == '-') ++i;
    int digits = 0, dots = 0;
    while (i < n) {
        char c = s[i];
        if (c >= '0' && c <= '9') { ++digits; ++i; }
        else if (c == '.') { if (++dots > 1) return false; ++i; }
        else break;
    }
    if (digits == 0) return false;
    if (i < n && (s[i] == 'e' || s[i] == 'E')) {
        ++i;
        if (i < n && (s[i] == '+' || s[i] == '-')) ++i;
        int ed = 0;
        while (i < n) {
            if (s[i] < '0' || s[i] > '9') return false;
            ++ed; ++i;
        }
        if (ed == 0) return false;
    }
    if (i != n) return false;
    errno = 0;
    char *endp = nullptr;
    double v = strtod(s.c_str(), &endp);
    if (endp != s.c_str() + s.size()) return false;
    if (!isfinite(v)) return false;
    out = v;
    return true;
}


struct SafeReader {
    istream &in;
    explicit SafeReader(istream &i) : in(i) {}
    bool next(string &s) {
        s.clear();
        int c;
        while ((c = in.get()) != EOF && isspace((unsigned char)c)) {}
        if (c == EOF) return false;
        size_t cnt = 0;
        do {
            if (s.size() < 10000) s.push_back((char)c);
            ++cnt;
            c = in.get();
        } while (c != EOF && !isspace((unsigned char)c));
        if (cnt > 10000) s = "+";
        return true;
    }
};

static void zero() { cout << "POINTS 0\n"; }

struct Sq { double x, y, ang; double cx, cy; double mnx, mxx, mny, mxy; };

static long double sref(int n) {
    switch (n) {
        case 5: return 2.7072L;
        case 10: return 3.7071067811865475L;
        case 17: return 4.6756L;
        case 19: return 4.885618083164127L;
        case 26: return 5.621320343559643L;
        case 28: return 5.82842712474619L;
        case 29: return 5.9344L;
        case 44: return 7.0L;
        case 55: return 7.9871L;
        case 66: return 8.65685424949238L;
        case 67: return 8.707106781186548L;
        case 68: return 8.822875655532295L;
        case 74: return 9.0L;
        case 85: return 9.742640687119286L;
        case 89: return 9.949747468305834L;
        default: break;
    }
    if (n > 1) return 2.0L * sref((n + 3) / 4);
    return 1.0L; // fallback for n=1
}

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { zero(); return 0; }
    ifstream fin(argv[1]); ifstream fout(argv[2]);
    if (!fin || !fout) { zero(); return 0; }
    {
        fout.seekg(0, ios::end);
        streamoff osz = fout.tellg();
        fout.seekg(0, ios::beg);
        if (osz > (streamoff)(64LL << 20)) { zero(); return 0; }
    }
    SafeReader OUT(fout);
    auto nextTok = [&](string &s) -> bool { return OUT.next(s); };

    string tok; ll n;
    if (!(fin >> tok) || !parseInt(tok, n)) { zero(); return 0; }
    if (n < 1 || n > 100000) { zero(); return 0; }

    double L;
    if (!(nextTok(tok)) || !parseReal(tok, L)) { zero(); return 0; }
    if (!(L > 0.0)) { zero(); return 0; }

    vector<Sq> sq(n);
    const double PI = acos(-1.0);
    const double EPS = 1e-7;
    for (ll i = 0; i < n; ++i) {
        double x, y, a;
        if (!(nextTok(tok)) || !parseReal(tok, x)) { zero(); return 0; }
        if (!(nextTok(tok)) || !parseReal(tok, y)) { zero(); return 0; }
        if (!(nextTok(tok)) || !parseReal(tok, a)) { zero(); return 0; }
        if (!(a >= 0.0 && a < 180.0)) { zero(); return 0; }
        double rad = a * PI / 180.0;
        double co = cos(rad), si = sin(rad);
        double hx = 0.5 * (fabs(co) + fabs(si));
        double hy = hx;
        double lil = -EPS, big = L + EPS;
        if (x - hx < lil || x + hx > big) { zero(); return 0; }
        if (y - hy < lil || y + hy > big) { zero(); return 0; }
        Sq s;
        s.x = x; s.y = y; s.ang = a; s.cx = co; s.cy = si;
        s.mnx = x - hx; s.mxx = x + hx; s.mny = y - hy; s.mxy = y + hy;
        sq[i] = s;
    }
    if (nextTok(tok)) { zero(); return 0; }

    // Check pair overlap using a local grid. First partition into x-components,
    // then into y-components, so each grid's coordinate span fits in 64 bits.
    vector<int> idx(n);
    iota(idx.begin(), idx.end(), 0);
    sort(idx.begin(), idx.end(), [&](int a, int b) { return sq[a].mnx < sq[b].mnx; });

    auto satOverlap = [&](int i, int j) -> bool {
        // returns true if interiors may overlap beyond the tolerance
        const Sq &A = sq[i], &B = sq[j];
        long double uix = A.cx, uiy = A.cy;       // local x axis
        long double vix = -A.cy, viy = A.cx;      // local y axis
        long double ujx = B.cx, ujy = B.cy;
        long double vjx = -B.cy, vjx2 = B.cx;
        (void)vjx2;
        long double axes[4][2] = {{uix,uiy},{vix,viy},{ujx,ujy},{-B.cy,B.cx}};
        long double dx = (long double)A.x - B.x;
        long double dy = (long double)A.y - B.y;
        for (int k = 0; k < 4; ++k) {
            long double ax = axes[k][0], ay = axes[k][1];
            long double ri = 0.5L * (fabsl(uix*ax + uiy*ay) + fabsl(vix*ax + viy*ay));
            long double rj = 0.5L * (fabsl(ujx*ax + ujy*ay) + fabsl(vjx*ax + vjx2*ay));
            long double d = fabsl(dx*ax + dy*ay);
            long double overlap = ri + rj - d;
            if (overlap <= (long double)1e-7L) return false;
        }
        return true;
    };

    const long double CELL = 1.5L;
    // x-components
    size_t p = 0;
    while (p < idx.size()) {
        size_t q = p;
        double compMax = sq[idx[p]].mxx;
        ++q;
        while (q < idx.size() && sq[idx[q]].mnx <= compMax + 1e-9) {
            compMax = max(compMax, sq[idx[q]].mxx);
            ++q;
        }
        // y-components inside [p,q)
        vector<int> sub(idx.begin() + p, idx.begin() + q);
        sort(sub.begin(), sub.end(), [&](int a, int b) { return sq[a].mny < sq[b].mny; });
        size_t a = 0;
        while (a < sub.size()) {
            size_t b = a;
            double yMax = sq[sub[a]].mxy;
            ++b;
            while (b < sub.size() && sq[sub[b]].mny <= yMax + 1e-9) {
                yMax = max(yMax, sq[sub[b]].mxy);
                ++b;
            }
            // grid on [a,b)
            long double ox = 1e100L, oy = 1e100L;
            for (size_t t = a; t < b; ++t) {
                ox = min(ox, (long double)sq[sub[t]].mnx);
                oy = min(oy, (long double)sq[sub[t]].mny);
            }
            unordered_map<unsigned long long, vector<int>> grid;
            grid.reserve((b - a) * 2 + 10);
            for (size_t t = a; t < b; ++t) {
                int id = sub[t];
                long long cx0 = (long long)floorl(((long double)sq[id].mnx - ox) / CELL);
                long long cx1 = (long long)floorl(((long double)sq[id].mxx - ox) / CELL);
                long long cy0 = (long long)floorl(((long double)sq[id].mny - oy) / CELL);
                long long cy1 = (long long)floorl(((long double)sq[id].mxy - oy) / CELL);
                for (long long cx = cx0; cx <= cx1; ++cx) {
                    for (long long cy = cy0; cy <= cy1; ++cy) {
                        unsigned long long key = ((unsigned long long)cx << 32) ^ (unsigned long long)cy;
                        auto &vec = grid[key];
                        for (int jd : vec) {
                            if (satOverlap(id, jd)) { zero(); return 0; }
                        }
                    }
                }
                for (long long cx = cx0; cx <= cx1; ++cx) {
                    for (long long cy = cy0; cy <= cy1; ++cy) {
                        unsigned long long key = ((unsigned long long)cx << 32) ^ (unsigned long long)cy;
                        grid[key].push_back(id);
                    }
                }
            }
            a = b;
        }
        p = q;
    }

    ld x = (ld)L;
    long double P;
    long long rn = (long long)llround(sqrtl((long double)n));
    bool perfect = (rn * rn == n);
    if (perfect) {
        long double target = sqrtl((long double)n) + 1e-12L;
        P = (x <= target) ? 100.0L : 0.0L;
    } else {
        long double a = sref((int)n);
        long double low = 60.0L * a / x;
        if (low <= 60.0L) P = low;
        else {
            long double r = a / x;
            P = min((long double)100.0L, 60.0L + logl(r));
        }
    }
    if (P < 0) P = 0;
    if (P > 100) P = 100;
    if (!isfinite((double)P)) P = 0;
    cout.setf(ios::fixed); cout << setprecision(12) << "POINTS " << (double)P << "\n";
    return 0;
}
