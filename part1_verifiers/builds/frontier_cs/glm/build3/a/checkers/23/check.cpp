#include <bits/stdc++.h>
using namespace std;

static void print_points(double p) {
    p = max(0.0, min(100.0, p));
    cout << fixed << setprecision(6) << p << std::endl;
    cout.flush();
}

struct Instruction {
    string from, to;
    bool returns;
};

static bool validAtom(const string &s) {
    if (s.size() > 3) return false;
    for (unsigned char c : s) {
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'))) return false;
    }
    return true;
}

static bool parseProgram(const string &path, vector<Instruction> &program) {
    ifstream in(path);
    if (!in) return false;
    string line;
    while (getline(in, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (program.size() >= 1000) return false;
        if (line.size() > 32) return false;
        size_t equal = line.find('=');
        if (equal == string::npos || line.find('=', equal + 1) != string::npos) return false;
        Instruction instruction;
        instruction.from = line.substr(0, equal);
        instruction.to = line.substr(equal + 1);
        instruction.returns = false;
        const string marker = "(return)";
        if (instruction.to.compare(0, marker.size(), marker) == 0) {
            instruction.returns = true;
            instruction.to = instruction.to.substr(marker.size());
        }
        if (!validAtom(instruction.from) || !validAtom(instruction.to)) return false;
        program.push_back(instruction);
    }
    if (in.bad()) return false;
    return !program.empty();
}

static vector<pair<string,int>> generateCases(unsigned int seed) {
    mt19937 rng(seed * 2654435761U + 12345U);
    vector<pair<string,int>> cases;
    cases.reserve(20);
    for (int i = 0; i < 20; i++) {
        int length;
        if (i < 8) length = 3 + (int)(rng() % 28);
        else if (i < 14) length = 100 + (int)(rng() % 301);
        else length = 700 + (int)(rng() % 301);
        int leftLength = 1 + (int)(rng() % (length - 2));
        int rightLength = length - 1 - leftLength;
        string left, right;
        for (int j = 0; j < leftLength; j++) left.push_back(char('a' + rng() % 3));
        bool makeSubstring = (rng() & 1) != 0;
        if (makeSubstring && leftLength >= rightLength) {
            int start = (int)(rng() % (leftLength - rightLength + 1));
            right = left.substr(start, rightLength);
        } else {
            for (int j = 0; j < rightLength; j++) right.push_back(char('a' + rng() % 3));
        }
        int expected = left.find(right) == string::npos ? 0 : 1;
        cases.push_back({left + "S" + right, expected});
    }
    return cases;
}

static double simulateCase(const vector<Instruction> &program, const string &initial, int expected) {
    size_t separator = initial.find('S');
    if (separator == string::npos || initial.find('S', separator + 1) != string::npos) return 0.0;
    string left = initial.substr(0, separator), right = initial.substr(separator + 1);
    if (left.empty() || right.empty()) return 0.0;
    for (unsigned char c : left + right) if (c < 'a' || c > 'c') return 0.0;

    unordered_map<string,int> patternId;
    patternId.reserve(program.size() * 2);
    vector<string> patterns;
    vector<char> isReturn;
    vector<string> replacement;
    for (const Instruction &instruction : program) {
        auto it = patternId.find(instruction.from);
        int id;
        if (it == patternId.end()) {
            id = (int)patterns.size();
            patternId.emplace(instruction.from, id);
            patterns.push_back(instruction.from);
            isReturn.push_back(instruction.returns);
            replacement.push_back(instruction.to);
        } else {
            id = it->second;
        }
        (void)id;
    }

    const long long lengthLimit = 2LL * (2LL * (long long)initial.size() + 10LL);
    long long cost = max(2LL * (long long)initial.size() * (long long)initial.size(), 50LL);
    long long executionLimit = 2LL * cost;
    string current = initial;
    vector<int> leftmost(patterns.size(), -1);
    for (size_t i = 0; i < patterns.size(); i++) leftmost[i] = (int)current.find(patterns[i]);

    long long executed = 0;
    string result;
    while (true) {
        int chosen = -1;
        for (size_t i = 0; i < patterns.size(); i++) {
            if (leftmost[i] >= 0) { chosen = (int)i; break; }
        }
        if (chosen < 0) {
            result = current;
            break;
        }
        if (++executed > executionLimit) return 0.0;
        if (isReturn[chosen]) {
            result = replacement[chosen];
            break;
        }
        const string &pattern = patterns[chosen];
        int position = (int)current.find(pattern);
        int oldLength = (int)pattern.size(), newLength = (int)replacement[chosen].size();
        int delta = newLength - oldLength;
        string next = current.substr(0, position) + replacement[chosen] + current.substr(position + oldLength);
        if ((long long)next.size() > lengthLimit) return 0.0;

        vector<char> needRescan(patterns.size(), 0);
        for (size_t i = 0; i < patterns.size(); i++) {
            int p = leftmost[i];
            if (p < 0) continue;
            if (p <= position - 3) continue;
            if (p >= position + oldLength) {
                leftmost[i] = p + delta;
            } else {
                leftmost[i] = -1;
                needRescan[i] = 1;
            }
        }
        current = next;
        int windowStart = max(0, position - 2);
        int windowEnd = min((int)current.size() - 1, position + newLength + 2);
        for (int p = windowStart; p <= windowEnd; p++) {
            if (p == 0) {
                auto it = patternId.find("");
                if (it != patternId.end() && (leftmost[it->second] < 0 || p < leftmost[it->second])) leftmost[it->second] = p;
            }
            for (int len = 1; len <= 3 && p + len <= (int)current.size(); len++) {
                auto it = patternId.find(current.substr(p, len));
                if (it != patternId.end() && (leftmost[it->second] < 0 || p < leftmost[it->second])) leftmost[it->second] = p;
            }
        }
        for (size_t i = 0; i < patterns.size(); i++) {
            if (needRescan[i] && leftmost[i] < 0) leftmost[i] = (int)current.find(patterns[i]);
        }
    }

    if (result != to_string(expected)) return 0.0;
    long long executedCount = executed;
    if (executedCount == 0) return 100.0;
    double C = (double)cost;
    double low = 60.0 * max(0.0, (2.0 * C - executedCount) / C);
    if (low <= 60.0) return low;
    return min(100.0, 60.0 + log((double)cost / executedCount));
}

int main(int argc, char **argv) {
    if (argc != 4) { print_points(0); return 0; }
    ifstream in(argv[1]);
    if (!in) { print_points(0); return 0; }
    long long Tid;
    if (!(in >> Tid) || Tid < 0 || Tid > 2000000000LL) { print_points(0); return 0; }
    vector<Instruction> program;
    if (!parseProgram(argv[2], program)) { print_points(0); return 0; }

    vector<pair<string,int>> cases = generateCases((unsigned int)Tid);
    double total = 0.0;
    for (const auto &testCase : cases) total += simulateCase(program, testCase.first, testCase.second);
    print_points(total / cases.size());
    return 0;
}
