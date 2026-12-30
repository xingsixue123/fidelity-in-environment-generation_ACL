#include "../common.hpp"
#include <cstdint>
#include <vector>

struct Node {
    char ch;
    uint32_t priority;
    int size, balance, minimum;
    Node *left = nullptr, *right = nullptr;
};

class BracketRope {
    std::vector<Node> pool;
    std::vector<Node *> recycled;
    Node *root = nullptr;
    uint64_t random_state = 0x9e3779b97f4a7c15ULL;

    uint32_t random_priority() {
        random_state += 0x9e3779b97f4a7c15ULL;
        uint64_t z = random_state;
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
        z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
        return static_cast<uint32_t>((z ^ (z >> 31)) >> 32);
    }

    static int size(Node *node) { return node ? node->size : 0; }
    static int balance(Node *node) { return node ? node->balance : 0; }

    static void update(Node *node) {
        if (!node) return;
        int own = node->ch == '(' ? 1 : -1;
        node->size = 1 + size(node->left) + size(node->right);
        int prefix = balance(node->left);
        int minimum = node->left ? node->left->minimum : 0;
        minimum = std::min(minimum, prefix + own);
        prefix += own;
        if (node->right) minimum = std::min(minimum, prefix + node->right->minimum);
        node->balance = prefix + balance(node->right);
        node->minimum = std::min(0, minimum);
    }

    Node *make(char ch) {
        Node *node;
        if (recycled.empty()) {
            pool.push_back(Node());
            node = &pool.back();
        } else {
            node = recycled.back();
            recycled.pop_back();
        }
        node->ch = ch;
        node->priority = random_priority();
        node->left = node->right = nullptr;
        update(node);
        return node;
    }

    static Node *merge(Node *left, Node *right) {
        if (!left) return right;
        if (!right) return left;
        if (left->priority > right->priority) {
            left->right = merge(left->right, right);
            update(left);
            return left;
        }
        right->left = merge(left, right->left);
        update(right);
        return right;
    }

    static void split(Node *node, int count, Node *&left, Node *&right) {
        if (!node) {
            left = right = nullptr;
            return;
        }
        if (size(node->left) >= count) {
            split(node->left, count, left, node->left);
            right = node;
            update(right);
        } else {
            split(node->right, count - size(node->left) - 1, node->right, right);
            left = node;
            update(left);
        }
    }

    static int first_zero(Node *node, int base) {
        if (!node || base + node->minimum > 0) return -1;
        if (node->left && base + node->left->minimum <= 0) return first_zero(node->left, base);
        int prefix = base + balance(node->left) + (node->ch == '(' ? 1 : -1);
        if (prefix == 0) return size(node->left);
        int right = first_zero(node->right, prefix);
        return right < 0 ? -1 : size(node->left) + 1 + right;
    }

    Node *extract(Node *&source, int left, int right) {
        Node *a, *bc, *b, *c;
        split(source, left, a, bc);
        split(bc, right - left, b, c);
        source = merge(a, c);
        return b;
    }

    void destroy(Node *node) {
        if (!node) return;
        std::vector<Node *> stack{node};
        while (!stack.empty()) {
            Node *current = stack.back();
            stack.pop_back();
            if (current->left) stack.push_back(current->left);
            if (current->right) stack.push_back(current->right);
            current->left = current->right = nullptr;
            recycled.push_back(current);
        }
    }

public:
    explicit BracketRope(const std::string &initial) {
        pool.reserve(initial.size() + 8);
        for (char ch : initial) root = merge(root, make(ch));
    }

    int length() const { return size(root); }

    char at(int position) const {
        const Node *node = root;
        while (node) {
            int left = size(node->left);
            if (position < left) node = node->left;
            else if (position == left) return node->ch;
            else {
                position -= left + 1;
                node = node->right;
            }
        }
        return 0;
    }

    int close_for(int open) {
        if (open < 0 || open >= length() || at(open) != '(') return -1;
        Node *prefix, *suffix;
        split(root, open + 1, prefix, suffix);
        int offset = first_zero(suffix, 1);
        root = merge(prefix, suffix);
        return offset < 0 ? -1 : open + 1 + offset;
    }

