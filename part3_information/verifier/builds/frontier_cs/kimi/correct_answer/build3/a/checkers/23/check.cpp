#include "../common.hpp"
using namespace std;
using checker::Reader;

struct Rule {
    string left, right;
    bool returns = false;
};

static bool alphanumeric(const string &text) {
    return all_of(text.begin(), text.end(), [](unsigned char ch) { return std::isalnum(ch); });
}

int main(int argc, char **argv) {
    try {
        if (argc < 4) return checker::finish(0);
        Reader input(argv[1]), reference(argv[3]);
        long long tid;
        if (!input.integer(tid)) return checker::finish(0);
        (void)tid;
        vector<pair<string,int>> tests;
        string test, answer;
        while (reference.token(test)) {
            if (!reference.token(answer) || answer.size() != 1 || (answer[0] != '0' && answer[0] != '1'))
                return checker::finish(0, "bad reference");
            if (tests.size() >= 20 || test.size() < 3 || test.size() > 1000)
                return checker::finish(0, "bad reference test count or length");
            tests.push_back({test, answer[0]-'0'});
        }
        if (tests.empty()) return checker::finish(0, "empty reference");

        ifstream programFile(argv[2], ios::binary);
        if (!programFile) return checker::finish(0);
        programFile.seekg(0, ios::end);
        if (programFile.tellg() > 2000000) return checker::finish(0, "program too large");
        programFile.seekg(0);
        vector<Rule> rules;
        string line;
        while (getline(programFile, line)) {
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (rules.size() >= 1000 || line.empty()) return checker::finish(0, "invalid program length");
            size_t equal = line.find('=');
            if (equal == string::npos || line.find('=', equal+1) != string::npos)
                return checker::finish(0, "instruction must contain one equals sign");
            Rule rule;
            rule.left = line.substr(0, equal);
            rule.right = line.substr(equal+1);
            const string marker = "(return)";
            if (rule.right.rfind(marker, 0) == 0) {
                rule.returns = true;
                rule.right.erase(0, marker.size());
            }
            if (rule.left.size() > 3 || rule.right.size() > 3 ||
                !alphanumeric(rule.left) || !alphanumeric(rule.right))
                return checker::finish(0, "invalid instruction");
            rules.push_back(rule);
        }

        double total = 0;
        auto started = chrono::steady_clock::now();
        for (const auto &[initial, expected] : tests) {
            size_t separator = initial.find('S');
            if (separator == string::npos || separator == 0 || separator+1 >= initial.size() ||
                initial.find('S', separator+1) != string::npos)
                return checker::finish(0, "bad reference string");
            string s = initial.substr(0, separator), t = initial.substr(separator+1);
            int actualExpected = s.find(t) != string::npos;
            if (actualExpected != expected) return checker::finish(0, "wrong reference answer");
            string current = initial;
            long long executions = 0;
            long long length = initial.size();
            long long baseline = max(2LL*length*length, 50LL);
            bool returned = false, valid = true;
            while (true) {
                bool executed = false;
                for (const Rule &rule : rules) {
                    size_t position = current.find(rule.left);
                    if (position == string::npos) continue;
                    ++executions;
                    executed = true;
                    if (rule.returns) {
                        current = rule.right;
                        returned = true;
                    } else {
                        current.replace(position, rule.left.size(), rule.right);
                    }
                    break;
                }
                if (current.size() > (size_t)(4*length+20) || executions > 2*baseline) {
                    valid = false; break;
                }
                if (!executed || returned) break;
                if ((executions & 15) == 0 && chrono::steady_clock::now()-started > chrono::seconds(8)) {
                    return checker::finish(0, "checker work limit");
                }
            }
            if (valid && current == (expected ? "1" : "0")) {
                long double low = 60.0L * max(0.0L, (2.0L*baseline-executions)/baseline);
                total += checker::logarithmic_minimize(executions, baseline, low);
            }
        }
        return checker::finish(total / tests.size());
    } catch (const exception &error) { return checker::finish(0, error.what()); }
      catch (...) { return checker::finish(0); }
}
