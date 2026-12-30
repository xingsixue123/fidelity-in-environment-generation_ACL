#include <bits/stdc++.h>
using namespace std;

static int finish(double points) {
    if (!isfinite(points)) points = 0;
    cout << "POINTS " << setprecision(12) << max(0.0, min(100.0, points)) << '\n';
    return 0;
}

struct Node {
    char ch;
    uint32_t priority;
    int size = 1, sum, minimum;
    Node *left = nullptr, *right = nullptr;
    explicit Node(char c) : ch(c), sum(c == '(' ? 1 : -1), minimum(sum) {
        static uint32_t state = 712367821u;
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        priority = state;
    }
};

static int size(Node *t) { return t ? t->size : 0; }
static int sum(Node *t) { return t ? t->sum : 0; }
static int minimum(Node *t) { return t ? t->minimum : INT_MAX; }

static void pull(Node *t) {
    if (!t) return;
    t->size = 1 + size(t->left) + size(t->right);
    t->sum = sum(t->left) + (t->ch == '(' ? 1 : -1) + sum(t->right);
    t->minimum = min(minimum(t->left), sum(t->left) + (t->ch == '(' ? 1 : -1) + min(0, minimum(t->right)));
}

static Node *merge_tree(Node *a, Node *b) {
    if (!a) return b;
    if (!b) return a;
    if (a->priority > b->priority) {
        a->right = merge_tree(a->right, b);
        pull(a);
        return a;
    }
    b->left = merge_tree(a, b->left);
    pull(b);
    return b;
}

static void split(Node *t, int count, Node *&a, Node *&b) {
    if (!t) { a = b = nullptr; return; }
    if (size(t->left) >= count) {
        split(t->left, count, a, t->left);
        b = t;
        pull(b);
    } else {
        split(t->right, count - size(t->left) - 1, t->right, b);
        a = t;
        pull(a);
    }
}

static Node *build_tree(const string &s, int l, int r) {
    if (l >= r) return nullptr;
    int mid = (l + r) / 2;
    Node *t = new Node(s[mid]);
    t->left = build_tree(s, l, mid);
    t->right = build_tree(s, mid + 1, r);
    pull(t);
    return t;
}

static char char_at(Node *t, int position) {
    while (t) {
        int left = size(t->left);
        if (position < left) t = t->left;
        else if (position == left) return t->ch;
        else { position -= left + 1; t = t->right; }
    }
    return 0;
}

static int prefix_sum(Node *t, int count) {
    int result = 0;
    while (t && count > 0) {
        int left = size(t->left);
        if (count <= left) t = t->left;
        else {
            result += sum(t->left) + (t->ch == '(' ? 1 : -1);
            count -= left + 1;
            t = t->right;
        }
    }
    return result;
}

static int find_prefix(Node *t, int position, int before, int start, int target) {
    if (!t || position + size(t) <= start || before + minimum(t) > target) return -1;
    int left_size = size(t->left);
    int found = find_prefix(t->left, position, before, start, target);
    if (found != -1) return found;
    int at = position + left_size;
    int after_left = before + sum(t->left);
    if (at >= start && after_left + (t->ch == '(' ? 1 : -1) == target) return at;
    return find_prefix(t->right, at + 1, after_left + (t->ch == '(' ? 1 : -1), start, target);
}

static int matching_close(Node *root, int open) {
    if (open < 0 || open >= size(root) || char_at(root, open) != '(') return -1;
    int target = prefix_sum(root, open);
    int result = find_prefix(root, 0, 0, open + 1, target);
    return result;
}

static Node *join(initializer_list<Node *> parts) {
    Node *result = nullptr;
    for (Node *part : parts) result = merge_tree(result, part);
    return result;
}

static void discard_single(Node *t) {
    if (t) delete t;
}

