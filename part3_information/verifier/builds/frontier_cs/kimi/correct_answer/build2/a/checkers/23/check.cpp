#include <bits/stdc++.h>
#include <sys/stat.h>
using namespace std;

struct Instruction { string lhs,rhs; bool returns; int order; };
struct Node {
    char ch = 0;
    int prev = -1,next = -1;
    uint64_t key = 0;
    int match[3] = {-1,-1,-1};
    int matches = 0;
};

struct Interpreter {
    static constexpr uint64_t GAP = uint64_t(1) << 40;
    vector<Instruction> program;
    unordered_map<string,int> pattern_id;
    vector<Node> nodes;
    vector<int> free_nodes;
    struct Compare {
        vector<Node> *nodes;
        bool operator()(int a, int b) const {
            if ((*nodes)[a].key != (*nodes)[b].key) return (*nodes)[a].key < (*nodes)[b].key;
            return a < b;
        }
    };
    Compare compare;
    vector<set<int,Compare>> occurrences;
    set<pair<int,int>> active;
    int empty_pattern = -1;

    Interpreter(vector<Instruction> p) : program(std::move(p)), compare{&nodes} {
        for (int i = 0; i < int(program.size()); ++i) occurrences.emplace_back(compare);
        for (int i = 0; i < int(program.size()); ++i) {
            pattern_id[program[i].lhs] = i;
            if (program[i].lhs.empty()) empty_pattern = i;
        }
        nodes.emplace_back();
        nodes.emplace_back();
        nodes[0].next = 1;
        nodes[1].prev = 0;
    }

    void activate(int id, bool was_empty) {
        if (was_empty) active.insert({program[id].order,id});
    }
    void deactivate(int id, bool now_empty) {
        if (now_empty) active.erase({program[id].order,id});
    }
    void erase_matches(int u) {
        for (int i = 0; i < nodes[u].matches; ++i) {
            int id = nodes[u].match[i];
            occurrences[id].erase(u);
            deactivate(id,occurrences[id].empty());
        }
        nodes[u].matches = 0;
        nodes[u].match[0] = nodes[u].match[1] = nodes[u].match[2] = -1;
    }
    void find_matches(int u) {
        if (u == 0 || u == 1) return;
        string text;
        int at = u;
        for (int len = 1; len <= 3; ++len) {
            if (at == 1 || at == -1) break;
            text.push_back(nodes[at].ch);
            auto it = pattern_id.find(text);
            if (it != pattern_id.end() && !text.empty()) {
                int id = it->second;
                bool empty = occurrences[id].empty();
                occurrences[id].insert(u);
                activate(id,empty);
                nodes[u].match[nodes[u].matches++] = id;
            }
            at = nodes[at].next;
        }
    }
    void rematch(int u) {
        if (u == 0 || u == 1 || u == -1) return;
        erase_matches(u);
        find_matches(u);
    }
    void renumber() {
        for (auto &s : occurrences) s.clear();
        active.clear();
        int pos = 0;
        for (int u = 0; u != -1; u = nodes[u].next) nodes[u].key = ++pos*GAP;
        for (int u = nodes[0].next; u != 1; u = nodes[u].next) {
            nodes[u].matches = 0;
            nodes[u].match[0] = nodes[u].match[1] = nodes[u].match[2] = -1;
            find_matches(u);
        }
    }
    int new_node(char ch, int left, int right) {
        if (nodes[left].key+1 >= nodes[right].key) renumber();
        int u;
        if (!free_nodes.empty()) { u = free_nodes.back(); free_nodes.pop_back(); nodes[u] = Node(); }
        else { u = nodes.size(); nodes.emplace_back(); }
        nodes[u].ch = ch;
        nodes[u].prev = left; nodes[u].next = right;
        nodes[u].key = nodes[left].key + (nodes[right].key-nodes[left].key)/2;
        nodes[left].next = u; nodes[right].prev = u;
        return u;
    }
    void remove_node(int u) {
        erase_matches(u);
        int left = nodes[u].prev,right = nodes[u].next;
        nodes[left].next = right; nodes[right].prev = left;
        free_nodes.push_back(u);
    }

