#include <bits/stdc++.h>
using namespace std;

struct Rule {
    string lhs, rhs;
    bool ret;
};

struct SplitMix {
    uint64_t state;
    explicit SplitMix(uint64_t s) : state(s) {}
    uint64_t next() {
        uint64_t z = (state += 0x9e3779b97f4a7c15ULL);
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return z ^ (z >> 31);
    }
    int rnd(int n) { return n <= 0 ? 0 : (int)(next() % (uint64_t)n); }
};

static bool is_alnum_char(char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
}

static bool all_alnum(const string &s) {
    for (char c : s) if (!is_alnum_char(c)) return false;
    return true;
}

struct RunResult {
    bool ok = false;
    long long steps = 0;
    string output;
};

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    ifstream fout(argv[2]);
    if (!fin || !fout) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::end);
    if ((long long)fout.tellg() > 1000000LL) { cout << "POINTS 0\n"; return 0; }
    fout.seekg(0, ios::beg);
    long long tid;
    if (!(fin >> tid) || tid < 0 || tid > 2000000000LL) { cout << "POINTS 0\n"; return 0; }

    vector<string> raw;
    string line;
    while (getline(fout, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        raw.push_back(line);
    }
    while (!raw.empty() && raw.back().empty()) raw.pop_back();
    if ((int)raw.size() > 1000) { cout << "POINTS 0\n"; return 0; }

    vector<Rule> rules;
    for (const string &ln : raw) {
        if (ln.empty()) { cout << "POINTS 0\n"; return 0; }
        int eq = -1;
        for (int i = 0; i < (int)ln.size(); ++i) {
            char c = ln[i];
            if (c == '=') {
                if (eq != -1) { cout << "POINTS 0\n"; return 0; }
                eq = i;
            } else if (!is_alnum_char(c) && c != '(' && c != ')') {
                cout << "POINTS 0\n"; return 0;
            }
        }
        if (eq < 0) { cout << "POINTS 0\n"; return 0; }
        string lhs = ln.substr(0, eq);
        string rhs = ln.substr(eq + 1);
        if ((int)lhs.size() > 3 || !all_alnum(lhs)) { cout << "POINTS 0\n"; return 0; }
        bool ret = false;
        if (rhs.rfind("(return)", 0) == 0) {
            ret = true;
            rhs = rhs.substr(8);
        }
        if ((int)rhs.size() > 3 || !all_alnum(rhs)) { cout << "POINTS 0\n"; return 0; }
        rules.push_back({lhs, rhs, ret});
    }

    struct ACNode {
        array<int,256> nxt;
        int fail = 0;
        int ownPat = -1;
        int bestRule = INT_MAX;
        int bestPat = -1;
    };
    vector<ACNode> ac;
    auto new_node = [&]() {
        ACNode nd;
        nd.nxt.fill(-1);
        ac.push_back(nd);
        return (int)ac.size() - 1;
    };
    new_node();
    vector<int> patRule, patLen;
    int firstEmpty = INT_MAX;
    unordered_map<string,int> patId;
    for (int i = 0; i < (int)rules.size(); ++i) {
        if (rules[i].lhs.empty()) {
            firstEmpty = min(firstEmpty, i);
            continue;
        }
        auto itp = patId.find(rules[i].lhs);
        if (itp != patId.end()) continue;
        int pid = (int)patRule.size();
        patId[rules[i].lhs] = pid;
        patRule.push_back(i);
        patLen.push_back((int)rules[i].lhs.size());
        int v = 0;
        for (unsigned char ch : rules[i].lhs) {
            if (ac[v].nxt[ch] == -1) ac[v].nxt[ch] = new_node();
            v = ac[v].nxt[ch];
        }
        ac[v].ownPat = pid;
    }
    vector<int> order;
    for (int c = 0; c < 256; ++c) {
        int u = ac[0].nxt[c];
        if (u != -1) {
            ac[u].fail = 0;
            order.push_back(u);
        } else {
            ac[0].nxt[c] = 0;
        }
    }
    for (size_t qi = 0; qi < order.size(); ++qi) {
        int v = order[qi];
        int f = ac[v].fail;
        if (ac[f].bestRule < ac[v].bestRule) {
            ac[v].bestRule = ac[f].bestRule;
            ac[v].bestPat = ac[f].bestPat;
        }
        if (ac[v].ownPat != -1) {
            int pid = ac[v].ownPat;
            if (patRule[pid] < ac[v].bestRule) {
                ac[v].bestRule = patRule[pid];
                ac[v].bestPat = pid;
            }
        }
        for (int c = 0; c < 256; ++c) {
            int u = ac[v].nxt[c];
            if (u != -1) {
                ac[u].fail = ac[f].nxt[c];
                order.push_back(u);
            } else {
                ac[v].nxt[c] = ac[f].nxt[c];
            }
        }
    }

    auto run_one = [&](const string &init, const chrono::steady_clock::time_point &start) -> RunResult {
        RunResult res;
        string cur = init;
        long long L = (long long)init.size();
        long long max_len = 2LL * (2LL * L + 10LL);
        long long max_steps = 2LL * max(2LL * L * L, 50LL);
        if ((long long)cur.size() > max_len) return res;
        long long steps = 0;
        while (true) {
            int bestRule = firstEmpty;
            int bestPos = 0, bestLen = 0;
            int state = 0;
            int limitPos = (int)cur.size();
            for (int pos = 0; pos < limitPos; ++pos) {
                state = ac[state].nxt[(unsigned char)cur[pos]];
                int rr = ac[state].bestRule;
                if (rr < bestRule) {
                    bestRule = rr;
                    int pid = ac[state].bestPat;
                    bestLen = patLen[pid];
                    bestPos = pos - bestLen + 1;
                    if (bestRule == 0) break;
                }
            }
            if (bestRule == INT_MAX) {
                res.ok = true;
                res.steps = steps;
                res.output = cur;
                return res;
            }
            if (steps >= max_steps) return res;
            const Rule &r = rules[bestRule];
            if (r.ret) {
                cur = r.rhs;
            } else {
                cur.replace((size_t)bestPos, (size_t)bestLen, r.rhs);
            }
            ++steps;
            if ((long long)cur.size() > max_len) return res;
            if ((steps & 4095LL) == 0) {
                double elapsed = chrono::duration<double>(chrono::steady_clock::now() - start).count();
                if (elapsed > 8.0) return res;
            }
        }
    };

    vector<pair<string,string>> cases;
    SplitMix rng((uint64_t)tid * 0x9e3779b97f4a7c15ULL + 0x123456789abcdefULL);
    int lens[5] = {0,0,0,0,0};
    lens[0] = 3 + rng.rnd(8);
    lens[1] = 30 + rng.rnd(51);
    lens[2] = 150 + rng.rnd(101);
    lens[3] = 450 + rng.rnd(101);
    lens[4] = 900 + rng.rnd(101);
    for (int ci = 0; ci < 5; ++ci) {
        int total = lens[ci];
        int slen = 1 + rng.rnd(total - 2);
        int tlen = total - 1 - slen;
        string s(slen, 'a');
        for (char &c : s) c = "abc"[rng.rnd(3)];
        string t;
        bool want_true = (ci % 2 == 0);
        if (want_true && tlen <= slen) {
            int pos = rng.rnd(slen - tlen + 1);
            t = s.substr(pos, tlen);
        } else {
            for (int tries = 0; tries < 200; ++tries) {
                t.assign(tlen, 'a');
                for (char &c : t) c = "abc"[rng.rnd(3)];
                if (s.find(t) == string::npos) break;
            }
            if (s.find(t) != string::npos) {
                t[0] = (t[0] == 'a' ? 'b' : 'a');
            }
        }
        cases.push_back({s, t});
    }

    auto start = chrono::steady_clock::now();
    double total_score = 0.0;
    for (auto &pr : cases) {
        const string &s = pr.first, &t = pr.second;
        string init = s + "S" + t;
        string expected = (s.find(t) != string::npos ? "1" : "0");
        RunResult rr = run_one(init, start);
        if (!rr.ok || rr.output != expected) continue;
        long long l = (long long)init.size();
        long long C = max(2LL * l * l, 50LL);
        double P;
        if (rr.steps == 0) {
            P = 100.0;
        } else {
            double L = 60.0 * max(0.0, (2.0 * (double)C - (double)rr.steps) / (double)C);
            if (L <= 60.0) P = max(0.0, min(100.0, L));
            else {
                double r = (double)C / (double)rr.steps;
                P = max(0.0, min(100.0, 60.0 + log(r)));
            }
        }
        total_score += P;
    }
    double ans = total_score / (double)cases.size();
    ans = max(0.0, min(100.0, ans));
    cout.setf(ios::fixed); cout << setprecision(10) << "POINTS " << ans << "\n";
    return 0;
}
