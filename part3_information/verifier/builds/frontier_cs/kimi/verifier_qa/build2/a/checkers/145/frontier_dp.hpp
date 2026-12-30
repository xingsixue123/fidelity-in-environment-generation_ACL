#include <bits/stdc++.h>
using namespace std;

class FrontierLoopCounter {
    struct Table {
        static constexpr uint64_t empty = ~0ULL;
        vector<uint64_t> keys;
        vector<unsigned char> values;
        size_t used = 0;

        Table() { reset(1024); }
        void reset(size_t capacity) {
            keys.assign(capacity, empty);
            values.assign(capacity, 0);
            used = 0;
        }
        void clear() { fill(keys.begin(), keys.end(), empty); used = 0; }
        static uint64_t hash(uint64_t x) {
            x += 0x9e3779b97f4a7c15ULL;
            x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
            x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
            return x ^ (x >> 31);
        }
        void insert(uint64_t key, int value) {
            if ((used + 1) * 10 > keys.size() * 7) rehash(keys.size() * 2);
            size_t at = hash(key) & (keys.size() - 1);
            while (keys[at] != empty && keys[at] != key) at = (at + 1) & (keys.size() - 1);
            if (keys[at] == empty) {
                keys[at] = key;
                values[at] = value;
                ++used;
            } else if (values[at] < 6) {
                values[at] = min(6, int(values[at]) + value);
            }
        }
        void rehash(size_t capacity) {
            vector<uint64_t> oldKeys = move(keys);
            vector<unsigned char> oldValues = move(values);
            reset(capacity);
            for (size_t i = 0; i < oldKeys.size(); ++i)
                if (oldKeys[i] != empty) insert(oldKeys[i], oldValues[i]);
        }
        void swap(Table &other) {
            keys.swap(other.keys);
            values.swap(other.values);
            std::swap(used, other.used);
        }
    };

    int clue[12][12];
    static uint64_t pack(const array<unsigned char,14> &labels, bool closed, int top) {
        uint64_t key = 0;
        for (int i = 0; i < 14; ++i) key |= uint64_t(labels[i]) << (3*i);
        if (closed) key |= 1ULL << 42;
        key |= uint64_t(top) << 43;
        return key;
    }

public:
    explicit FrontierLoopCounter(const vector<string> &grid) {
        for (int r = 0; r < 12; ++r) for (int c = 0; c < 12; ++c)
            clue[r][c] = grid[r][c] == ' ' ? -1 : grid[r][c]-'0';
    }
    int count() {
        Table current, next;
        current.insert(0,1);
        array<unsigned char,14> labels;
        for (int r = 0; r < 13; ++r) for (int c = 0; c < 13; ++c) {
            next.clear();
            for (size_t index = 0; index < current.keys.size(); ++index) {
                uint64_t key = current.keys[index];
                if (key == Table::empty) continue;
                int number = current.values[index];
                for (int i = 0; i < 14; ++i) labels[i] = (key >> (3*i)) & 7;
                bool closed = (key >> 42) & 1;
                int top = key >> 43;
                int up = labels[c], left = labels[13];
                for (int choice = 0; choice < 4; ++choice) {
                    int right = choice & 1, down = (choice >> 1) & 1;
                    if ((c == 12 && right) || (r == 12 && down)) continue;
                    int degree = !!up + !!left + right + down;
                    if (degree != 0 && degree != 2) continue;
                    if (c < 12 && r > 0 && clue[r-1][c] >= 0) {
                        int sum = ((top >> c) & 1) + !!up + !!labels[c+1] + right;
                        if (sum != clue[r-1][c]) continue;
                    }
                    bool nowClosed = closed;
                    int newLabel = 0;
                    if (closed) {
                        if (up || left || right || down) continue;
                    } else if (up && left) {
                        if (up == left) {
                            bool other = false;
                            for (int i = 0; i < 13; ++i) if (i != c && labels[i]) other = true;
                            if (other || right || down) continue;
                            nowClosed = true;
                        } else {
                            for (int i = 0; i < 14; ++i) if (labels[i] == up) labels[i] = left;
                        }
                    } else if (!up && !left && right && down) {
                        newLabel = 7;
                    }
                    int carry = up ? up : left;
                    labels[c] = down ? (carry ? carry : newLabel) : 0;
                    labels[13] = right ? (carry ? carry : newLabel) : 0;
                    if (nowClosed) labels.fill(0);
                    array<unsigned char,8> renumber{};
                    unsigned char nextLabel = 1;
                    for (int i = 0; i < 14; ++i) if (labels[i]) {
                        if (!renumber[labels[i]]) renumber[labels[i]] = nextLabel++;
                        labels[i] = renumber[labels[i]];
                    }
                    int newTop = (top & ~(1 << c)) | (right << c);
                    next.insert(pack(labels,nowClosed,newTop),number);
                }
            }
            current.swap(next);
        }
        int answer = 0;
        for (size_t i = 0; i < current.keys.size(); ++i)
            if (current.keys[i] != Table::empty && ((current.keys[i] >> 42) & 1))
                answer = min(6,answer + int(current.values[i]));
        return answer;
    }
};
