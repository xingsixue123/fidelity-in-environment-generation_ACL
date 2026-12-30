#include <bits/stdc++.h>
using namespace std;
using Clock = chrono::steady_clock;

struct Instr {
    string pat, rep;
    bool ret = false;
};

static uint64_t splitmix64(uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

struct Rng {
    uint64_t s;
    Rng(uint64_t seed) : s(seed) {}
    uint64_t next() { s += 0x9e3779b97f4a7c15ULL; return splitmix64(s); }
    int mod(int m) { return (int)(next() % (uint64_t)m); }
};

static string randStr(Rng& r, int len, const string& alpha) {
    string s;
    s.reserve(len);
    for (int i = 0; i < len; i++) s.push_back(alpha[r.mod((int)alpha.size())]);
    return s;
}

struct Case { int ls, lt, mode; };

static vector<Case> buildSpecs() {
    return {
        {1,1,1}, {1,1,2}, {2,1,1}, {3,3,3}, {5,5,1}, {12,9,1},
        {30,25,2}, {80,60,2}, {200,150,2}, {600,399,2}
    };
}

static pair<string,string> genCase(uint64_t tid, int idx, const Case& c) {
    Rng r(splitmix64(tid * 0x9e3779b97f4a7c15ULL + (uint64_t)idx * 0xbf58476d1ce4e5b9ULL + 12345));
    int ls = max(1, c.ls), lt = max(1, c.lt);
    if (ls + lt + 1 > 1000) lt = max(1, 1000 - ls - 1);
    if (ls + lt + 1 < 3) lt = max(1, 3 - ls - 1);
    string alpha = "abc";
    string s, t;
    if (c.mode == 1) {
        s = randStr(r, ls, alpha);
        if (lt > ls) lt = ls;
        int pos = r.mod(ls - lt + 1);
        t = s.substr(pos, lt);
    } else if (c.mode == 2) {
        // Force a negative by using a character or length that cannot occur.
        s = randStr(r, ls, "ab");
        if (lt > ls) {
            t = randStr(r, lt, alpha);
        } else {
            t = randStr(r, lt, alpha);
            if (t.find('c') == string::npos) t[r.mod(lt)] = 'c';
        }
    } else if (c.mode == 3) {
        s = randStr(r, ls, alpha);
        t = s;
    } else {
        s = randStr(r, ls, alpha);
        t = randStr(r, lt, alpha);
    }
    // Guarantee non-empty.
    if (s.empty()) s = "a";
    if (t.empty()) t = "a";
    // Guarantee the length constraint by shrinking if necessary.
    while ((int)s.size() + (int)t.size() + 1 > 1000) {
        if ((int)s.size() >= (int)t.size() && (int)s.size() > 1) s.pop_back();
        else if ((int)t.size() > 1) t.pop_back();
        else break;
    }
    return {s, t};
}

static int findFirst(const vector<Instr>& prog, const string& S) {
    for (int i = 0; i < (int)prog.size(); i++) {
        if (S.find(prog[i].pat) != string::npos) return i;
    }
    return -1;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    if (!in) { cout << "POINTS 0\n"; return 0; }
    long long Tid;
    if (!(in >> Tid)) { cout << "POINTS 0\n"; return 0; }

    ifstream out(argv[2]);
    if (!out) { cout << "POINTS 0\n"; return 0; }
    // A valid A=B program is at most 1000 short lines; reject oversized files
    // before getline can allocate an unbounded line.
    {
        out.seekg(0, ios::end);
        streamoff sz = out.tellg();
        out.seekg(0, ios::beg);
        if (sz < 0 || sz > 1000000) { cout << "POINTS 0\n"; return 0; }
    }
    vector<string> raw;
    string line;
    bool lineTooLong = false;
    while (getline(out, line)) {
        if (line.size() > 1000) { lineTooLong = true; break; }
        if (!line.empty() && line.back() == '\r') line.pop_back();
        // trim leading/trailing ASCII whitespace
        size_t a = 0, b = line.size();
        while (a < b && isspace((unsigned char)line[a])) a++;
        while (b > a && isspace((unsigned char)line[b-1])) b--;
        string z = line.substr(a, b - a);
        if (z.empty()) {
            if (raw.empty()) continue;
            raw.push_back(z);
        } else {
            raw.push_back(z);
        }
        if (raw.size() > 2000) break;
    }
    if (lineTooLong) { cout << "POINTS 0\n"; return 0; }
    while (!raw.empty() && raw.back().empty()) raw.pop_back();
    if (raw.empty() || raw.size() > 1000) { cout << "POINTS 0\n"; return 0; }
    vector<Instr> prog;
    prog.reserve(raw.size());
    for (const string& z : raw) {
        if (z.empty()) { cout << "POINTS 0\n"; return 0; }
        for (char ch : z) {
            if (!(isalnum((unsigned char)ch) || ch == '=' || ch == '(' || ch == ')')) {
                cout << "POINTS 0\n"; return 0;
            }
        }
        size_t eq = z.find('=');
        if (eq == string::npos || z.find('=', eq + 1) != string::npos) { cout << "POINTS 0\n"; return 0; }
        string lhs = z.substr(0, eq);
        string rhs = z.substr(eq + 1);
        bool ret = false;
        if (rhs.size() >= 8 && rhs.substr(0, 8) == "(return)") {
            ret = true;
            rhs = rhs.substr(8);
        }
        auto alnumOnly = [](const string& s) {
            for (char ch : s) if (!isalnum((unsigned char)ch)) return false;
            return true;
        };
        if (!alnumOnly(lhs) || !alnumOnly(rhs)) { cout << "POINTS 0\n"; return 0; }
        if (lhs.size() > 3 || rhs.size() > 3) { cout << "POINTS 0\n"; return 0; }
        prog.push_back({lhs, rhs, ret});
    }

    vector<Case> specs = buildSpecs();
    double sumP = 0.0;
    int cases = 0;
    Clock::time_point start = Clock::now();
    for (int idx = 0; idx < (int)specs.size(); idx++) {
        auto pr = genCase((uint64_t)Tid, idx, specs[idx]);
        string s = pr.first, t = pr.second;
        string input = s + "S" + t;
        int L = (int)input.size();
        long long C = max(2LL * L * L, 50LL);
        long long maxExec = 2LL * C;
        long long maxLen = 2LL * (2LL * L + 10LL);
        bool expected = (s.find(t) != string::npos);
        string S = input;
        long long E = 0;
        bool ok = true;
        bool returned = false;
        string finalS;
        while (true) {
            int fi = -1;
            for (int i = 0; i < (int)prog.size(); i++) {
                if (S.find(prog[i].pat) != string::npos) { fi = i; break; }
            }
            if (fi < 0) { finalS = S; break; }
            if (E >= maxExec) { ok = false; break; }
            E++;
            const Instr& ins = prog[fi];
            if (ins.ret) {
                finalS = ins.rep;
                returned = true;
                if ((long long)finalS.size() > maxLen) ok = false;
                break;
            } else {
                size_t pos = S.find(ins.pat);
                S.replace(pos, ins.pat.size(), ins.rep);
                if ((long long)S.size() > maxLen) { ok = false; break; }
            }
            if ((E & 8191) == 0) {
                double sec = chrono::duration<double>(Clock::now() - start).count();
                if (sec > 9.0) { ok = false; break; }
            }
        }
        (void)returned;
        bool correct = ok && (finalS == (expected ? "1" : "0"));
        double P = 0.0;
        if (correct) {
            if (E == 0) P = 100.0;
            else {
                double Lw = 60.0 * max(0.0, (2.0 * (double)C - (double)E) / (double)C);
                if (Lw <= 60.0) P = Lw;
                else P = min(100.0, 60.0 + log((double)C / (double)E));
            }
        }
        if (!(P >= 0.0)) P = 0.0;
        if (P > 100.0) P = 100.0;
        sumP += P;
        cases++;
    }
    double P = cases ? sumP / cases : 0.0;
    if (!(P >= 0.0)) P = 0.0;
    if (P > 100.0) P = 100.0;
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << P << "\n";
    return 0;
}
