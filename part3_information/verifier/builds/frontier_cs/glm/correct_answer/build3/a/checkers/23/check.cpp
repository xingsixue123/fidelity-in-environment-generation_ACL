#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

using namespace std;

struct Instruction {
    string pattern, replacement;
    bool isReturn;
};

struct Aho {
    struct Node {
        unordered_map<char,int> next;
        int fail = 0, patternLine = -1, bestThrough = -1;
    };
    vector<Node> nodes;
    Aho() { nodes.push_back(Node()); }

    void add(const string &s, int line) {
        int current = 0;
        for (char ch : s) {
            auto it = nodes[current].next.find(ch);
            if (it == nodes[current].next.end()) {
                nodes[current].next[ch] = nodes.size();
                nodes.push_back(Node());
                current = nodes.size() - 1;
            } else current = it->second;
        }
        if (nodes[current].patternLine == -1) nodes[current].patternLine = line;
    }

    void build() {
        vector<int> queue;
        for (const auto &entry : nodes[0].next) {
            nodes[entry.second].fail = 0;
            queue.push_back(entry.second);
        }
        for (size_t head = 0; head < queue.size(); ++head) {
            int u = queue[head];
            for (const auto &entry : nodes[u].next) {
                char ch = entry.first;
                int v = entry.second, f = nodes[u].fail;
                while (f && !nodes[f].next.count(ch)) f = nodes[f].fail;
                nodes[v].fail = nodes[f].next.count(ch) && nodes[f].next[ch] != v ? nodes[f].next[ch] : 0;
                queue.push_back(v);
            }
        }
        nodes[0].bestThrough = nodes[0].patternLine;
        for (int u : queue) {
            nodes[u].bestThrough = nodes[u].patternLine;
            if (nodes[u].bestThrough == -1 || (nodes[nodes[u].fail].bestThrough != -1 &&
                nodes[nodes[u].fail].bestThrough < nodes[u].bestThrough)) {
                nodes[u].bestThrough = nodes[nodes[u].fail].bestThrough;
            }
        }
    }

    int firstExecutableLine(const string &text) {
        int state = 0, best = nodes[0].bestThrough;
        for (char ch : text) {
            while (state && !nodes[state].next.count(ch)) state = nodes[state].fail;
            auto it = nodes[state].next.find(ch);
            state = it == nodes[state].next.end() ? 0 : it->second;
            int candidate = nodes[state].bestThrough;
            if (candidate != -1 && (best == -1 || candidate < best)) best = candidate;
        }
        return best;
    }
};

static string trimCarriage(string s) {
    while (!s.empty() && (s.back() == '\r' || s.back() == '\n')) s.pop_back();
    return s;
}