static bool apply_operation(Node *&root, int op, long long position) {
    int n = size(root);
    if (op == 5) {
        if (position < 0 || position > n) return false;
        Node *left, *right;
        split(root, position, left, right);
        root = join({left, new Node('('), new Node(')'), right});
        return true;
    }
    if (op == 6) {
        if (position < 0 || position + 1 >= n || char_at(root, position) != '(' || char_at(root, position + 1) != ')') return false;
        Node *left, *mid, *right, *a, *b;
        split(root, position, left, right);
        split(right, 2, mid, right);
        split(mid, 1, a, b);
        discard_single(a);
        discard_single(b);
        root = merge_tree(left, right);
        return true;
    }
    if (position < 0 || position >= n || char_at(root, position) != '(') return false;
    int x = position;

    if (op == 1 || op == 2) {
        int wclose = matching_close(root, x);
        if (wclose < 0 || x + 1 >= wclose || char_at(root, x + 1) != '(') return false;
        int aclose = matching_close(root, x + 1);
        if (aclose < 0 || aclose >= wclose) return false;
        if (op == 1) {
            if (x + 2 >= aclose || char_at(root, x + 2) != '(') return false;
            int uclose = aclose;
            Node *left, *mid, *right, *wopen, *rest, *u, *c, *wclose_node, *ignored;
            split(root, x, left, right);
            split(right, wclose - x + 1, mid, right);
            split(mid, 1, wopen, rest);
            split(rest, uclose - (x + 1) + 1, u, rest);
            split(rest, wclose - uclose - 1, c, rest);
            split(rest, 1, wclose_node, ignored);
            discard_single(wopen);
            root = join({left, u, new Node('('), c, wclose_node, right});
            return true;
        }
        int bopen = aclose + 1;
        if (bopen >= wclose || char_at(root, bopen) != '(') return false;
        int bclose = matching_close(root, bopen);
        if (bclose < 0 || bclose >= wclose) return false;
        Node *left, *mid, *right, *wopen, *rest, *a, *bopen_node, *body, *bclose_node, *c, *wclose_node, *ignored;
        split(root, x, left, right);
        split(right, wclose - x + 1, mid, right);
        split(mid, 1, wopen, rest);
        split(rest, aclose - (x + 1) + 1, a, rest);
        split(rest, 1, bopen_node, rest);
        split(rest, bclose - bopen - 1, body, rest);
        split(rest, 1, bclose_node, rest);
        split(rest, wclose - bclose - 1, c, rest);
        split(rest, 1, wclose_node, ignored);
        discard_single(bopen_node);
        root = join({left, wopen, a, body, bclose_node, new Node('('), c, wclose_node, right});
        return true;
    }

    if (op == 4) {
        int aclose = matching_close(root, x);
        if (aclose < 0) return false;
        int bopen = aclose + 1;
        if (bopen >= n || char_at(root, bopen) != '(') return false;
        int bclose = matching_close(root, bopen);
        if (bclose < 0) return false;
        int copen = bclose + 1;
        if (copen >= n || char_at(root, copen) != '(') return false;
        int cclose = matching_close(root, copen);
        if (cclose < 0) return false;
        Node *left, *mid, *right, *a, *rest, *bopen_node, *body, *bclose_node, *c, *ignored;
        split(root, x, left, right);
        split(right, cclose - x + 1, mid, right);
        split(mid, aclose - x + 1, a, rest);
        split(rest, 1, bopen_node, rest);
        split(rest, bclose - bopen - 1, body, rest);
        split(rest, 1, bclose_node, rest);
        split(rest, cclose - copen + 1, c, ignored);
        discard_single(bopen_node);
        root = join({left, new Node('('), a, body, bclose_node, c, right});
        return true;
    }

    int aclose = matching_close(root, x);
    if (aclose < 0) return false;
    int wopen = aclose + 1;
    if (wopen >= n || char_at(root, wopen) != '(') return false;
    int wclose = matching_close(root, wopen);
    int bopen = wopen + 1;
    if (bopen >= wclose || char_at(root, bopen) != '(') return false;
    int bclose = matching_close(root, bopen);
    if (bclose < 0 || bclose >= wclose) return false;
    Node *left, *mid, *right, *a, *rest, *wopen_node, *bopen_node, *body, *bclose_node, *c, *wclose_node, *ignored;
    split(root, x, left, right);
    split(right, wclose - x + 1, mid, right);
    split(mid, aclose - x + 1, a, rest);
    split(rest, 1, wopen_node, rest);
    split(rest, 1, bopen_node, rest);
    split(rest, bclose - bopen - 1, body, rest);
    split(rest, 1, bclose_node, rest);
    split(rest, wclose - bclose - 1, c, rest);
    split(rest, 1, wclose_node, ignored);
    root = join({left, wopen_node, a, body, bclose_node, bopen_node, c, wclose_node, right});
    return true;
}

static bool equals_string(Node *root, const string &s) {
    if (size(root) != (int)s.size()) return false;
    vector<Node *> stack;
    Node *current = root;
    int at = 0;
    while (current || !stack.empty()) {
        while (current) { stack.push_back(current); current = current->left; }
        current = stack.back();
        stack.pop_back();
        if (current->ch != s[at++]) return false;
        current = current->right;
    }
    return true;
}

int main(int argc, char **argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (argc < 3) return finish(0);
    ifstream input(argv[1]), output(argv[2]);
    int n;
    string initial, target;
    if (!(input >> n >> initial >> target) || n < 1 || n > 100000 ||
        initial.size() != 2LL * n || target.size() != 2LL * n) return finish(0);
    long long q;
    if (!(output >> q) || q < 0 || q > 3LL * n) return finish(0);
    Node *root = build_tree(initial, 0, initial.size());
    int inserts = 0, removals = 0;
    for (long long k = 0; k < q; ++k) {
        long long op, x;
        if (!(output >> op >> x) || op < 1 || op > 6) return finish(0);
        if (op == 5 && ++inserts > 2) return finish(0);
        if (op == 6 && ++removals > 2) return finish(0);
        if (!apply_operation(root, op, x)) return finish(0);
    }
    string extra;
    if (output >> extra || !equals_string(root, target)) return finish(0);
    if (q == 0) return finish(100);
    double low = 60.0 * max(0.0, (3.0 * n - q) / (1.1 * n));
    double points = low <= 60.0 ? low : min(100.0, 60.0 + log(1.9 * n / q));
    return finish(points);
}
