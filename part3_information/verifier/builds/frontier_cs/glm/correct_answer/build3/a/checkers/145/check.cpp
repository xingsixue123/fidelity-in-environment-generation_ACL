#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iostream>
#include <map>
#include <numeric>
#include <string>
#include <vector>

using namespace std;

static const array<string,12> templateRows = {
    "?   ?   ??? ",
    "?? ??  ?   ?",
    "? ? ?  ?   ?",
    "? ? ?  ???? ",
    "? ? ?  ?    ",
    "?   ?  ?    ",
    "            ",
    "?  ?   ?????",
    "? ?      ?  ",
    "??   ? ? ?  ",
    "? ?  ? ? ?  ",
    "?  ? ??? ?  "
};

struct State {
    int mask = 0, closedInside = 0, closedHoles = 0;
    array<unsigned char,12> pending{}, insideComponent{}, outsideComponent{};
    bool operator<(const State &other) const {
        if (mask != other.mask) return mask < other.mask;
        if (closedInside != other.closedInside) return closedInside < other.closedInside;
        if (closedHoles != other.closedHoles) return closedHoles < other.closedHoles;
        if (pending != other.pending) return pending < other.pending;
        if (insideComponent != other.insideComponent) return insideComponent < other.insideComponent;
        return outsideComponent < other.outsideComponent;
    }
};

static int findRoot(vector<int> &parent, int v) {
    while (parent[v] != v) v = parent[v] = parent[parent[v]];
    return v;
}

static void unionVertices(vector<int> &parent, int a, int b) {
    int ra = findRoot(parent, a), rb = findRoot(parent, b);
    if (ra != rb) parent[max(ra, rb)] = min(ra, rb);
}

static int bitAt(int mask, int c) {
    return (mask >> c) & 1;
}

static array<unsigned char,12> pendingFor(int mask) {
    array<unsigned char,12> pending{};
    for (int c = 0; c < 12; ++c) {
        int value = 0;
        if (c == 0 || bitAt(mask, c - 1) != bitAt(mask, c)) ++value;
        if (c == 11 || bitAt(mask, c) != bitAt(mask, c + 1)) ++value;
        pending[c] = value;
    }
    return pending;
}

static map<State,long long> initialStates(const array<int,12> &clues) {
    map<State,long long> states;
    for (int mask = 0; mask < (1 << 12); ++mask) {
        array<unsigned char,12> pending = pendingFor(mask);
        bool valid = true;
        for (int c = 0; c < 12 && valid; ++c) {
            if (clues[c] >= 0 && pending[c] + bitAt(mask, c) != clues[c]) valid = false;
        }
        if (!valid) continue;

        vector<int> parent(13);
        iota(parent.begin(), parent.end(), 0);
        for (int c = 0; c < 12; ++c) {
            if (bitAt(mask, c) == 0 && (c == 0 || c == 11)) unionVertices(parent, c, 12);
            if (c + 1 < 12 && bitAt(mask, c) == bitAt(mask, c + 1)) unionVertices(parent, c, c + 1);
        }

        State state;
        state.mask = mask;
        state.pending = pending;
        map<unsigned char,unsigned char> insideIds, outsideIds;
        unsigned char nextInside = 0, nextOutside = 1;
        for (int c = 0; c < 12; ++c) {
            int root = findRoot(parent, c);
            if (bitAt(mask, c)) {
                if (!insideIds.count(root)) insideIds[root] = nextInside++;
                state.insideComponent[c] = insideIds[root];
                state.outsideComponent[c] = 255;
            } else {
                bool exterior = findRoot(parent, 12) == root;
                if (!outsideIds.count(root)) outsideIds[root] = exterior ? 0 : nextOutside++;
                state.outsideComponent[c] = outsideIds[root];
                state.insideComponent[c] = 255;
            }
        }
        states[state] += 1;
    }
    return states;
}

