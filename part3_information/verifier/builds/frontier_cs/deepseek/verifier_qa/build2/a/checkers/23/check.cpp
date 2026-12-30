#include <bits/stdc++.h>
using namespace std;

static const int CODE_BASE = 62;
static int offc[4];
static int tableSize;

static inline int encChar(unsigned char ch) {
    if (ch >= '0' && ch <= '9') return ch - '0';
    if (ch >= 'A' && ch <= 'Z') return 10 + (ch - 'A');
    if (ch >= 'a' && ch <= 'z') return 36 + (ch - 'a');
    return 61;
}

static inline bool isAlnumChar(unsigned char ch) {
    return (ch >= '0' && ch <= '9') || (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z');
}

struct Program {
    vector<string> lhs, rhs;
    vector<char> isRet;
    vector<int> best;
    bool valid = true;
};

static bool parseProgram(const string &data, Program &prog, string &err) {
    if (data.empty()) { err = "empty"; return false; }
    string s = data;
    if (!s.empty() && s.back() == '\n') s.pop_back();
    if (!s.empty() && s.back() == '\n') { err = "multiple trailing newlines"; return false; }
    vector<string> lines;
    {
        size_t start = 0;
        while (true) {
            size_t p = s.find('\n', start);
            if (p == string::npos) { lines.push_back(s.substr(start)); break; }
            lines.push_back(s.substr(start, p - start));
            start = p + 1;
        }
    }
    if (lines.size() > 1000) { err = "too many lines"; return false; }
    prog.lhs.clear(); prog.rhs.clear(); prog.isRet.clear();
    for (string &line : lines) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) { err = "blank line"; return false; }
        for (unsigned char ch : line) {
            if (ch == '\r' || !(isAlnumChar(ch) || ch == '=' || ch == '(' || ch == ')')) { err = "bad char"; return false; }
        }
        size_t eq = line.find('=');
        if (eq == string::npos) { err = "no equals"; return false; }
        if (line.find('=', eq + 1) != string::npos) { err = "multiple equals"; return false; }
        string l = line.substr(0, eq);
        string r = line.substr(eq + 1);
        if (l.size() > 3) { err = "lhs too long"; return false; }
        for (unsigned char ch : l) if (!isAlnumChar(ch)) { err = "bad lhs"; return false; }
        bool ret = false;
        string r2 = r;
        if (r2.rfind("(return)", 0) == 0) { ret = true; r2 = r2.substr(8); }
        if (r2.size() > 3) { err = "rhs too long"; return false; }
        for (unsigned char ch : r2) if (!isAlnumChar(ch)) { err = "bad rhs"; return false; }
        prog.lhs.push_back(l);
        prog.rhs.push_back(r2);
        prog.isRet.push_back(ret ? 1 : 0);
    }
    return true;
}

static inline int encodeSeq(const string &s, int start, int len) {
    if (len == 0) return 0;
    int code = encChar((unsigned char)s[start]);
    for (int i = 1; i < len; ++i) code = code * CODE_BASE + encChar((unsigned char)s[start + i]);
    return offc[len] + code;
}

static int buildTable(Program &prog) {
    prog.best.assign(tableSize, -1);
    for (int i = 0; i < (int)prog.lhs.size(); ++i) {
        int code = encodeSeq(prog.lhs[i], 0, (int)prog.lhs[i].size());
        if (prog.best[code] == -1) prog.best[code] = i;
    }
    return 0;
}

static inline int earliestInstruction(const Program &prog, const string &s) {
    int ans = prog.best[0];
    int len = (int)s.size();
    for (int i = 0; i < len; ++i) {
        int c0 = encChar((unsigned char)s[i]);
        int v = prog.best[offc[1] + c0];
        if (v != -1 && (ans == -1 || v < ans)) ans = v;
        if (i + 1 < len) {
            int c1 = encChar((unsigned char)s[i + 1]);
            int code2 = c0 * CODE_BASE + c1;
            v = prog.best[offc[2] + code2];
            if (v != -1 && (ans == -1 || v < ans)) ans = v;
            if (i + 2 < len) {
                int c2 = encChar((unsigned char)s[i + 2]);
                int code3 = code2 * CODE_BASE + c2;
                v = prog.best[offc[3] + code3];
                if (v != -1 && (ans == -1 || v < ans)) ans = v;
            }
        }
    }
    return ans;
}

static inline uint64_t hashString(const string &s) {
    uint64_t h1 = 1469598103934665603ULL;
    for (unsigned char c : s) { h1 ^= c; h1 *= 1099511628211ULL; }
    uint64_t h2 = 0x9e3779b97f4a7c15ULL ^ (uint64_t)s.size();
    for (unsigned char c : s) { h2 ^= (uint64_t)c + 0x9e3779b97f4a7c15ULL + (h2 << 6) + (h2 >> 2); }
    return (h1 ^ (h2 + 0x9e3779b97f4a7c15ULL + (h1 << 6) + (h1 >> 2)));
}

