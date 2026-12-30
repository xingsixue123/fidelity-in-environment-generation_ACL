#include <bits/stdc++.h>
using namespace std;

struct Key {
    uint64_t low = 0,high = 0;
    bool operator==(const Key &other) const { return low == other.low && high == other.high; }
};
struct KeyHash {
    size_t operator()(Key key) const {
        uint64_t x = key.low^(key.high+0x9e3779b97f4a7c15ULL+(key.low<<6)+(key.low>>2));
        x = (x^(x>>30))*0xbf58476d1ce4e5b9ULL;
        x = (x^(x>>27))*0x94d049bb133111ebULL;
        return x^(x>>31);
    }
};
struct State {
    array<unsigned char,14> plug{};
    unsigned history_a = 0;
    bool previous_up = false,closed = false;
};

struct Table {
    static constexpr uint64_t DATA_MASK = (1ull<<24)-1;
    struct Entry { Key key; };
    vector<Entry> entries;
    size_t mask = 0,elements = 0;
    unsigned generation = 1;
    explicit Table(size_t capacity = 1024) { entries.resize(capacity); mask = capacity-1; }
    void clear() {
        ++generation;
        elements = 0;
        if (!generation) {
            for (auto &entry : entries) entry.key.high = 0;
            generation = 1;
        }
    }
    size_t size() const { return elements; }
    bool empty() const { return elements == 0; }
    void rehash(size_t capacity) {
        vector<Entry> old;
        old.swap(entries);
        entries.resize(capacity);
        mask = capacity-1;
        generation = 1;
        elements = 0;
        for (const auto &entry : old) if ((entry.key.high>>24) != 0) {
            Key clean = entry.key;
            clean.high &= DATA_MASK;
            size_t at = KeyHash{}(clean)&mask;
            while ((entries[at].key.high>>24) != 0) at = (at+1)&mask;
            entries[at].key.low = entry.key.low;
            entries[at].key.high = (entry.key.high&DATA_MASK)|(1ull<<24)|(entry.key.high&(7ull<<56));
            ++elements;
        }
    }
    void add(Key key,int amount) {
        if ((elements+1)*4 >= entries.size()*3) rehash(entries.size()*2);
        size_t at = KeyHash{}(key)&mask;
        while (((entries[at].key.high>>24)&0xffffffffu) == generation &&
               !(entries[at].key.low == key.low && (entries[at].key.high&DATA_MASK) == key.high)) at = (at+1)&mask;
        if (((entries[at].key.high>>24)&0xffffffffu) != generation) {
            entries[at].key = key;
            entries[at].key.high |= uint64_t(generation)<<24;
            ++elements;
        }
        int old_count = (entries[at].key.high>>56)&7;
        int new_count = min(6,old_count+amount);
        entries[at].key.high = (entries[at].key.high&~(7ull<<56))|(uint64_t(new_count)<<56);
    }
    template<class F> void each(F &&fn) const {
        for (const auto &entry : entries) if (((entry.key.high>>24)&0xffffffffu) == generation) {
            Key key = entry.key;
            int count = (key.high>>56)&7;
            key.high &= DATA_MASK;
            fn(key,count);
        }
    }
};

static Key pack(State state) {
    int relabel[14] = {};
    int next_label = 0;
    for (int i = 0; i < 14; ++i) if (state.plug[i]) {
        int old = state.plug[i];
        if (!relabel[old]) relabel[old] = ++next_label;
        state.plug[i] = relabel[old];
    }
    Key key;
    for (int i = 0; i < 14; ++i) key.low |= uint64_t(state.plug[i])<<(4*i);
    key.low |= uint64_t(state.previous_up)<<56;
    key.low |= uint64_t(state.closed)<<57;
    key.high = state.history_a;
    return key;
}
static State unpack(Key key) {
    State state;
    for (int i = 0; i < 14; ++i) state.plug[i] = (key.low>>(4*i))&15;
    state.previous_up = (key.low>>56)&1;
    state.closed = (key.low>>57)&1;
    state.history_a = key.high&4095;
    return state;
}