static void transition(const State &current, const array<int,12> &currentClues,
                       const array<int,12> &nextClues, int nextMask, map<State,long long> &nextStates) {
    for (int c = 0; c < 12; ++c) {
        if (currentClues[c] >= 0 &&
            current.pending[c] + (bitAt(current.mask, c) != bitAt(nextMask, c)) != currentClues[c]) {
            return;
        }
    }

    vector<int> parent(25);
    iota(parent.begin(), parent.end(), 0);
    for (int c = 0; c < 12; ++c) {
        if (bitAt(nextMask, c) == 0 && (c == 0 || c == 11)) unionVertices(parent, c, 24);
        if (c + 1 < 12 && bitAt(nextMask, c) == bitAt(nextMask, c + 1)) unionVertices(parent, c, c + 1);
        if (bitAt(current.mask, c) == bitAt(nextMask, c)) unionVertices(parent, c, 12 + c);
    }

    array<char,25> reachesNext{};
    for (int c = 0; c < 12; ++c) reachesNext[findRoot(parent, c)] = 1;
    int closedInside = current.closedInside, closedHoles = current.closedHoles;
    map<unsigned char,char> oldInsideRoots, oldOutsideRoots;
    for (int c = 0; c < 12; ++c) {
        if (!bitAt(current.mask, c)) continue;
        oldInsideRoots[current.insideComponent[c]] = 1;
    }
    for (const auto &entry : oldInsideRoots) {
        bool remains = false;
        for (int c = 0; c < 12 && !remains; ++c) {
            if (bitAt(current.mask, c) && current.insideComponent[c] == entry.first &&
                reachesNext[findRoot(parent, 12 + c)]) remains = true;
        }
        if (!remains) ++closedInside;
    }
    for (int c = 0; c < 12; ++c) {
        if (bitAt(current.mask, c) || current.outsideComponent[c] == 0 || current.outsideComponent[c] == 255) continue;
        oldOutsideRoots[current.outsideComponent[c]] = 1;
    }
    for (const auto &entry : oldOutsideRoots) {
        bool remains = false;
        for (int c = 0; c < 12 && !remains; ++c) {
            if (!bitAt(current.mask, c) && current.outsideComponent[c] == entry.first &&
                reachesNext[findRoot(parent, 12 + c)]) remains = true;
        }
        if (!remains) ++closedHoles;
    }
    if (closedInside > 1 || closedHoles > 1) return;

    State next;
    next.mask = nextMask;
    next.pending = pendingFor(nextMask);
    for (int c = 0; c < 12; ++c) {
        if (nextClues[c] >= 0 && next.pending[c] + (bitAt(current.mask, c) != bitAt(nextMask, c)) != nextClues[c]) {
            return;
        }
    }
    next.closedInside = closedInside;
    next.closedHoles = closedHoles;
    map<int,unsigned char> insideIds, outsideIds;
    unsigned char nextInside = 0, nextOutside = 1;
    int exteriorRoot = findRoot(parent, 24);
    for (int c = 0; c < 12; ++c) {
        int root = findRoot(parent, c);
        if (bitAt(nextMask, c)) {
            if (!insideIds.count(root)) insideIds[root] = nextInside++;
            next.insideComponent[c] = insideIds[root];
            next.outsideComponent[c] = 255;
        } else {
            bool exterior = root == exteriorRoot;
            if (!outsideIds.count(root)) outsideIds[root] = exterior ? 0 : nextOutside++;
            next.outsideComponent[c] = outsideIds[root];
            next.insideComponent[c] = 255;
        }
    }
    nextStates[next] += 1;
}

static bool isFinalSolution(const State &state, const array<int,12> &clues) {
    for (int c = 0; c < 12; ++c) {
        if (clues[c] >= 0 && state.pending[c] + bitAt(state.mask, c) != clues[c]) return false;
    }
    map<unsigned char,char> insideIds;
    for (int c = 0; c < 12; ++c) if (bitAt(state.mask, c)) insideIds[state.insideComponent[c]] = 1;
    return state.closedHoles == 0 && state.closedInside + (long long)insideIds.size() == 1;
}