struct SimResult {
    bool ok = true;       // no hard failure (wrong answer / limit violation)
    bool wrong = false;
    long long exec = 0;
};

static SimResult simulate(const Program &prog, const string &input, const string &expected,
                          long long &work, bool &globalAbort, clock_t startClock) {
    SimResult res;
    long long L = (long long)input.size();
    long long C = max(2LL * L * L, 50LL);
    long long execLimit = 2 * C;
    long long maxLen = 2 * (2 * L + 10);
    string cur = input;
    long long E = 0;
    unordered_set<uint64_t> seen;
    bool detectCycles = (L <= 200);
    if (detectCycles) seen.insert(hashString(cur));

    while (true) {
        int idx = earliestInstruction(prog, cur);
        work += (long long)cur.size() * 3 + 10;
        if (work > 4000000000LL) { globalAbort = true; res.ok = false; return res; }
        if ((work & ((1 << 22) - 1)) == 0) {
            if ((double)(clock() - startClock) / CLOCKS_PER_SEC > 8.0) { globalAbort = true; res.ok = false; return res; }
        }
        if (idx == -1) {
            if (cur != expected) { res.ok = false; res.wrong = true; }
            res.exec = E;
            return res;
        }
        ++E;
        if (E > execLimit) { res.ok = false; res.exec = E; return res; }
        const string &l = prog.lhs[idx];
        const string &r = prog.rhs[idx];
        if (prog.isRet[idx]) {
            cur = r;
            if ((long long)cur.size() > maxLen) { res.ok = false; res.exec = E; return res; }
            if (cur != expected) { res.ok = false; res.wrong = true; }
            res.exec = E;
            return res;
        }
        if (l.empty()) {
            cur = r + cur;
        } else {
            size_t pos = cur.find(l);
            if (pos == string::npos) { res.ok = false; return res; } // should not happen
            cur.replace(pos, l.size(), r);
        }
        if ((long long)cur.size() > maxLen) { res.ok = false; res.exec = E; return res; }
        if (detectCycles) {
            uint64_t h = hashString(cur);
            if (!seen.insert(h).second) { res.ok = false; res.exec = E; return res; }
            if (seen.size() > 200000) seen.clear();
        }
    }
}

struct RNG {
    mt19937_64 gen;
    RNG(uint64_t seed) : gen(seed) {}
    uint64_t next() { return gen(); }
    int rnd(int lo, int hi) { return lo + (int)(gen() % (uint64_t)(hi - lo + 1)); }
    char rndChar() { static const char abc[3] = {'a', 'b', 'c'}; return abc[gen() % 3]; }
    string rndString(int len) { string s; s.resize(len); for (int i = 0; i < len; ++i) s[i] = rndChar(); return s; }
};

