#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <string>
#include <unordered_map>
#include <vector>
#include <unistd.h>
#include <sys/resource.h>

static const char *TEMPLATE[12] = {
    "?   ?   ??? ", "?? ??  ?   ?", "? ? ?  ?   ?", "? ? ?  ???? ",
    "? ? ?  ?    ", "?   ?  ?    ", "            ", "?  ?   ?????",
    "? ?      ?  ", "??   ? ? ?  ", "? ?  ? ? ?  ", "?  ? ??? ?  "
};

struct DSU {
    int parent[38];
    DSU() { for (int i = 0; i < 38; ++i) parent[i] = i; }
    int root(int x) { while (parent[x] != x) { parent[x] = parent[parent[x]]; x = parent[x]; } return x; }
    void join(int a, int b) { parent[root(a)] = root(b); }
};

int main(int argc, char **argv) {
    struct rlimit checker_limit{8, 8};
    setrlimit(RLIMIT_CPU, &checker_limit);
    checker_limit = {240ULL * 1024 * 1024, 240ULL * 1024 * 1024};
    setrlimit(RLIMIT_AS, &checker_limit);
    if (argc < 3) { std::puts("POINTS 0"); return 0; }
    std::ifstream input(argv[1]);
    int mode;
    if (!(input >> mode) || (mode != 0 && mode != 1)) { std::puts("POINTS 0"); return 0; }
    std::ifstream output(argv[2]);
    output.seekg(0, std::ios::end);
    if (output.tellg() > 1000) { std::puts("POINTS 0"); return 0; }
    output.seekg(0);
    std::string line;
    int clue[12][12], ones = 0;
    for (int r = 0; r < 12; ++r) {
        if (!std::getline(output, line)) { std::puts("POINTS 0"); return 0; }
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.size() != 12) { std::puts("POINTS 0"); return 0; }
        for (int c = 0; c < 12; ++c) {
            if (TEMPLATE[r][c] == ' ') {
                if (line[c] != ' ') { std::puts("POINTS 0"); return 0; }
                clue[r][c] = -1;
            } else {
                if (line[c] < '0' || line[c] > '3' || (mode == 1 && line[c] == '0')) { std::puts("POINTS 0"); return 0; }
                clue[r][c] = line[c] - '0';
                ones += clue[r][c] == 1;
            }
        }
    }
    if (std::getline(output, line)) { std::puts("POINTS 0"); return 0; }
    bool all_zero = true;
    for (int r = 0; r < 12; ++r) for (int c = 0; c < 12; ++c) if (clue[r][c] > 0) all_zero = false;
    if (all_zero) { std::puts("POINTS 1"); return 0; }
    bool all_one = true;
    for (int r = 0; r < 12; ++r) for (int c = 0; c < 12; ++c) if (clue[r][c] > 0 && clue[r][c] != 1) all_one = false;
    if (all_one) { std::puts("POINTS 10"); return 0; }

    std::unordered_map<unsigned long long, unsigned char> current, next;
    current.reserve(1024);
    current[0] = 1;
    auto started = std::chrono::steady_clock::now();
    bool aborted = false;
    for (int r = 0; r <= 12 && !aborted; ++r) {
        if (std::chrono::duration<double>(std::chrono::steady_clock::now() - started).count() > 3.0) {
            aborted = true;
            break;
        }
        next.clear();
        std::unordered_map<unsigned int, unsigned int> cache_index;
        std::vector<std::vector<std::pair<unsigned short, unsigned short>>> cache;
        std::size_t cached_transitions = 0;
        int state_work = 0;
        for (const auto &entry : current) {
            if ((++state_work & 255) == 0 && std::chrono::duration<double>(std::chrono::steady_clock::now() - started).count() > 3.0) {
                aborted = true;
                break;
            }
            unsigned long long key = entry.first;
            int multiplicity = entry.second;
            int old_h = (key >> 39) & 4095;
            bool was_closed = (key >> 51) & 1;
            int old_v = 0, old_label[13], maximum_label = 0;
            for (int j = 0; j < 13; ++j) {
                old_label[j] = (key >> (3 * j)) & 7;
                if (old_label[j]) old_v |= 1 << j;
                maximum_label = std::max(maximum_label, old_label[j]);
            }
            unsigned int mask_key = (unsigned int)old_h << 13 | old_v;
            auto cached = cache_index.find(mask_key);
            if (cached == cache_index.end()) {
                unsigned int index = cache.size();
                cached = cache_index.emplace(mask_key, index).first;
                cache.emplace_back();
                int required = 0, forced = 0;
                bool possible = true;
                if (r > 0) {
                    for (int c = 0; c < 12; ++c) if (clue[r - 1][c] >= 0) {
                        int sum = ((old_h >> c) & 1) + ((old_v >> c) & 1) + ((old_v >> (c + 1)) & 1);
                        int bottom = clue[r - 1][c] - sum;
                        forced |= 1 << c;
                        if (bottom == 1) required |= 1 << c;
                        else if (bottom != 0) possible = false;
                    }
                }
                if (possible) {
                    int free_mask = 4095 ^ forced;
                    for (int subset = free_mask;; subset = (subset - 1) & free_mask) {
                        int h = required | subset, new_v = 0;
                        bool valid = true;
                        for (int j = 0; j < 13; ++j) {
                            int sum = ((old_v >> j) & 1) + (j > 0 ? ((h >> (j - 1)) & 1) : 0) + (j < 12 ? ((h >> j) & 1) : 0);
                            if (sum == 1) new_v |= 1 << j;
                            else if (sum != 0 && sum != 2) { valid = false; break; }
                        }
                        if (r == 12 && new_v != 0) valid = false;
                        if (valid && cached_transitions < 1000000) {
                            cache.back().emplace_back(h, new_v);
                            ++cached_transitions;
                        }
                        if (subset == 0) break;
                    }
                }
            }
            for (const auto &transition : cache[cached->second]) {
                int h = transition.first, new_v = transition.second;
                bool valid = true;
                if (was_closed && (old_v || h || new_v)) valid = false;
                if (valid) {
                    DSU dsu;
                    int node_label[38] = {};
                    int next_label = maximum_label;
                    for (int j = 0; j < 13; ++j) if ((old_v >> j) & 1) node_label[j] = old_label[j];
                    for (int c = 0; c < 12; ++c) if ((h >> c) & 1) node_label[13 + c] = ++next_label;
                    for (int j = 0; j < 13; ++j) if ((new_v >> j) & 1) node_label[25 + j] = ++next_label;
                    for (int j = 0; j < 13; ++j) {
                        int nodes[4], count = 0;
                        if ((old_v >> j) & 1) nodes[count++] = j;
                        if (j > 0 && ((h >> (j - 1)) & 1)) nodes[count++] = 13 + j - 1;
                        if (j < 12 && ((h >> j) & 1)) nodes[count++] = 13 + j;
                        if ((new_v >> j) & 1) nodes[count++] = 25 + j;
                        for (int z = 1; z < count; ++z) dsu.join(nodes[0], nodes[z]);
                    }
                    bool root_used[38] = {}, root_open[38] = {};
                    int roots = 0;
                    for (int z = 0; z < 38; ++z) if (node_label[z]) {
                        int root = dsu.root(z);
                        if (!root_used[root]) { root_used[root] = true; ++roots; }
                    }
                    for (int j = 0; j < 13; ++j) if ((new_v >> j) & 1) root_open[dsu.root(25 + j)] = true;
                    int closed_roots = 0;
                    for (int z = 0; z < 38; ++z) if (root_used[z] && !root_open[z]) ++closed_roots;
                    if (closed_roots && (was_closed || roots != 1)) valid = false;
                    unsigned long long new_key = (unsigned long long)h << 39;
                    if (valid && closed_roots) {
                        new_key |= 1ULL << 51;
                    } else if (valid) {
                        if (was_closed) new_key |= 1ULL << 51;
                        int canonical[38] = {}, label_count = 0;
                        for (int j = 0; j < 13; ++j) if ((new_v >> j) & 1) {
                            int root = dsu.root(25 + j);
                            if (!canonical[root]) canonical[root] = ++label_count;
                            new_key |= (unsigned long long)canonical[root] << (3 * j);
                        }
                    }
                    if (valid) {
                        auto it = next.find(new_key);
                        if (it == next.end()) next.emplace(new_key, std::min(6, multiplicity));
                        else it->second = std::min(6, (int)it->second + multiplicity);
                    }
                }
            }
        }
        current.swap(next);
        if (current.empty()) break;
    }
    int solutions = 0;
    for (const auto &entry : current) if ((entry.first >> 51) & 1) solutions = std::min(6, solutions + (int)entry.second);
    double u = ones / 56.0, score;
    if (aborted || solutions >= 6) score = 1 + 9 * u;
    else if (solutions == 5) score = 10 + 10 * u;
    else if (solutions == 4) score = 20 + 10 * u;
    else if (solutions == 3) score = 20 + 10 * u;
    else if (solutions == 2) score = 40 + 10 * u;
    else {
        score = 50 + 50 * u;
        if (ones == 56) score = 100;
        else if (score > 60) score = std::min(100.0, 60 + std::log(44.8 / (56 - ones)));
    }
    if (!aborted && solutions == 0) score = 0;
    std::printf("POINTS %.10f\n", score);
    return 0;
}