static int count_loops(const array<int,144> &clue) {
    Table current,next;
    current.add(pack(State()),1);
    for (int r = 0; r < 13; ++r) {
        for (int c = 0; c < 13; ++c) {
            next.clear();
            current.each([&](Key key,int count) {
                State initial = unpack(key);
                int up = initial.plug[c],left = initial.plug[13];
                if (r > 0 && c > 0 && clue[(r-1)*12+c-1] >= 0) {
                    int sum = ((initial.history_a>>(c-1))&1)+initial.previous_up+(up != 0)+(left != 0);
                    if (sum != clue[(r-1)*12+c-1]) return;
                }
                if (r < 12 && c > 0) {
                    unsigned mask = 1u<<(c-1);
                    initial.history_a &= ~mask;
                    if (clue[r*12+c-1] >= 0) {
                        if (left) initial.history_a |= mask;
                    }
                }
                int incoming = (up != 0)+(left != 0);
                for (int right = 0; right <= (c < 12); ++right) {
                    for (int down = 0; down <= (r < 12); ++down) {
                        int degree = incoming+right+down;
                        if (degree != 0 && degree != 2) continue;
                        State state = initial;
                        state.plug[c] = 0;
                        state.plug[13] = 0;
                        state.previous_up = up != 0;
                        if (incoming == 0 && right && down) {
                            if (state.closed) continue;
                            int label = 1;
                            for (int i = 0; i < 14; ++i) label = max(label,int(state.plug[i])+1);
                            state.plug[c] = label;
                            state.plug[13] = label;
                        } else if (incoming == 1) {
                            int label = up ? up : left;
                            if (right) state.plug[13] = label;
                            else state.plug[c] = label;
                        } else if (incoming == 2) {
                            if (up == left) {
                                for (int i = 0; i < 14; ++i) if (state.plug[i]) goto invalid_transition;
                                state.closed = true;
                            } else {
                                for (int i = 0; i < 14; ++i) if (state.plug[i] == left) state.plug[i] = up;
                            }
                        }
                        if (state.closed && incoming == 0 && (right || down)) continue;
                        next.add(pack(state),count);
                    invalid_transition:;
                    }
                }
            });
            swap(current,next);
            next.clear();
            if (current.empty()) return 0;
        }
    }
    int result = 0;
    current.each([&](Key key,int count) {
        State state = unpack(key);
        bool empty = true;
        for (int x : state.plug) if (x) empty = false;
        if (state.closed && empty) result = min(6,result+int(count));
    });
    return result;
}

int main(int argc, char **argv) {
    if (argc != 4) { cout << "POINTS 0\n"; return 0; }
    ifstream in(argv[1]);
    int type;
    if (!(in >> type) || (type != 0 && type != 1)) { cout << "POINTS 0\n"; return 0; }
    const string Template[12] = {
        "?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
        "? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
        "? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "
    };
    ifstream out(argv[2],ios::binary);
    vector<string> rows;
    string line;
    while (getline(out,line)) rows.push_back(line);
    if (rows.size() != 12) { cout << "POINTS 0\n"; return 0; }
    array<int,144> digits;
    digits.fill(-1);
    int ones = 0;
    for (int r = 0; r < 12; ++r) {
        if (rows[r].size() != 12) { cout << "POINTS 0\n"; return 0; }
        for (int c = 0; c < 12; ++c) {
            if (Template[r][c] == ' ') {
                if (rows[r][c] != ' ') { cout << "POINTS 0\n"; return 0; }
            } else {
                char d = rows[r][c];
                if (d < '0' || d > '3' || (type == 1 && d == '0')) { cout << "POINTS 0\n"; return 0; }
                digits[r*12+c] = d-'0';
                ones += d == '1';
            }
        }
    }
    int solutions = count_loops(digits);
    double u = double(ones)/56;
    double points;
    if (solutions == 0) points = 0;
    else if (solutions >= 6) points = 1+9*u;
    else if (solutions == 5) points = 10+10*u;
    else if (solutions == 4) points = 20+10*u;
    else if (solutions == 3) points = 30+10*u;
    else if (solutions == 2) points = 40+10*u;
    else {
        double low = 50+50*u;
        if (ones == 56) points = 100;
        else if (low <= 60) points = low;
        else points = min(100.0,60.0+log(44.8/(56-ones)));
    }
    cout << setprecision(12) << "POINTS " << points << '\n';
}