static bool validProgramLine(const string &line, Instruction &instruction) {
    if (line.empty()) return false;
    for (char ch : line) {
        if (!((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
              (ch >= '0' && ch <= '9') || ch == '=' || ch == '(' || ch == ')')) return false;
    }
    size_t separator = line.find("=(return)");
    if (separator != string::npos) {
        instruction.pattern = line.substr(0, separator);
        instruction.replacement = line.substr(separator + 9);
        instruction.isReturn = true;
    } else {
        separator = line.find('=');
        if (separator == string::npos || line.find('(', separator) != string::npos ||
            line.find(')', separator) != string::npos) return false;
        instruction.pattern = line.substr(0, separator);
        instruction.replacement = line.substr(separator + 1);
        instruction.isReturn = false;
    }
    if (instruction.pattern.size() > 3 || instruction.replacement.size() > 3) return false;
    for (const string *part : {&instruction.pattern, &instruction.replacement}) {
        for (char ch : *part) if (ch == '=' || ch == '(' || ch == ')') return false;
    }
    return true;
}

static bool substringExpected(const string &haystack, const string &needle) {
    return haystack.find(needle) != string::npos;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0\n";
        return 0;
    }
    ifstream input(argv[1]), submission(argv[2]);
    if (!input || !submission) {
        cout << "POINTS 0\n";
        return 0;
    }
    long long tid;
    if (!(input >> tid) || tid < 0 || tid > 2000000000LL) {
        cout << "POINTS 0\n";
        return 0;
    }
    string extra;
    if (input >> extra) {
        cout << "POINTS 0\n";
        return 0;
    }

    vector<Instruction> program;
    string line;
    while (getline(submission, line)) {
        line = trimCarriage(line);
        if (line.empty()) continue;
        if (program.size() >= 1000) {
            cout << "POINTS 0\n";
            return 0;
        }
        Instruction instruction;
        if (!validProgramLine(line, instruction)) {
            cout << "POINTS 0\n";
            return 0;
        }
        program.push_back(instruction);
    }
    if (program.empty()) {
        cout << "POINTS 0\n";
        return 0;
    }

    Aho automaton;
    for (size_t i = 0; i < program.size(); ++i) automaton.add(program[i].pattern, (int)i);
    automaton.build();

    vector<pair<string,string>> cases;
    const string letters = "abc";
    for (int length = 1; length <= 4; ++length) {
        int count = 1;
        for (int i = 0; i < length; ++i) count *= 3;
        for (int mask = 0; mask < count; ++mask) {
            string haystack(length, 'a');
            int value = mask;
            for (int i = length - 1; i >= 0; --i) {
                haystack[i] = letters[value % 3];
                value /= 3;
            }
            for (int needleLength = 1; needleLength <= 3; ++needleLength) {
                int needleCount = 1;
                for (int i = 0; i < needleLength; ++i) needleCount *= 3;
                for (int needleMask = 0; needleMask < needleCount; ++needleMask) {
                    string needle(needleLength, 'a');
                    value = needleMask;
                    for (int i = needleLength - 1; i >= 0; --i) {
                        needle[i] = letters[value % 3];
                        value /= 3;
                    }
                    cases.push_back({haystack, needle});
                }
            }
        }
    }
    mt19937 generator((unsigned int)(tid ^ 0x5f3759df));
    auto randomString = [&](int length) {
        string result(length, 'a');
        for (char &ch : result) ch = letters[generator() % 3];
        return result;
    };
    for (int length = 5; length <= 100; ++length) {
        for (int repeat = 0; repeat < 2; ++repeat) {
            string haystack = randomString(length);
            int needleLength = 1 + generator() % 3;
            cases.push_back({haystack, randomString(needleLength)});
            string positioned = randomString(length);
            string needle = randomString(1 + generator() % 3);
            if ((int)needle.size() <= length) {
                int position = generator() % (length - (int)needle.size() + 1);
                for (int i = 0; i < (int)needle.size(); ++i) positioned[position + i] = needle[i];
                cases.push_back({positioned, needle});
            }
        }
    }
    for (int repeat = 0; repeat < 12; ++repeat) {
        string haystack = randomString(1000);
        string needle = randomString(1 + repeat % 3);
        cases.push_back({haystack, needle});
        int position = generator() % (1000 - (int)needle.size() + 1);
        for (int i = 0; i < (int)needle.size(); ++i) haystack[position + i] = needle[i];
        cases.push_back({haystack, needle});
    }

    double total = 0.0;
    for (const auto &testCase : cases) {
        const string &haystack = testCase.first, &needle = testCase.second;
        string initial = haystack + "S" + needle;
        long long length = initial.size();
        long long executionLimit = 2 * max(2LL * length * length, 50LL);
        long long sizeLimit = 2 * (2 * length + 10);
        string current = initial;
        long long executed = 0;
        bool finished = false;
        while (!finished) {
            if (executed >= executionLimit) {
                cout << "POINTS 0\n";
                return 0;
            }
            int lineIndex = automaton.firstExecutableLine(current);
            if (lineIndex == -1) break;
            const Instruction &instruction = program[lineIndex];
            size_t position = current.find(instruction.pattern);
            if (position == string::npos) {
                cout << "POINTS 0\n";
                return 0;
            }
            ++executed;
            if (instruction.isReturn) {
                current = instruction.replacement;
                finished = true;
            } else {
                current = current.substr(0, position) + instruction.replacement +
                          current.substr(position + instruction.pattern.size());
                if ((long long)current.size() > sizeLimit) {
                    cout << "POINTS 0\n";
                    return 0;
                }
            }
        }
        string expected = substringExpected(haystack, needle) ? "1" : "0";
        if (!finished || current != expected) {
            cout << "POINTS 0\n";
            return 0;
        }
        double c = max(2.0 * length * length, 50.0);
        double x = executed, lower = 60.0 * max(0.0, (2.0 * c - x) / c);
        double points = (x == 0) ? 100.0 : ((lower <= 60.0) ? lower : min(100.0, 60.0 + log(c / x)));
        total += max(0.0, min(100.0, points));
    }
    cout << "POINTS " << total / cases.size() << '\n';
}
