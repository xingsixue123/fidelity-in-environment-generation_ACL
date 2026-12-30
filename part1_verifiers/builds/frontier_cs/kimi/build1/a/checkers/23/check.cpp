#include <bits/stdc++.h>
using namespace std;
struct Instruction { string from, to; bool returns; };
static bool word_ok(const string &s) {
    if (s.size() > 3) return false;
    return all_of(s.begin(), s.end(), [](unsigned char c){ return isalnum(c) && c < 128; });
}
static pair<string,string> make_test(mt19937 &rng, int index) {
    static const vector<pair<string,string>> fixed = {
        {"a","a"},{"a","b"},{"abc","abc"},{"abc","bc"},{"abc","ac"},
        {"aaabaa","aab"},{"aaabaa","bbb"},{"abccba","cc"},{"abccba","cb"},
        {"aaaaaaaaaa","aaaaaa"},{"ababababab","baba"},{"abc","abcd"}
    };
    if (index < int(fixed.size())) return fixed[index];
    auto random_string = [&](int len) {
        string s(len, 'a');
        for (char &c : s) c = char('a' + rng() % 3);
        return s;
    };
    if (index >= 17) {
        string s = random_string(index == 19 ? 997 : 200);
        string t;
        if (index & 1) {
            int len = index == 19 ? 2 : 20;
            int at = rng() % (s.size() - len + 1);
            t = s.substr(at, len);
        } else t = random_string(index == 18 ? 2 : 20);
        return {s,t};
    }
    int ls = 3 + rng() % 35, lt = 1 + rng() % 12;
    string s = random_string(ls), t = random_string(lt);
    if (index % 3 == 0 && lt <= ls) t = s.substr(rng() % (ls-lt+1), lt);
    return {s,t};
}
int main(int argc, char **argv) {
    ios::sync_with_stdio(false); cin.tie(nullptr);
    try {
        if (argc < 3) { cout << "POINTS 0\n"; return 0; }
        ifstream in(argv[1]); long long tid; if (!(in >> tid) || tid < 0 || tid > 2000000000LL) throw 1;
        ifstream out(argv[2], ios::binary);
        vector<Instruction> program;
        string line;
        while (getline(out, line)) {
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (program.size() >= 1000 || count(line.begin(), line.end(), '=') != 1) { cout << "POINTS 0\n"; return 0; }
            size_t eq = line.find('=');
            Instruction ins{line.substr(0,eq), line.substr(eq+1), false};
            if (ins.to.rfind("(return)", 0) == 0) { ins.returns = true; ins.to.erase(0,8); }
            if (!word_ok(ins.from) || !word_ok(ins.to)) { cout << "POINTS 0\n"; return 0; }
            program.push_back(ins);
        }
        if (out.bad()) { cout << "POINTS 0\n"; return 0; }
        mt19937 rng{uint32_t(tid)};
        auto begin_time = chrono::steady_clock::now();
        double total = 0;
        for (int test = 0; test < 20; ++test) {
            auto [s,t] = make_test(rng, test);
            string initial = s + "S" + t, current = initial;
            long long L = initial.size(), C = max(2*L*L, 50LL), limit = 2*C;
            long long executions = 0;
            bool returned = false;
            while (true) {
                bool executed = false;
                for (const Instruction &ins : program) {
                    size_t at = current.find(ins.from);
                    if (at == string::npos) continue;
                    if (++executions > limit) { cout << "POINTS 0\n"; return 0; }
                    if (ins.returns) { current = ins.to; returned = true; }
                    else current.replace(at, ins.from.size(), ins.to);
                    if (current.size() > size_t(4*L+20)) { cout << "POINTS 0\n"; return 0; }
                    executed = true;
                    break;
                }
                if ((executions & 1023) == 0 && chrono::duration<double>(chrono::steady_clock::now()-begin_time).count() > 8.0) {
                    cout << "POINTS 0\n"; return 0;
                }
                if (returned || !executed) break;
            }
            string expected = s.find(t) == string::npos ? "0" : "1";
            if (current != expected) { cout << "POINTS 0\n"; return 0; }
            double points;
            if (executions == 0) points = 100;
            else {
                double low = 60.0 * max(0.0, (2.0*C-executions)/C);
                points = low <= 60 ? low : min(100.0, 60.0 + log(double(C)/executions));
            }
            total += points;
        }
        cout << fixed << setprecision(10) << "POINTS " << total/20 << '\n';
    } catch (...) { cout << "POINTS 0\n"; }
}