static vector<pair<string,string>> buildStrings(long long Tid) {
    int fam = (int)(Tid % 100);
    long long seed = Tid / 100;
    vector<pair<string,string>> out;
    auto add = [&](const string &s, const string &t) { out.push_back({s, t}); };
    if (fam == 1) {
        add("a", "a");
        add("a", "b");
        add("ab", "ba");
        add("abc", "b");
        return out;
    }
    RNG rng((uint64_t)seed * 0x9e3779b97f4a7c15ULL + (uint64_t)fam * 0x123456789abcdefULL + 1);
    if (fam == 2) {
        for (int it = 0; it < 100; ++it) {
            string s = rng.rndString(10);
            int l = rng.rnd(0, 9);
            int r = rng.rnd(l, 9);
            string t = s.substr(l, r - l + 1);
            if (rng.rnd(0, 99) < 60) {
                int p = rng.rnd(0, (int)t.size() - 1);
                char old = t[p];
                char nc;
                do { nc = rng.rndChar(); } while (nc == old);
                t[p] = nc;
            }
            add(s, t);
        }
        return out;
    }
    if (fam == 3) { // suffix pairs
        for (int it = 0; it < 100; ++it) {
            string base = rng.rndString(10);
            if (rng.rnd(0, 99) < 45) {
                string s = base;
                int tlen = rng.rnd(1, (int)s.size());
                add(s, s.substr(s.size() - tlen, tlen));
            } else {
                string t = base;
                int slen = rng.rnd(1, (int)t.size());
                add(t.substr(t.size() - slen, slen), t);
            }
        }
        return out;
    }
    if (fam == 4) { // prefix pairs
        for (int it = 0; it < 100; ++it) {
            string base = rng.rndString(10);
            if (rng.rnd(0, 99) < 45) {
                string s = base;
                int tlen = rng.rnd(1, (int)s.size());
                add(s, s.substr(0, tlen));
            } else {
                string t = base;
                int slen = rng.rnd(1, (int)t.size());
                add(t.substr(0, slen), t);
            }
        }
        return out;
    }
    if (fam == 5) {
        add(string(99, 'c') + "a", string(9, 'c') + "b");
        add(string(99, 'c') + "a", string(9, 'c') + "a");
        add(string(99, 'c') + "b", string(9, 'c') + "a");
        add(string(9, 'c') + "a", string(99, 'c') + "a");
        return out;
    }
    if (fam == 6) {
        add(string(599, 'c') + "a", string(99, 'c') + "b");
        add(string(599, 'c') + "a", string(99, 'c') + "a");
        string s = rng.rndString(500);
        add(s, s.substr(125, 250));
        add(s, rng.rndString(250));
        return out;
    }
    if (fam >= 7 && fam <= 16) {
        static vector<string> all;
        static bool init = false;
        if (!init) {
            for (int len = 1; len <= 6; ++len) {
                int cnt = 1;
                for (int i = 0; i < len; ++i) cnt *= 3;
                for (int mask = 0; mask < cnt; ++mask) {
                    string s(len, 'a');
                    int x = mask;
                    for (int i = len - 1; i >= 0; --i) { s[i] = (char)('a' + (x % 3)); x /= 3; }
                    all.push_back(s);
                }
            }
            init = true;
        }
        long long S = (long long)all.size();
        long long total = S * S;
        int block = fam - 7;
        long long start = total * block / 10;
        long long finish = total * (block + 1) / 10;
        for (long long idx = start; idx < finish; ++idx) {
            long long si = idx / S;
            long long ti = idx % S;
            add(all[(size_t)si], all[(size_t)ti]);
        }
        return out;
    }
    // fallback: 100 random pairs
    for (int it = 0; it < 100; ++it) {
        string s = rng.rndString(rng.rnd(1, 10));
        string t = rng.rndString(rng.rnd(1, 10));
        add(s, t);
    }
    return out;
}

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    FILE* fi = fopen(argv[1], "rb");
    FILE* fo = fopen(argv[2], "rb");
    if (!fi || !fo) { printf("POINTS 0\n"); return 0; }
    long long Tid;
    if (fscanf(fi, "%lld", &Tid) != 1 || Tid < 0 || Tid > 2000000000LL) { printf("POINTS 0\n"); return 0; }
    fclose(fi);

    offc[0] = 0;
    offc[1] = 1;
    offc[2] = offc[1] + CODE_BASE;
    offc[3] = offc[2] + CODE_BASE * CODE_BASE;
    tableSize = offc[3] + CODE_BASE * CODE_BASE * CODE_BASE;

    // Read program (bounded).
    string data;
    {
        char buf[65536];
        size_t nread;
        while ((nread = fread(buf, 1, sizeof(buf), fo)) > 0) {
            data.append(buf, nread);
            if (data.size() > 2000000) { printf("POINTS 0\n"); return 0; }
        }
    }
    fclose(fo);

    Program prog;
    string err;
    if (!parseProgram(data, prog, err)) { printf("POINTS 0\n"); return 0; }
    buildTable(prog);

    vector<pair<string,string>> tests = buildStrings(Tid);
    long long work = 0;
    bool globalAbort = false;
    clock_t startClock = clock();
    double scoreSum = 0.0;
    long long count = 0;
    for (auto &pr : tests) {
        string input = pr.first + "S" + pr.second;
        string expected = (pr.first.find(pr.second) != string::npos) ? "1" : "0";
        SimResult r = simulate(prog, input, expected, work, globalAbort, startClock);
        if (!r.ok) { printf("POINTS 0\n"); return 0; }
        long long L = (long long)input.size();
        long long C = max(2LL * L * L, 50LL);
        double P;
        if (r.exec == 0) P = 100.0;
        else {
            double Lb = 60.0 * max(0.0, (double)(2 * C - r.exec) / (double)C);
            if (Lb <= 60.0) P = Lb;
            else P = min(100.0, 60.0 + log((double)C / (double)r.exec));
        }
        if (!isfinite(P)) P = 0.0;
        P = max(0.0, min(100.0, P));
        scoreSum += P;
        ++count;
    }
    double ans = count > 0 ? scoreSum / (double)count : 0.0;
    if (!isfinite(ans)) ans = 0.0;
    ans = max(0.0, min(100.0, ans));
    printf("POINTS %.10f\n", ans);
    return 0;
}
