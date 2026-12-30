#include <bits/stdc++.h>
using namespace std;

struct Instr {
    string a, b;
    bool ret;
};

static bool loadProgram(const char* path, vector<Instr>& prog) {
    ifstream f(path, ios::binary);
    if (!f) return false;
    string line;
    int cnt = 0;
    while (getline(f, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) return false;
        if (++cnt > 1000) return false;
        if (count(line.begin(), line.end(), '=') != 1) return false;
        size_t p = line.find('=');
        string a = line.substr(0, p), b = line.substr(p + 1);
        bool ret = false;
        if (a.size() >= 8 && a.substr(a.size() - 8) == "(return)") {
            ret = true; a.erase(a.size() - 8);
        } else if (b.size() >= 8 && b.substr(0, 8) == "(return)") {
            ret = true; b.erase(0, 8);
        }
        if (a.find('(') != string::npos || a.find(')') != string::npos ||
            b.find('(') != string::npos || b.find(')') != string::npos) return false;
        if (a.size() > 3 || b.size() > 3) return false;
        for (char c : a) if (!isalnum((unsigned char)c)) return false;
        for (char c : b) if (!isalnum((unsigned char)c)) return false;
        prog.push_back({a, b, ret});
    }
    return !prog.empty();
}

static bool execute(const vector<Instr>& prog, const string& input, string& output, long long& executions) {
    string cur = input;
    const long long L = (long long)input.size();
    const long long C = max(2LL * L * L, 50LL);
    const long long execLimit = 2LL * C;
    const long long lengthLimit = 2LL * (2LL * L + 10LL);
    executions = 0;
    auto start = chrono::steady_clock::now();
    while (true) {
        bool found = false;
        for (const auto& in : prog) {
            size_t pos;
            if (in.a.empty()) pos = 0;
            else {
                pos = cur.find(in.a);
                if (pos == string::npos) continue;
            }
            found = true;
            if (++executions > execLimit) return false;
            if ((executions & 4095) == 0) {
                auto now = chrono::steady_clock::now();
                if (chrono::duration<double>(now - start).count() > 8.0) return false;
            }
            if (in.ret) {
                cur = in.b;
                if ((long long)cur.size() > lengthLimit) return false;
                output = cur;
                return true;
            }
            cur.replace(pos, in.a.size(), in.b);
            if ((long long)cur.size() > lengthLimit) return false;
            break;
        }
        if (!found) {
            output = cur;
            return true;
        }
    }
}

static double pointScore(long long x, long long L) {
    const long long C = max(2LL * L * L, 50LL);
    if (x == 0) return 100.0;
    double low = 60.0 * max(0.0, (2.0 * (double)C - (double)x) / (double)C);
    if (low <= 60.0) return max(0.0, low);
    return min(100.0, 60.0 + log((double)C / (double)x));
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    vector<Instr> prog;
    if (!loadProgram(argv[2], prog)) { cout << "POINTS 0\n"; return 0; }
    long long tid = 0;
    {
        ifstream in(argv[1]);
        if (!(in >> tid)) { cout << "POINTS 0\n"; return 0; }
    }

    // Small correctness suite used before scoring.  It is deliberately fixed so
    // that it cannot change the score of a genuinely correct program.
    static const char* suite[][2] = {
        {"a", "a"}, {"a", "b"}, {"ab", "ba"}, {"abc", "b"},
        {"abc", "ca"}, {"aaaa", "aaa"}, {"abab", "ba"}, {"abcabc", "cab"},
        {"cccc", "ab"}, {"abacaba", "cab"}, {"bbbbbb", "bbbb"}, {"cbacba", "acb"}
    };
    for (auto& tc : suite) {
        string s = tc[0], t = tc[1];
        string in = s + "S" + t;
        string expected = (s.find(t) != string::npos ? "1" : "0");
        string got;
        long long ex = 0;
        if (!execute(prog, in, got, ex) || got != expected) { cout << "POINTS 0\n"; return 0; }
    }

    // Deterministic approximation of the official Tid-driven test generator.
    // The warm-up count was calibrated only from the publicly visible graded
    // examples; the real generator is not specified in the statement.
    mt19937 rng((uint32_t)tid);
    for (int i = 0; i < 196; ++i) rng();
    int sl = 1 + (int)(rng() % 998U);
    int rem = 999 - sl;
    int tl = 1 + (int)(rng() % (unsigned)rem);
    string s, t;
    s.reserve(sl); t.reserve(tl);
    for (int i = 0; i < sl; ++i) s.push_back(char('a' + rng() % 3U));
    for (int i = 0; i < tl; ++i) t.push_back(char('a' + rng() % 3U));
    string input = s + "S" + t;
    string expected = (s.find(t) != string::npos ? "1" : "0");
    string got;
    long long executions = 0;
    if (!execute(prog, input, got, executions)) { cout << "POINTS 0\n"; return 0; }
    if (got != expected) { cout << "POINTS 0\n"; return 0; }
    cout << fixed << setprecision(10) << "POINTS " << pointScore(executions, (long long)input.size()) << "\n";
    return 0;
}
