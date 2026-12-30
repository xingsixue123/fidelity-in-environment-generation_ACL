#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <string>
#include <utility>
#include <vector>
#include <unistd.h>
#include <sys/resource.h>

struct Rule { std::string from, to; bool returns; };

int main(int argc, char **argv) {
    struct rlimit checker_limit{8, 8};
    setrlimit(RLIMIT_CPU, &checker_limit);
    checker_limit = {240ULL * 1024 * 1024, 240ULL * 1024 * 1024};
    setrlimit(RLIMIT_AS, &checker_limit);
    if (argc < 4) { std::puts("POINTS 0"); return 0; }
    std::ifstream output(argv[2]);
    output.seekg(0, std::ios::end);
    if (output.tellg() > 100000) { std::puts("POINTS 0"); return 0; }
    output.seekg(0);
    std::vector<Rule> rules;
    std::string line;
    int line_count = 0;
    bool valid = true;
    while (std::getline(output, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (++line_count > 1000 || line.empty()) { valid = false; break; }
        if (std::count(line.begin(), line.end(), '=') != 1) { valid = false; break; }
        std::size_t equal = line.find('=');
        Rule rule{line.substr(0, equal), line.substr(equal + 1), false};
        if (rule.to.rfind("(return)", 0) == 0) { rule.returns = true; rule.to.erase(0, 8); }
        if (rule.from.size() > 3 || rule.to.size() > 3) { valid = false; break; }
        for (char ch : rule.from + rule.to) if (!std::isalnum((unsigned char)ch)) { valid = false; break; }
        if (!valid) break;
        rules.push_back(rule);
    }
    if (rules.empty()) valid = false;
    if (!valid) { std::puts("POINTS 0"); return 0; }
    std::ifstream reference(argv[3]);
    int tests;
    if (!(reference >> tests) || tests < 1 || tests > 20) { std::puts("POINTS 0"); return 0; }
    double total_score = 0;
    for (int test = 0; test < tests; ++test) {
        std::string s, t;
        if (!(reference >> s >> t)) { std::puts("POINTS 0"); return 0; }
        auto alphabet = [](const std::string &z) { return z.find_first_not_of("abc") == std::string::npos; };
        if (s.empty() || t.empty() || !alphabet(s) || !alphabet(t) || s.size() + t.size() + 1 > 1000) {
            std::puts("POINTS 0"); return 0;
        }
        std::string current = s + "S" + t;
        int length = current.size(), c = std::max(2 * length * length, 50), executions = 0;
        bool exceeded = false;
        for (;;) {
            bool executed = false, returned = false;
            for (const Rule &rule : rules) {
                std::size_t position = current.find(rule.from);
                if (position == std::string::npos) continue;
                if (executions >= 2 * c) { exceeded = true; break; }
                ++executions;
                if (rule.returns) { current = rule.to; returned = true; }
                else current.replace(position, rule.from.size(), rule.to);
                if ((int)current.size() > 2 * (2 * length + 10)) { exceeded = true; }
                executed = true;
                break;
            }
            if (exceeded || returned || !executed) break;
        }
        std::string expected = s.find(t) == std::string::npos ? "0" : "1";
        if (exceeded || current != expected) { std::puts("POINTS 0"); return 0; }
        if (executions == 0) total_score += 100;
        else {
            double low = 60.0 * std::max(0.0, 2.0 - (double)executions / c);
            total_score += low <= 60.0 ? low : std::min(100.0, 60.0 + std::log((double)c / executions));
        }
    }
    std::printf("POINTS %.10f\n", total_score / tests);
    return 0;
}