    bool run(const string &initial, const string &expected, long long &executed, string &actual) {
        nodes.clear(); free_nodes.clear();
        nodes.emplace_back(); nodes.emplace_back();
        nodes[0].next = 1; nodes[1].prev = 0;
        int length = initial.size();
        int left = 0;
        for (char c : initial) {
            int u = nodes.size(); nodes.emplace_back();
            nodes[u].ch = c; nodes[u].prev = left; nodes[u].next = 1;
            nodes[left].next = u; nodes[1].prev = u; left = u;
        }
        renumber();
        long long limit = 2*max(2LL*length*length,50LL);
        int max_length = 2*(2*length+10);
        executed = 0;
        while (true) {
            int id = -1,start = -1;
            if (!active.empty()) id = active.begin()->second;
            if (empty_pattern >= 0 && (id < 0 || program[empty_pattern].order < program[id].order)) {
                id = empty_pattern;
                start = nodes[0].next;
            } else if (id >= 0) start = *occurrences[id].begin();
            if (id < 0) {
                actual.clear();
                for (int u = nodes[0].next; u != 1; u = nodes[u].next) actual.push_back(nodes[u].ch);
                return actual == expected;
            }
            if (executed >= limit) return false;
            ++executed;
            if (program[id].returns) { actual = program[id].rhs; return actual == expected; }
            vector<int> predecessors;
            int before = start == 1 ? 0 : nodes[start].prev;
            for (int u = before; u != 0 && u != -1 && predecessors.size() < 2; u = nodes[u].prev) predecessors.push_back(u);
            int after = start;
            for (int i = 0; i < int(program[id].lhs.size()); ++i) {
                int next = nodes[after].next;
                remove_node(after);
                after = next;
                --length;
            }
            before = after == 1 ? nodes[1].prev : nodes[after].prev;
            if (program[id].lhs.empty()) before = 0;
            vector<int> inserted;
            int at = before;
            for (char c : program[id].rhs) {
                at = new_node(c,at,after);
                inserted.push_back(at);
                ++length;
            }
            if (length > max_length) return false;
            for (int u : inserted) rematch(u);
            for (int u : predecessors) rematch(u);
        }
    }
};

int main(int argc, char **argv) {
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    struct stat st;
    if (stat(argv[2],&st) != 0 || st.st_size > 100000) { cout << "POINTS 0\n"; return 0; }
    ifstream out(argv[2],ios::binary);
    vector<Instruction> instructions;
    unordered_map<string,char> seen;
    string line;
    int order = 0;
    while (getline(out,line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty() || ++order > 1000) { cout << "POINTS 0\n"; return 0; }
        size_t eq = line.find('=');
        if (eq == string::npos || line.find('=',eq+1) != string::npos) { cout << "POINTS 0\n"; return 0; }
        Instruction ins;
        ins.lhs = line.substr(0,eq);
        string right = line.substr(eq+1);
        ins.returns = right.rfind("(return)",0) == 0;
        ins.rhs = ins.returns ? right.substr(8) : right;
        ins.order = order-1;
        if (ins.lhs.size() > 3 || ins.rhs.size() > 3) { cout << "POINTS 0\n"; return 0; }
        auto valid = [](const string &s) { return all_of(s.begin(),s.end(),[](unsigned char c){return isalnum(c) != 0;}); };
        if (!valid(ins.lhs) || !valid(ins.rhs)) { cout << "POINTS 0\n"; return 0; }
        if (!seen.count(ins.lhs)) { seen[ins.lhs] = 1; instructions.push_back(ins); }
    }

    ifstream ref(argv[3]);
    vector<string> tests;
    while (getline(ref,line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (!line.empty()) tests.push_back(line);
    }
    if (tests.empty() || tests.size() > 1000) { cout << "POINTS 0\n"; return 0; }
    Interpreter interpreter(instructions);
    double total = 0;
    for (const string &test : tests) {
        size_t separator = test.find('S');
        if (separator == string::npos || separator == 0 || separator+1 >= test.size() || test.find('S',separator+1) != string::npos || test.size() < 3 || test.size() > 1000) {
            cout << "POINTS 0\n"; return 0;
        }
        string s = test.substr(0,separator),t = test.substr(separator+1);
        string expected = s.find(t) == string::npos ? "0" : "1",actual;
        long long executed;
        if (!interpreter.run(test,expected,executed,actual)) { cout << "POINTS 0\n"; return 0; }
        long long test_length = test.size();
        long long C = max(2LL*test_length*test_length,50LL);
        double points;
        if (executed == 0) points = 100;
        else {
            double low = 60.0*max(0.0,(2.0*C-executed)/C);
            points = low <= 60 ? low : min(100.0,60.0+log(double(C)/executed));
        }
        total += points;
    }
    cout << setprecision(12) << "POINTS " << total/tests.size() << '\n';
}