    bool transform(int operation, int x) {
        int a_left, a_right, b_left, b_right, c_left, c_right, end;
        if (x < 0 || x >= length() || at(x) != '(') return false;
        if (operation == 1) {
            if (x + 2 >= length() || at(x + 1) != '(' || at(x + 2) != '(') return false;
            int d = close_for(x + 2), y = close_for(x + 1), z = close_for(x);
            if (d < 0 || y < 0 || z < 0 || !(d < y && y < z)) return false;
            a_left = x + 3; a_right = d;
            b_left = d + 1; b_right = y;
            c_left = y + 1; c_right = z;
            end = z;
        } else if (operation == 2) {
            if (x + 1 >= length() || at(x + 1) != '(') return false;
            int d = close_for(x + 1);
            if (d < 0 || d + 1 >= length() || at(d + 1) != '(') return false;
            int f = close_for(d + 1), y = close_for(x);
            if (f < 0 || y < 0 || !(d < f && f < y)) return false;
            a_left = x + 2; a_right = d;
            b_left = d + 2; b_right = f;
            c_left = f + 1; c_right = y;
            end = y;
        } else if (operation == 3) {
            int u = close_for(x);
            if (u < 0 || u + 2 >= length() || at(u + 1) != '(' || at(u + 2) != '(') return false;
            int f = close_for(u + 2), z = close_for(u + 1);
            if (f < 0 || z < 0 || f >= z) return false;
            a_left = x + 1; a_right = u;
            b_left = u + 3; b_right = f;
            c_left = f + 1; c_right = z;
            end = z;
        } else if (operation == 4) {
            int u = close_for(x);
            if (u < 0 || u + 1 >= length() || at(u + 1) != '(') return false;
            int v = close_for(u + 1);
            if (v < 0 || v + 1 >= length() || at(v + 1) != '(') return false;
            int w = close_for(v + 1);
            if (w < 0) return false;
            a_left = x + 1; a_right = u;
            b_left = u + 2; b_right = v;
            c_left = v + 2; c_right = w;
            end = w;
        } else {
            return false;
        }
        if (a_left > a_right || b_left > b_right || c_left > c_right || end >= length()) return false;

        Node *prefix, *middle_suffix, *middle, *suffix;
        split(root, x, prefix, middle_suffix);
        split(middle_suffix, end - x + 1, middle, suffix);
        Node *c = extract(middle, c_left - x, c_right - x);
        Node *b = extract(middle, b_left - x, b_right - x);
        Node *a = extract(middle, a_left - x, a_right - x);
        destroy(middle);
        Node *replacement = make('(');
        replacement = merge(replacement, make('('));
        replacement = merge(replacement, a);
        replacement = merge(replacement, make(')'));
        replacement = merge(replacement, b);
        replacement = merge(replacement, make(')'));
        replacement = merge(replacement, make('('));
        replacement = merge(replacement, c);
        replacement = merge(replacement, make(')'));
        root = merge(merge(prefix, replacement), suffix);
        return true;
    }

    bool insert_empty(int position) {
        if (position < 0 || position > length()) return false;
        Node *left, *right;
        split(root, position, left, right);
        root = merge(merge(merge(left, make('(')), make(')')), right);
        return true;
    }

    bool remove_empty(int position) {
        if (position < 0 || position + 1 >= length() || at(position) != '(' || at(position + 1) != ')') return false;
        Node *left, *middle_suffix, *middle, *right;
        split(root, position, left, middle_suffix);
        split(middle_suffix, 2, middle, right);
        destroy(middle);
        root = merge(left, right);
        return true;
    }

    bool equals(const std::string &expected) const {
        if (length() != static_cast<int>(expected.size())) return false;
        std::vector<Node *> stack;
        Node *current = root;
        size_t position = 0;
        while (current || !stack.empty()) {
            while (current) {
                stack.push_back(current);
                current = current->left;
            }
            current = stack.back();
            stack.pop_back();
            if (current->ch != expected[position++]) return false;
            current = current->right;
        }
        return true;
    }
};

int main(int argc, char **argv) {
    try {
        if (argc != 4) return points(0);
        Tokens input(argv[1]), output(argv[2]);
        long long n;
        std::string initial, target;
        if (!input.open() || !output.open() || !input.integer(n) || n < 1 || n > 100000 ||
            !input.next(initial) || !input.next(target) || initial.size() != 2ULL * n || target.size() != 2ULL * n) return points(0);
        BracketRope rope(initial);
        long long count;
        if (!output.integer(count) || count < 0 || count > 3 * n) return points(0);
        int insertions = 0, removals = 0;
        for (long long i = 0; i < count; ++i) {
            long long operation, position;
            if (!output.integer(operation) || !output.integer(position) || operation < 1 || operation > 6 ||
                position < std::numeric_limits<int>::min() || position > std::numeric_limits<int>::max()) return points(0);
            bool valid;
            if (operation <= 4) valid = rope.transform(operation, position);
            else if (operation == 5) valid = ++insertions <= 2 && rope.insert_empty(position);
            else valid = ++removals <= 2 && rope.remove_empty(position);
            if (!valid) return points(0);
        }
        if (!output.finished() || !rope.equals(target)) return points(0);
        if (count == 0) return points(100);
        double lower = 60.0 * std::max(0.0, (3.0 * n - count) / (1.1 * n));
        return points(minimize_score(count, 1.9 * n, lower));
    } catch (...) {
        return points(0);
    }
}
