#include <bits/stdc++.h>
using namespace std;
using Clock = chrono::steady_clock;

static void pts(long double p) {
    if (!isfinite((double)p)) p = 0;
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    cout.setf(ios::fixed);
    cout << setprecision(10) << "POINTS " << (double)p << "\n";
}

static long long fileSize(const char* path) {
    ifstream f(path, ios::binary | ios::ate);
    if (!f) return -1;
    return (long long)f.tellg();
}

struct Instr {
    string pat, rep;
    bool ret = false;
};

struct ACAutomaton {
    static constexpr int ALPHA = 128;
    vector<array<int, ALPHA>> go;
    vector<int> fail, outMin;
    int emptyMin = INT_MAX;
    ACAutomaton() {
        go.push_back({});
        go.back().fill(-1);
        fail.push_back(0);
        outMin.push_back(INT_MAX);
    }
    int newNode() {
        go.push_back({});
        go.back().fill(-1);
        fail.push_back(0);
        outMin.push_back(INT_MAX);
        return (int)go.size() - 1;
    }
    void insert(const string &s, int idx) {
        if (s.empty()) { emptyMin = min(emptyMin, idx); return; }
        int v = 0;
        for (unsigned char ch : s) {
            if (go[v][ch] < 0) go[v][ch] = newNode();
            v = go[v][ch];
        }
        outMin[v] = min(outMin[v], idx);
    }
    void build() {
        queue<int> q;
        for (int c = 0; c < ALPHA; ++c) {
            if (go[0][c] >= 0) {
                int u = go[0][c];
                fail[u] = 0;
                q.push(u);
            } else {
                go[0][c] = 0;
            }
        }
        while (!q.empty()) {
            int v = q.front(); q.pop();
            outMin[v] = min(outMin[v], outMin[fail[v]]);
            for (int c = 0; c < ALPHA; ++c) {
                if (go[v][c] >= 0) {
                    int u = go[v][c];
                    fail[u] = go[fail[v]][c];
                    q.push(u);
                } else {
                    go[v][c] = go[fail[v]][c];
                }
            }
        }
    }
    int firstNonempty(const string &s) const {
        int v = 0, best = INT_MAX;
        for (unsigned char c : s) {
            v = go[v][c];
            best = min(best, outMin[v]);
        }
        return best;
    }
};

static uint64_t splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

static string trim(const string &s) {
    size_t l = 0, r = s.size();
    while (l < r && isspace((unsigned char)s[l])) ++l;
    while (r > l && isspace((unsigned char)s[r - 1])) --r;
    return s.substr(l, r - l);
}

static bool alnumString(const string &s) {
    for (unsigned char c : s) if (!isalnum(c)) return false;
    return true;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { pts(0); return 0; }
    if (fileSize(argv[2]) < 0 || fileSize(argv[2]) > 10'000'000) { pts(0); return 0; }
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) { pts(0); return 0; }
    long long Tid;
    if (!(in >> Tid)) { pts(0); return 0; }

    vector<Instr> prog;
    string line;
    long long longLines = 0;
    while (getline(out, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        string s = trim(line);
        if (s.empty()) continue;
        if (++longLines > 1000 || s.size() > 10000) { pts(0); return 0; }
        size_t eq = s.find('=');
        if (eq == string::npos || s.find('=', eq + 1) != string::npos) { pts(0); return 0; }
        string lhs = s.substr(0, eq), rhs = s.substr(eq + 1);
        if (!alnumString(lhs)) { pts(0); return 0; }
        bool ret = false;
        string rep;
        const string marker = "(return)";
        if (rhs.size() >= marker.size() && rhs.compare(0, marker.size(), marker) == 0) {
            ret = true;
            rep = rhs.substr(marker.size());
        } else {
            rep = rhs;
        }
        if (!alnumString(rep)) { pts(0); return 0; }
        if (lhs.size() > 3 || rep.size() > 3) { pts(0); return 0; }
        prog.push_back({lhs, rep, ret});
    }

    auto makeString = [](mt19937_64 &rng, int len) {
        string s;
        s.reserve(len);
        for (int i = 0; i < len; ++i) {
            s.push_back((char)('a' + (int)(rng() % 3)));
        }
        return s;
    };

    vector<pair<string,string>> tests; // (actual A=B input, expected output)
    uint64_t seed = splitmix64((uint64_t)Tid + 0x9e3779b97f4a7c15ULL);
    mt19937_64 rng(seed);
    vector<int> lens = {3,4,5,7,10,16,24,40,64,100,160,250,400,600,800,1000};
    for (int idx = 0; idx < (int)lens.size(); ++idx) {
        int L = lens[idx];
        string s, t;
        bool hit = (idx % 2 == 0);
        if (idx % 7 == 3) {
            // Highly repetitive cases stress matching and replacement order.
            int slen = 1 + (int)(rng() % (L - 2));
            int tlen = L - 1 - slen;
            s.assign(slen, 'a');
            t.assign(tlen, (idx % 3 == 0 ? 'b' : 'a'));
        } else if (hit && L >= 3) {
            int maxT = max(1, (L - 1) / 2);
            int tlen = 1 + (int)(rng() % maxT);
            int slen = L - 1 - tlen;
            s = makeString(rng, slen);
            int pos = (int)(rng() % (slen - tlen + 1));
            t = s.substr(pos, tlen);
        } else {
            int slen = 1 + (int)(rng() % (L - 2));
            int tlen = L - 1 - slen;
            s = makeString(rng, slen);
            t = makeString(rng, tlen);
        }
        string inp = s + "S" + t;
        string ans = (s.find(t) != string::npos) ? "1" : "0";
        tests.emplace_back(inp, ans);
    }

    ACAutomaton ac;
    for (int i = 0; i < (int)prog.size(); ++i) ac.insert(prog[i].pat, i);
    ac.build();

    auto start = Clock::now();
    long double sumP = 0;
    for (auto &tc : tests) {
        const string &input = tc.first;
        const string &expected = tc.second;
        long long l = (long long)input.size();
        long long C = max(2LL * l * l, 50LL);
        long long limitExec = 2LL * C;
        long long maxLen = 2LL * (2LL * l + 10LL);
        string cur = input;
        long long E = 0;
        bool bad = false;
        while (true) {
            if ((E & 1023) == 0 && chrono::duration<double>(Clock::now() - start).count() > 8.8) {
                bad = true; break;
            }
            int which = min(ac.emptyMin, ac.firstNonempty(cur));
            if (which == INT_MAX) which = -1;
            if (which < 0) break;
            ++E;
            if (E > limitExec) { bad = true; break; }
            const Instr &ins = prog[which];
            if (ins.ret) {
                cur = ins.rep;
                break;
            }
            size_t pos = cur.find(ins.pat);
            cur.replace(pos, ins.pat.size(), ins.rep);
            if ((long long)cur.size() > maxLen) { bad = true; break; }
        }
        if (bad || cur != expected) { pts(0); return 0; }

        long double P;
        if (E == 0) {
            P = 100;
        } else if (E >= C) {
            P = 60.0L * max((long double)0, (long double)(2 * C - E) / (long double)C);
        } else {
            P = min((long double)100, 60.0L + logl((long double)C / (long double)E));
        }
        sumP += P;
    }
    pts(sumP / (long double)tests.size());
    return 0;
}