int main(int argc, char **argv) {
    if (argc != 4) {
        cout << "POINTS 0\n";
        return 0;
    }
    ifstream in(argv[1]), out(argv[2]);
    if (!in || !out) {
        cout << "POINTS 0\n";
        return 0;
    }
    int mode;
    if (!(in >> mode) || (mode != 0 && mode != 1)) {
        cout << "POINTS 0\n";
        return 0;
    }
    string dummyLine;
    getline(in, dummyLine);

    vector<vector<int>> clues(12, vector<int>(12, -1));
    vector<string> rows(12);
    for (int r = 0; r < 12; ++r) {
        if (!getline(out, rows[r])) {
            cout << "POINTS 0\n";
            return 0;
        }
        while (!rows[r].empty() && (rows[r].back() == '\r' || rows[r].back() == '\n')) rows[r].pop_back();
        if ((int)rows[r].size() != 12) {
            cout << "POINTS 0\n";
            return 0;
        }
        for (int c = 0; c < 12; ++c) {
            char expected = templateRows[r][c], actual = rows[r][c];
            if (expected == ' ') {
                if (actual != ' ') {
                    cout << "POINTS 0\n";
                    return 0;
                }
            } else {
                if (actual < '0' || actual > '3' || (mode == 1 && actual == '0')) {
                    cout << "POINTS 0\n";
                    return 0;
                }
                clues[r][c] = actual - '0';
            }
        }
    }
    string trailing;
    if (getline(out, trailing) && !trailing.empty() && trailing.find_first_not_of(" \r\n") != string::npos) {
        cout << "POINTS 0\n";
        return 0;
    }

    array<int,12> row0{}, row1{};
    for (int c = 0; c < 12; ++c) {
        row0[c] = clues[0][c];
        row1[c] = clues[1][c];
    }
    map<State,long long> states = initialStates(row0);
    for (int row = 1; row < 12; ++row) {
        array<int,12> currentClues{}, nextClues{};
        for (int c = 0; c < 12; ++c) {
            currentClues[c] = clues[row - 1][c];
            nextClues[c] = clues[row][c];
        }
        map<State,long long> next;
        for (const auto &entry : states) {
            for (int nextMask = 0; nextMask < (1 << 12); ++nextMask) {
                transition(entry.first, currentClues, nextClues, nextMask, next);
            }
        }
        states = move(next);
        if (states.empty()) break;
    }

    long long solutionCount = 0;
    array<int,12> lastClues{};
    for (int c = 0; c < 12; ++c) lastClues[c] = clues[11][c];
    for (const auto &entry : states) if (isFinalSolution(entry.first, lastClues)) solutionCount += entry.second;

    long long ones = 0;
    for (const auto &row : rows) for (char ch : row) if (ch == '1') ++ones;
    double u = (double)ones / 56.0;
    long long capped = min<long long>(solutionCount, 6);
    double base;
    switch (capped) {
        case 0: base = 0.0; break;
        case 1: base = 50.0 + 50.0 * u; break;
        case 2: base = 40.0 + 10.0 * u; break;
        case 3: base = 30.0 + 10.0 * u; break;
        case 4: base = 20.0 + 10.0 * u; break;
        case 5: base = 10.0 + 10.0 * u; break;
        default: base = 1.0 + 9.0 * u; break;
    }
    double points = base;
    if (solutionCount == 1) {
        double deficit = 56.0 * (1.0 - u);
        if (deficit == 0.0) points = 100.0;
        else if (base <= 60.0) points = base;
        else points = min(100.0, 60.0 + log(44.8 / deficit));
    } else if (solutionCount == 0) points = 0.0;
    cout << "POINTS " << max(0.0, min(100.0, points)) << '\n';
}
